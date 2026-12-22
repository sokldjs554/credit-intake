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
from run40 import c,s,r,b,quality,ex,prev,picker,collect,eng,sha
import policy37, risk40
from credit27.digits import AmountNet


BASE = HERE.parent/'experiments'/'credit40'
IDENT = '1797896675630230600'
REFERENCE = 'e968ca421215b2e08ee83f96741403a9fd04614c90f260cb198b114714ffe57d'
FILES = {'cnn':'ocr.pt', 'vit':'vit.pt', 'fp32':'ocr-fp32.onnx'}


def reference(root):
    # Accept an exact copy, regardless of the user's download suffix.
    for folder in (BASE/'evidence'/'user-windows', root):
        for path in sorted(folder.glob('comparison-40*.json')):
            if path.is_file() and sha(path) == REFERENCE:
                ref = json.loads(path.read_text(encoding='utf-8-sig'))
                plan = ref['plan']
                checks = {**plan['code'], 'practice/my_vit.py':plan['exercise'],
                          'strip.pt':plan['init'], 'print37.pt':plan['previous']['previous']['models']['print']}
                bad = [name for name, h in checks.items()
                       if not (BASE/name).is_file() or sha(BASE/name)!=h]
                c.require(not bad, '41.1 압축을 새 폴더에 모두 풀어 주세요. 검사 실패 '+', '.join(bad))
                print('41.1 · 40단계 원본 집계와 코드 지문 확인 완료', flush=True)
                return ref
    raise c.Stop('41.1 ZIP에 포함된 comparison-40 집계가 없거나 변경됐습니다. 새 폴더에 모두 풀어 주세요.')


def locate(root, ref):
    # Only check plausible files. Never unpickle an unverified candidate.
    metadata = ref['setup']['files']
    wanted = {metadata[k]['bytes']: k for k in FILES}
    paths = {}
    for folder in (root/('private-40-'+IDENT),root,*sorted(root.glob('private-40*'))):
        if not folder.is_dir():
            continue
        for path in folder.iterdir():
            if path.suffix.lower() not in ('.pt','.onnx') or not path.is_file():
                continue
            key = wanted.get(path.stat().st_size)
            if key and key not in paths and sha(path)==metadata[key]['sha256']:
                paths[key]=path
        if len(paths)==len(FILES):
            break
    return paths


def check_identity(ref, seen, groups, sources):
    p40=ref['plan']
    p39=p40['previous']
    p38=p39['previous']
    prior=[sha256(b''.join(sorted(items))).hexdigest() for items in seen]
    c.require(prior==p38['prior_hashes'], '71301 중복 검사 지문 불일치')
    c.require(len(groups)==len(sources)==5, '36~40 표본 누락')
    for index,plan in enumerate([p38,p38,p38,p39,p40]):
        n=str(36+index)
        c.require(plan['selection'+n]==r.signature(groups[index]) and
                  plan['source'+n]==sources[index], n+'단계 원본과 라벨 지문 불일치')


def expected(ref):
    # Stage 36.5, 37 and 38 counts from the original local run reports.
    def count(pg, target, scored):
        return dict(pages=pg,balance=dict(targets=target,scored=scored,duplicates=0,
                                         unscorable=target-scored))
    return [count(506,2312,2290),count(252,1182,1164),count(253,1227,1216),
            ref['replay'], ref['fresh']]


def collect_target(ref, recover):
    pair = picker.choose('632')
    prior = picker.choose('71301')
    with ExitStack() as stack:
        images,rd=c.inventory(pair[0],'image',stack)
        labels,rl=c.inventory(pair[1],'label',stack)
        stats=[quality.audit() for _ in range(5)]
        seen=s.prior(prior)
        groups=[s.sample(images,labels,rl,stats[0])]
        groups.append(r.later(labels,rl,groups[0],stats[1]))
        groups.append(b.extra(labels,rl,*groups,stats[2]))
        for i in (3,4):
            groups.append(prev.tail(labels,rl,groups,stats[i]))
        # 36.4 counts precede EXIF recovery, 36.5 counts below follow it.
        original=dict(quality=dict(invalid_cells=dict(outside_or_empty_polygon=8,
                    dimension_mismatch=1140,multi_frame=4)),balance=dict(targets=2312),
                    counts=dict(selected_pages=250,selected_cells=1160))
        q,_,h=ex.prepare(groups[0],images,rd,stats[0],original)
        queues=[q]
        sources=[h]
        for i in range(1,5):
            q,h=r.fresh_queue(groups[i],images,rd,stats[i])
            queues.append(q)
            sources.append(h)
        check_identity(ref,seen,groups,sources)
        training, rows = [], []
        def add(key, part):
            if b.fold(key)==0:
                training.extend((eng.transform(x,'original'),y) for x,y in part)
        for i,check in enumerate(expected(ref)):
            keep = (lambda _,part: rows.extend(part)) if i==4 else (add if recover and i==0 else None)
            collect(queues[i],rd,stats[i],seen,str(36+i),check,keep)
        c.require(len(rows)==1179 and (not recover or len(training)==1421), '학습·진단 칸 수 불일치')
        return rows, training


def recover_models(training, ref, dest):
    from practice.my_vit import step
    net=AmountNet()
    net.load_state_dict(torch.load(BASE/'print37.pt',map_location='cpu',weights_only=True))
    c.require(eng.digest(net)==ref['setup']['train']['source'], '초기 CNN 지문 불일치')
    nets,meta=eng.prepare(eng.Runner(net.eval()),training,dest,ref['plan']['prior'],step=step)
    c.require(all(meta[k]['trained']==ref['setup'][k]['trained'] for k in ('train','vit')),
              '복원 가중치 불일치 · 원래 Windows PC의 private-40 폴더를 사용하세요.')
    c.require(sha(dest/FILES['fp32'])==digits41.FINAL,'복원 ONNX 지문 불일치 · 원래 FP32 파일이 필요합니다.')
    return nets['cnn'], nets['vit'], nets['fp32'], digits41.cpu_model(dest/FILES['fp32'])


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


def main():
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    root = Path.home()/'credit33-results'
    ref = reference(root)
    paths = locate(root,ref)
    missing = [FILES[k] for k in FILES if k not in paths]
    if '--preflight' in sys.argv:
        print('preflight · missing', missing, flush=True)
        return
    if missing:
        print('누락 또는 지문 불일치 · '+', '.join(missing),flush=True)
        print('가중치를 옮겼다면 private-40 폴더 또는 파일이 있는 폴더를 선택하세요. 취소하면 복원 방법을 안내합니다.')
        try:
            import tkinter as tk
            from tkinter.filedialog import askdirectory
            ui=tk.Tk()
            ui.withdraw()
            try:
                selected=askdirectory(title='40단계 가중치 폴더 선택 · 없으면 취소', parent=ui)
            finally:
                ui.destroy()
        except Exception as exc:
            if not isinstance(exc, (ImportError,RuntimeError)) and type(exc).__name__!='TclError':
                raise
            selected=input('가중치 폴더 경로 입력 또는 Enter > ').strip().strip('"')
        if selected:
            paths.update(locate(Path(selected),ref))
    rebuild = len(paths)!=len(FILES)
    if rebuild:
        print('없는 파일 · '+', '.join(FILES[k] for k in FILES if k not in paths))
        print('선택 사항 · 기존 40단계 학습 칸으로 CPU 재학습 후 지문이 일치할 때만 진단합니다.')
        c.require(input('로컬 복원 실행은 R 입력 후 Enter, 종료는 Enter > ').strip().upper()=='R',
                  '기존 가중치 폴더를 확인해 주세요. 원본과 키는 보내지 마세요.')
    root.mkdir(exist_ok=True)
    if not rebuild:
        meta = ref['setup']['files']
        cnn = load_model(AmountNet,paths['cnn'],meta['cnn']['sha256'])
        vit = load_model(eng.StripViT,paths['vit'],meta['vit']['sha256'])
        forward = digits41.cpu_model(paths['fp32'])
        fp = eng.Runner(eng.session(paths['fp32']))
        print('기존 가중치 3개 확인 · 재학습 없음',flush=True)
    rows, training = collect_target(ref,rebuild)
    if rebuild:
        import tempfile
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            cnn,vit,fp,forward=recover_models(training,ref,Path(tmp)/'restored')
    diagnose(root,ref,rows,cnn,vit,fp,forward,rebuild)


@torch.inference_mode()
def diagnose(root,ref,rows,cnn,vit,fp,forward,rebuild):
    out = dict(registration=False, independent=False, recovered=rebuild,version='41.1')
    if (HERE/'fixture.npz').exists():
        out['mock_review'] = demo(forward)
        print(out['mock_review'],flush=True)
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
