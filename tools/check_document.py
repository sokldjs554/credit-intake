"""Five-way document classification using frozen development inputs."""
import base64, json, math, runpy, zipfile
from hashlib import sha256
from pathlib import Path
import torch

def require(ok,label):
    if not ok:
        raise AssertionError(label+' · 2번을 수정하고 2번과 3번을 다시 실행하세요.')

def expect_bad(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('잘못된 입력을 ValueError로 거부하세요.')

def check_user(user):
    Head,train,decide=(user[k] for k in ('DocumentHead','train_step','decide'))
    m=Head(dim=2,classes=3)
    require(isinstance(m.fc,torch.nn.Linear) and tuple(m.fc.weight.shape)==(3,4),'분류층 차원')
    f=torch.tensor([[1.,3.],[2.,8.],[5.,4.],[7.,9.]])
    spans=[(1,1),(2,4)]
    x=torch.tensor([[1.,3.,1.,3.],[2.,8.,14/3,7.]])
    expected=m.fc(x)
    z=m(f,spans)
    require(z.shape==(2,3) and torch.allclose(z,expected),'첫 쪽과 구간 평균 결합')
    require(m(f,[(4,4)]).shape==(1,3),'마지막 한 쪽')
    for bad in [[],[(0,2)],[(2,1)],[(1,5)]]:
        expect_bad(lambda:m(f,bad))
    y=torch.tensor([2,0])
    ref=torch.nn.functional.cross_entropy(expected,y)
    gradients=torch.autograd.grad(ref,m.fc.parameters())
    after=[p.detach()-0.02*g for p,g in zip(m.fc.parameters(),gradients)]
    for p in m.parameters():
        p.grad=torch.ones_like(p)
    m.eval()
    opt=torch.optim.SGD(m.parameters(),lr=.02)
    loss=train(m,opt,f,spans,y)
    require(m.training and isinstance(loss,float) and abs(loss-ref.item())<1e-5,'학습 모드와 손실')
    require(all(torch.allclose(p,v,atol=1e-6) for p,v in zip(m.fc.parameters(),after)),'기울기 초기화와 갱신')
    t=torch.tensor([[0.,0.],[1.,9.],[float('nan'),0.],[0.,-float('inf')]])
    require(decide(t,.5)==[0,1,-1,-1] and decide(t,.8)==[-1,1,-1,-1],'확률 기준과 비정상 출력 보류')
    for bad in [-.1,1.1,float('nan')]:
        expect_bad(lambda:decide(t,bad))
    print('구간 결합 · 학습 갱신 · 미지 문서 보류 검사 통과')

def infer(user,model,f,spans,threshold):
    with torch.inference_mode():
        z=model(f,spans)
        require(bool(torch.isfinite(z).all()),'비정상 로짓')
        pred=user['decide'](z,threshold)
        prob=z.softmax(1)
        expected=[int(p.argmax()) if p.max()>=threshold else -1 for p in prob]
        require(pred==expected,'실제 예측 확률의 보류 처리')
        return [dict(span=s,pred=int(p),probability=v) for s,p,v in zip(spans,pred,prob.tolist())]

def experiment(user,data):
    buf=base64.b64decode(data['features'])
    require(sha256(buf).hexdigest()==data['sha256'],'입력 특징 해시')
    features=torch.frombuffer(bytearray(buf),dtype=torch.float32).view(-1,512)
    train=data['train']
    dev=data['dev']
    ids=train['ids']
    require(len(ids)==len(set(ids))==16 and set(ids).isdisjoint(i for g in dev for i in g['ids']),'학습 중복')
    x=features[ids]
    spans=[(a,b) for a,b,y in train['docs']]
    y=torch.tensor([y for a,b,y in train['docs']])
    torch.manual_seed(14)
    model=user['DocumentHead']()
    opt=torch.optim.Adam(model.parameters(),lr=.005)
    losses=[user['train_step'](model,opt,x,spans,y) for _ in range(80)]
    require(all(math.isfinite(x) for x in losses) and losses[-1]<losses[0],'학습 손실')
    print('학습 문서 7건 · 손실',round(losses[0],4),'→',round(losses[-1],4))
    model.eval()
    report=dict(seed=14,threshold=.8,losses=losses,conditions={})
    for name in ['truth','recorded','missing']:
        rows=[]
        counts=dict(correct=0,wrong=0,held=0,broken=0,unmatched_outputs=0,exact_packets=0)
        for i,g in enumerate(dev,1):
            truth={(a,b):label for a,b,label in g['docs']}
            spans=list(truth) if name=='truth' else [tuple(x) for x in g[name]]
            pred=infer(user,model,features[g['ids']],spans,.8)
            lookup={tuple(v['span']):v['pred'] for v in pred}
            correct=0
            for s,label in truth.items():
                key=('broken' if s not in lookup else 'held' if lookup[s]==-1 else
                     'correct' if lookup[s]==label else 'wrong')
                counts[key]+=1
                correct+=int(key=='correct')
            counts['unmatched_outputs']+=len(lookup.keys()-truth.keys())
            counts['exact_packets']+=int(correct==len(truth)==len(pred))
            rows.append(dict(packet=i,truth=g['docs'],predictions=pred))
        report['conditions'][name]=dict(counts=counts,rows=rows)
        print(name,'정답',counts['correct'],'오분류',counts['wrong'],'보류',counts['held'],
              '경계 불일치',counts['broken'],'묶음 전체 일치',counts['exact_packets'],'/ 6')
    probes=infer(user,model,features[-3:],[(1,1),(2,2),(3,3)],.8)
    report['unsupported']=dict(rows=probes,accepted=sum(p['pred']!=-1 for p in probes))
    print('미지원 서류를 기존 종류로 잘못 통과시킨 수',report['unsupported']['accepted'],'/ 3')
    return report

def run_document(root,data):
    from IPython.display import FileLink,display
    path=root/'document_stage12.py'
    if not path.exists():
        raise FileNotFoundError('먼저 1번과 2번 셀을 실행하세요.')
    code=path.read_bytes()
    if any(s.lstrip().startswith(b'raise NotImplementedError') for s in code.splitlines()):
        print('2번의 네 곳을 작성한 뒤 2번과 3번을 다시 실행하세요. 이번에는 ZIP을 만들지 않았습니다.')
        return
    user=runpy.run_path(str(path))
    old=torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(7)
            check_user(user)
            report=experiment(user,data)
    finally:
        torch.set_num_threads(old)
    digest=sha256(code).hexdigest()
    report.update(stage='document-v1',source_sha256=digest,torch=str(torch.__version__),synthetic=True,
                  classes=data['classes'],inputs=data['inputs'],features_sha256=data['sha256'])
    dest=root/f'document-local-{digest[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('models/document.py',code)
        z.writestr('validation.json',json.dumps(report,allow_nan=False,ensure_ascii=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('models/document.py')==code
    tmp.replace(dest)
    print('검사 및 학습 완료',dest)
    display(FileLink(dest.name))
