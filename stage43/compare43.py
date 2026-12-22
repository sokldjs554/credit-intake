"""Matched CPU measurements. Only aggregate results cross the local boundary."""
from collections import Counter
from pathlib import Path
import json, math, subprocess, sys
from time import perf_counter
import numpy as np
from run import eng, base, st, torch, c

HERE=Path(__file__).resolve().parent
FILES={'torch':'ocr.pt','fp32':'ocr-fp32.onnx','int8':'ocr-mixed-int8.onnx'}
KINDS=list(FILES)


def stats(ms):
    return dict(n=len(ms),p50=float(np.median(ms)),p95=float(np.percentile(ms,95)))


def memory(path,digest):
    p=subprocess.run([sys.executable,'-B',str(HERE/'memory43.py'),str(path),digest],
                     capture_output=True,timeout=180)
    if p.returncode:
        return dict(measured=False,exit_code=p.returncode)
    return dict(measured=True,**json.loads(p.stdout))


def save_export(net,train,folder):
    original=eng.digest(net.net)
    pt=folder/FILES['torch']
    torch.save(net.net.state_dict(),pt)
    check=base.AmountNet().eval()
    check.load_state_dict(torch.load(pt,map_location='cpu',weights_only=True))
    c.require(eng.digest(check)==original,'CNN 저장·재로딩 불일치')
    images=[eng.transform(a,'original') for a,_ in train[:128]]
    fp,q,quant=eng.export(check,images,folder)
    graph=eng.onnx.load(str(folder/FILES['int8'])).graph
    deq={v.output[0] for v in graph.node if v.op_type=='DequantizeLinear'}
    quant['quantized_ops']=dict(Counter(node.op_type for node in graph.node
        if node.op_type in ('Conv','Gemm','MatMul') and node.input[1] in deq))
    ops=quant['quantized_ops']
    c.require(ops.get('Conv') and (ops.get('Gemm') or ops.get('MatMul')) and
              quant['gru_int8_storage']>0,'혼합 INT8 구조 확인 필요')
    files={k:dict(bytes=(folder/v).stat().st_size,sha256=base.sha(folder/v)) for k,v in FILES.items()}
    nets=dict(torch=eng.Runner(check),fp32=eng.Runner(fp),int8=eng.Runner(q))
    info=dict(files=files,state_sha256=original,reloaded=True,quantization=quant)
    return nets,info


def bench(nets,info,train,folder):
    xs=[eng.transform(a,'original')[None,None] for a,_ in train[:128]]
    errors={'fp32':0.,'int8':0.}
    for k in KINDS:
        f=info['files'][k]
        try:
            f['memory_mib']=memory(folder/FILES[k],f['sha256'])
        except (OSError,ValueError,subprocess.TimeoutExpired):
            f['memory_mib']=dict(measured=False)
        f['rounds_ms']=[]
    for j in range(3):
        ts={k:[] for k in KINDS}
        for i in range(110):
            x=xs[(i+j*37)%len(xs)]
            out={}
            p=(i+j)%3
            for k in KINDS[p:]+KINDS[:p]:
                start=perf_counter()
                z=nets[k].forward(x)
                elapsed=(perf_counter()-start)*1000
                c.require(z.shape==(1,40,11) and np.isfinite(z).all(),'로짓 손상')
                out[k]=z
                if i>=10:
                    ts[k].append(elapsed)
            for k in errors:
                errors[k]=max(errors[k],float(abs(out[k]-out['torch']).max()))
        for k in KINDS:
            info['files'][k]['rounds_ms'].append(stats(ts[k]))
    info.update(max_abs_logits=errors,warmup_per_round=10)
    c.require(errors['fp32']<.001,'학습 입력 FP32 최대 로짓 오차 초과')


def xscore(q):
    q=min(1.-1e-6,max(1e-6,q))
    return [1.,math.log(q/(1.-q))]


def mapped(weights,q):
    return q if weights is None or q<0 else st.lr.probability(weights,xscore(q))


def metrics(rows):
    cal=st.lr.calibration([q if valid else 0. for q,valid,_ in rows],
                          ['correct' if valid and ok else 'wrong' for _,valid,ok in rows])
    return {k:cal[k] for k in ('brier','ece')}


def map_rows(rows,weights):
    return [(mapped(weights,q),valid,ok) for q,valid,ok in rows]


def fit(old,cal,gate):
    observations=[(xscore(q),ok) for q,valid,ok in cal if valid]
    w=None
    if len(observations)>=30 and len({ok for _,ok in observations})==2:
        w=st.lr.fit(observations,2,2.).tolist()
    before=metrics(gate)
    trial=metrics(map_rows(gate,w))
    allowed=bool(w and w[1]>0 and all(trial[k]<=before[k] for k in before))
    weights=w if allowed else None
    chosen=map_rows(gate,weights)
    cut=st.lock_cut(chosen)
    return dict(old=old,weights=weights,trial_weights=w,cut=cut),dict(
        fit_n=len(cal),gate_n=len(gate),previous=before,trial=trial,adopt_calibration=allowed,
        fixed=st.policy(chosen,cut),old_fixed=st.policy(gate,old['cut']))


def queue(net,pages,old):
    out=[]
    for page in pages:
        for a,y in page:
            p=st.ocr.exact(net,a,True)
            out.append((float(base.risk40.confidence(old,p)),st.ocr.valid(p.text),p.text==y))
    return out


def accept(q,valid,cut):
    return bool(valid and cut is not None and q>cut)


def eval_group(nets,pages,rule):
    if not pages:
        return None
    raw={k:Counter(correct=0,wrong=0,hold=0) for k in KINDS}
    queue={k:[] for k in KINDS}
    ms={k:[] for k in KINDS}
    move={k:Counter(text_changes=0,decision_changes=0,wrong_entered=0,wrong_removed=0,
                    correct_lost=0,correct_gained=0) for k in KINDS[1:]}
    deltas={k:[] for k in move}
    maxdelta={k:0. for k in move}
    n=0
    for idx,page in enumerate(pages,1):
        if idx==1 or idx%50==0:
            print('채점',idx,'/',len(pages),flush=True)
        change=Counter()
        for a,y in page:
            reads={}
            i=n%3
            n+=1
            for k in KINDS[i:]+KINDS[:i]:
                start=perf_counter()
                p=st.ocr.exact(nets[k],a,True)
                valid=st.ocr.valid(p.text)
                q=float(base.risk40.confidence(rule['old'],p))
                score=mapped(rule['weights'],q)
                passed=accept(score,valid,rule['cut'])
                ms[k].append((perf_counter()-start)*1000)
                ok=p.text==y
                queue[k].append((q,valid,ok))
                reads[k]=(p.text,passed,ok,passed and not ok,score)
                raw[k]['correct' if ok else 'wrong' if p.text else 'hold']+=1
                raw[k]['edits']+=int(c.edits(y,p.text))
                raw[k]['chars']+=len(y)
            text,keep,ok,bad,score=reads['torch']
            for k,m in move.items():
                t,d,g,e,s=reads[k]
                m['text_changes']+=int(text!=t)
                m['decision_changes']+=int(keep!=d)
                m['wrong_entered']+=int(e and not bad)
                m['wrong_removed']+=int(bad and not e)
                m['correct_lost']+=int(ok and not g)
                m['correct_gained']+=int(g and not ok)
                maxdelta[k]=max(maxdelta[k],abs(score-s))
                change[k]+=int(g)-int(ok)
        for k in move:
            deltas[k].append((len(page),change[k]))
    result={}
    for k in KINDS:
        vals=queue[k]
        z=map_rows(vals,rule['weights'])
        v=raw[k]
        v['cer']=v['edits']/v['chars']
        result[k]=dict(raw=v,crop_ms=stats(ms[k]),previous=metrics(vals),
            trial=metrics(map_rows(vals,rule['trial_weights'])),calibrated=metrics(z),
            previous_fixed=st.policy(vals,rule['old']['cut']),
            previous_budget=st.policy(vals,budget=True),budget=st.policy(z,budget=True),
            fixed=st.policy(z,rule['cut']))
    for k,m in move.items():
        m['accuracy_delta_ci95_pp']=st.interval(deltas[k])
        m['max_score_change']=maxdelta[k]
        c.require(result[k]['fixed']['wrong']-result['torch']['fixed']['wrong']==
                  m['wrong_entered']-m['wrong_removed'],'정책 변화 검산 실패')
    return dict(n=n,pages=len(pages),engines=result,vs_torch=move,
                fp32_same=not (move['fp32']['text_changes'] or move['fp32']['decision_changes']))
