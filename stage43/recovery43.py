"""Resolve only known local artifacts. Rebuild from the original training split only."""
import inspect
import json
import time
import torch
from run import base, c, eng, stable_digest

LABELS={'matched':'원본 일치','missing':'찾지 못함','mismatch':'지문 불일치','unreadable':'읽기 실패'}


def discover(root,ref,project):
    meta=ref['setup']['files']
    names={v:k for k,v in base.FILES.items()}
    by_size={meta[k]['bytes']:k for k in base.FILES}
    paths={}
    status=dict.fromkeys(base.FILES,'missing')
    # Do not recurse through a user's home or deserialize candidate checkpoints.
    folders=[root]
    for parent in dict.fromkeys([root,project,project/'credit33-results']):
        if parent!=project:
            folders.append(parent)
        folders.extend(sorted(parent.glob('private-40*')))
    for folder in dict.fromkeys(folders):
        if not folder.is_dir():
            continue
        try:
            files=sorted(folder.iterdir())
        except OSError:
            continue
        for path in files:
            if path.suffix.lower() not in ('.pt','.onnx'):
                continue
            hint=names.get(path.name.lower())
            try:
                if not path.is_file():
                    continue
                key=by_size.get(path.stat().st_size)
                if key and key not in paths and base.sha(path)==meta[key]['sha256']:
                    paths[key]=path
                    status[key]='matched'
                elif (hint or key) and (hint or key) not in paths:
                    status[hint or key]='mismatch'
            except OSError:
                if hint and hint not in paths:
                    status[hint]='unreadable'
    return paths,status


def read_policy(path,expected,selection):
    try:
        rule=json.loads(path.read_bytes())
        if (isinstance(rule,dict) and rule.get('selection')==selection
                and stable_digest(rule)==expected):
            return rule
    except (OSError,ValueError,RecursionError):
        pass
    return None


def plan(root,ref,project,expected,selection):
    paths,status=discover(root,ref,project)
    rule=read_policy(root/'policy-42-v1.json',expected,selection)
    print('42 검수 기준 ·', '지문 일치' if rule else '원래 절차로 재구성',flush=True)
    for k,name in base.FILES.items():
        action='재사용' if k in paths else '로컬 복원 예정'
        if k=='fp32' and rule is not None:
            action='기존 42 기준 사용으로 생략'
        print(name,'·',LABELS[status[k]],'·',action,flush=True)
    return paths,status,rule


def rebuild(key,rows,ref):
    from practice.my_vit import step
    if key=='vit':
        net,log=eng.finetune_vit(rows,step=step)
    else:
        sha=ref['plan']['previous']['previous']['models']['print']
        start=base.load_model(base.AmountNet,base.BASE/'print37.pt',sha)
        reader,log=eng.train(start,rows)
        net=reader.net
    source=ref['setup']['train' if key=='cnn' else 'vit']['source']
    c.require(log['source']==source,key+' 초기 상태 불일치')
    return net.eval()


def recreate(key,rows,ref,expected):
    # 40 called credit29.reader.setup() (flush denormals); 42 starts in a fresh process.
    try:
        for flush in (True,False):
            torch.set_flush_denormal(flush)
            print('40 복원 ·',base.FILES[key], '·',len(rows),'칸 · CPU 설정',int(flush),flush=True)
            net=rebuild(key,rows,ref)
            if eng.digest(net)==expected:
                return net,flush
    finally:
        torch.set_flush_denormal(False)
    raise c.Stop('40 '+base.FILES[key]+' 재학습 지문 불일치 · 40을 실행한 Windows 환경과 기존 모델을 확인하세요. 새 평가 없음.')


def export_fp32(cnn,image,path):
    dummy=torch.from_numpy(image)[None,None]
    args={'dynamo':False} if 'dynamo' in inspect.signature(torch.onnx.export).parameters else {}
    torch.onnx.export(cnn.net.eval(),dummy,str(path),opset_version=17,
                      input_names=['ink'],output_names=['logits'],**args)
    eng.onnx.checker.check_model(str(path))


def load_models(ref,request,root,first):
    paths,status,rule=request
    meta=ref['setup']
    needed=['cnn','vit']+(['fp32'] if rule is None else [])
    report=dict(discovery=status,restored=[],flush={},fp32_required=rule is None)
    missing=[key for key in needed if key not in paths]
    if missing:
        rows=[(eng.transform(a,'original'),y) for page in first for a,y in page]
        dest=root/('private-40-recovered-'+str(time.time_ns()))
        dest.mkdir(mode=0o700)
    nets={}
    for key,cls,entry in [('cnn',base.AmountNet,'train'),('vit',eng.StripViT,'vit')]:
        expected=meta[entry]['trained']
        if key in paths:
            path=paths[key]
            sha=meta['files'][key]['sha256']
        else:
            net,flush=recreate(key,rows,ref,expected)
            report['flush'][key]=flush
            path=dest/base.FILES[key]
            torch.save(net.state_dict(),path)
            sha=base.sha(path)
            report['restored'].append(key)
        nets[key]=base.load_model(cls,path,sha)
        c.require(eng.digest(nets[key].net)==expected,key+' 재로딩 상태 지문 불일치')
        print('40 ·',base.FILES[key],'가중치 확인 완료',flush=True)
    fp=None
    if rule is None:
        if 'fp32' in paths:
            path=paths['fp32']
        else:
            path=dest/base.FILES['fp32']
            export_fp32(nets['cnn'],rows[0][0],path)
            report['restored'].append('fp32')
        c.require(base.sha(path)==meta['files']['fp32']['sha256'],
                  '40 FP32 지문 불일치 · 기존 policy-42-v1.json 또는 40 FP32를 확인하세요. 새 평가 없음.')
        fp=eng.Runner(eng.session(path))
    return nets['cnn'],nets['vit'],fp,report
