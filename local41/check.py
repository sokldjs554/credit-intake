"""Private diagnostic. Reuse locked stage 40 data without exporting values or retraining."""
from pathlib import Path
import sys, json, time, traceback
from contextlib import ExitStack
from collections import Counter
from hashlib import sha256

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/'experiments'/'credit40'), str(HERE.parent/'experiments'),
                str(HERE.parent/'serving'), str(Path.cwd())]
import torch
import cv2
import numpy as np
import digits41
from margins import compare
from run40 import c,s,r,b,quality,ex,prev,picker,find39,collect,eng,sha
import policy37, risk40
from credit27.digits import AmountNet


def collect_target(root, ref):
    pair = picker.choose('632')
    prior = None
    with ExitStack() as stack:
        images,rd=c.inventory(pair[0],'image',stack)
        labels,rl=c.inventory(pair[1],'label',stack)
        stats=[quality.audit() for _ in range(5)]
        original=s.sample(images,labels,rl,stats[0])
        ref36,_=r.previous(root,original)
        old=prev.ranks.networks()
        if prior is None:prior=picker.choose('71301')
        seen=s.prior(prior)
        q0,_,h0=ex.prepare(original,images,rd,stats[0],ref36)
        group1=r.later(labels,rl,original,stats[1])
        q1,h1=r.fresh_queue(group1,images,rd,stats[1])
        ref37=b.previous(root,original,group1,h0,h1,old)
        group2=b.extra(labels,rl,original,group1,stats[2])
        q2,h2=r.fresh_queue(group2,images,rd,stats[2])
        ref38=prev.reference(root,original,group1,group2,(h0,h1,h2),seen,old)
        group3=prev.tail(labels,rl,[original,group1,group2],stats[3])
        q3,h3=r.fresh_queue(group3,images,rd,stats[3])
        ref39=find39(root,ref38,group3,h3)
        fresh=prev.tail(labels,rl,[original,group1,group2,group3],stats[4])
        q4,h4=r.fresh_queue(fresh,images,rd,stats[4])
        plan = ref['plan']
        c.require(plan['previous'] == ref39['plan'] and plan['selection40']==r.signature(fresh)
                  and plan['source40']==h4,'40 selection mismatch')
        for i,(q,check) in enumerate([(q0,ref37['replay']),(q1,ref37['fresh']),
                                      (q2,ref38['fresh']),(q3,ref39['fresh'])]):
            collect(q,rd,stats[i],seen,str(i),check,None)
        rows = []
        collect(q4,rd,stats[4],seen,'40',ref['fresh'],lambda _,part:rows.extend(part))
        c.require(len(rows)==1179, '40 sample count')
        return rows


def load_model(cls, path, expected):
    c.require(sha(path)==expected,'model identity')
    model = cls()
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    return eng.Runner(model.eval())


def parity(cnn, fp, rule, rows):
    stats = Counter()
    for x,y in rows:
        a,d = [policy37.exact(net,x,True) for net in (cnn,fp)]
        text,views = digits41.read(fp.forward,x)
        c.require(text==d.text and views==d.views,'runtime decoder mismatch')
        p,q = [risk40.confidence(rule,u) for u in (a,d)]
        stats['text_changes'] += int(a.text!=text)
        stats['decision_changes'] += int((p>rule['cut'])!=(q>rule['cut']))
        stats['max_score_delta']=max(stats['max_score_delta'],abs(float(p-q)))
        for key,score,out in [('torch',p,a.text),('onnx',q,text)]:
            stats[key+('_hold' if score<=rule['cut'] else '_correct' if out==y else '_wrong')]+=1
    return stats


@torch.inference_mode()
def main():
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    root = Path.home()/'credit33-results'
    ident = '1797896675630230600'
    src = root/('comparison-40-'+ident+'.json')
    c.require(src.is_file(),'comparison-40-1797896675630230600.json missing')
    ref = json.loads(src.read_text(encoding='utf-8-sig'))
    folder = root/('private-40-'+ident)
    cnn = load_model(AmountNet,folder/'ocr.pt','dd73828bf53a7a67a81a8676d880a6c81ac5ceedf5d4aa1cf90d162d4de1e9dd')
    vit = load_model(eng.StripViT,folder/'vit.pt','da4ad8de091ebafe2f9e84690cdcf6424de5a116288a12de4e17ef239dc2bdd0')
    path = folder/'ocr-fp32.onnx'
    forward = digits41.cpu_model(path)
    opt = eng.ort.SessionOptions()
    opt.intra_op_num_threads = opt.inter_op_num_threads = 1
    fp = eng.Runner(eng.ort.InferenceSession(path.read_bytes(),opt,providers=['CPUExecutionProvider']))
    out = dict(registration=False, independent=False)
    if (HERE/'fixture.npz').exists():
        out['mock_review'] = demo(forward)
        print(out['mock_review'],flush=True)
    rows = collect_target(root,ref)
    for key,net,expected in [('vit',vit.forward,(547,629,3)),('fp32',forward,(999,180,0))]:
        stats = compare(digits41.read,net,rows)
        out[key]=dict(stats)
        out[key+'_reproduced']=tuple(stats['before_'+k] for k in ['correct','wrong','hold'])==expected
        print(key,stats,flush=True)
    out['strict']=parity(cnn,fp,ref['rule'],rows)
    out['baseline_ok']=bool(out['vit_reproduced'] and out['fp32_reproduced']
                            and out['strict']['torch_wrong']==15 and out['strict']['torch_hold']==372)
    name='diagnostic-41-'+str(time.time_ns())+'.json'
    with (root/name).open('x',encoding='utf-8') as f:
        json.dump(out,f,indent=2)
    print('baseline_ok',out['baseline_ok'],'~/credit33-results/'+name)


def demo(forward):
    with np.load(HERE/'fixture.npz',allow_pickle=False) as data:
        return dict(Counter(digits41.review_number(forward,g,str(v))['status']
                            for g,v in zip(data['gray'],data['old'],strict=True)))


if __name__=='__main__':
    try:
        main()
    except c.Stop as exc:
        sys.exit('Stopped: '+str(exc))
    except Exception as exc:
        frame=traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit('Stopped: '+type(exc).__name__+' '+frame.name+' '+str(frame.lineno))
