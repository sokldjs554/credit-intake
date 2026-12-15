"""Train and compare four prespecified conditions using the previous stage as development data."""
import hashlib,json,random,platform,runpy,zipfile
from pathlib import Path
from statistics import mean
import torch
from torch import nn


def verify_recovery(student,parse,feature):
    select,drop,hints=[student[k] for k in ['choose_number','drop_inputs','batch_hints']]
    def invalid(p):
        try:drop([],p,4)
        except ValueError:return True
        return False
    pairs=[('1/2','2/2'),(None,'1/1'),('2/3','1/2')]
    copy=pairs.copy()
    state=random.getstate()
    def seeded():
        for seed in (14,37,83):
            rng=random.Random(seed)
            expected=[tuple(None if rng.random()<.5 else text for text in pair) for pair in pairs]
            if drop(pairs,.5,seed)!=expected:return False
        return True
    def tensor(batch):
        actual=hints(batch,feature)
        return (isinstance(actual,torch.Tensor) and actual.dtype==torch.float32 and actual.device.type=='cpu'
                and actual.shape==(len(batch),5) and actual.tolist()==[feature(*p) for p in batch])
    tests=[
        ('서로 같은 유효 원문',lambda:select(['',None,' 2 / 03 ','2/3'],parse)=='2/3'),
        ('판독 불가 보류',lambda:select([],parse) is None and select(['2/1','1/','X'],parse) is None),
        ('다수결 금지',lambda:select(['1/2','1/2','2/2'],parse) is None),
        ('입력 순서 독립',lambda:select(['3/3','1/2'],parse) is None and select(['?','1/2'],parse)=='1/2'),
        ('확률 0과 1',lambda:drop(pairs,0,3)==copy and drop(pairs,1,3)==[(None,None)]*3),
        ('잘못된 확률',lambda:all(invalid(x) for x in (-.2,1.01,float('nan')))),
        ('두 쪽 독립 추출과 시드',seeded),
        ('입력과 전역 난수 보존',lambda:pairs==copy and random.getstate()==state),
        ('누락 포함 다섯 단서',lambda:tensor(pairs) and tensor([(None,None)])),
        ('빈 텐서 차원',lambda:tensor([]))]
    passed,failed=[],[]
    for label,test in tests:
        try:
            if test():passed.append(label)
            else:failed.append(label)
        except Exception as e:failed.append(label+' · '+str(e)[:85])
    print(f'검사 {len(passed)}/10 통과')
    if failed:raise AssertionError('2번을 수정하고 2, 3을 다시 실행하세요.\n'+'\n'.join(failed))
    return passed


def matrix(info,buf):
    if hashlib.sha256(buf).hexdigest()!=info['feature_sha256']:
        raise ValueError('저장된 이미지 특징 파일 해시가 다릅니다.')
    return torch.frombuffer(bytearray(buf),dtype=torch.float32).reshape(-1,512)


def compare_recovery(student,api,source,training,info,features,base):
    train=dict(zip(source['keys'],matrix(source,training)))
    development=matrix(info,features).reshape(4,144,512)
    assert not set(train).intersection(info['keys'])
    coupled=student['batch_hints']
    parse=api['parse_footer']
    feature=api['footer_features']
    class Head(nn.Module):
        def __init__(self):
            super().__init__()
            self.layer=nn.Linear(2053,1)
            nn.init.zeros_(self.layer.weight)
            nn.init.zeros_(self.layer.bias)
        def forward(self,x,h):
            return self.layer(api['fuse'](x[:,0],x[:,1],h,'hybrid')).squeeze(-1)
    def stack(vec,rows):
        return torch.stack([torch.stack([vec[a],vec[b]]) for a,b,y,k in rows])
    nets={}
    for seed in [14,37,83]:
        print("시드",seed,"· 원본 학습과 번호 누락 학습",flush=True)
        batches=[api['sample_batch'](source['train'],8,seed+1000*j) for j in range(60)]
        for masking in [False,True]:
            model=Head()
            loader=[]
            for step,rows in enumerate(batches):
                texts=[(source['raw'][a],source['raw'][b]) for a,b,y,k in rows]
                if masking:texts=student['drop_inputs'](texts,.5,seed+1000*step+500000)
                loader.append((stack(train,rows),coupled(texts,feature),torch.tensor([p[2] for p in rows],dtype=torch.float32)))
            opt=torch.optim.SGD(model.parameters(),lr=.2)
            api['train_epoch'](model,loader,opt,api['boundary_loss'],'cpu')
            nets[seed,masking]=model.eval()
    output={}
    for idx,(condition,group) in enumerate(info['conditions'].items()):
        rows=group['rows']
        fixed={k:r['fixed'] for k,r in group['evidence'].items()}
        search={}
        for k,r in group['evidence'].items():
            readings=[r['fixed']]+[s for region in r['regions'] for s in region['raw']]
            search[k]=student['choose_number'](readings,parse)
        views=stack(dict(zip(info['keys'],development[idx])),[r[2:] for r in rows])
        result={'runs':{},'means':{},'ocr_rule':{}}
        for name,texts in [('fixed',fixed),('search',search)]:
            parsed={k:parse(v) for k,v in texts.items()}
            rule=[None if parsed[b] is None else int(parsed[b][0]==1) for p,i,a,b,y,k in rows]
            result['ocr_rule'][name]=dict(valid_pages=sum(v is not None for v in parsed.values()),
                                          metrics=api['metrics'](rows,rule))
            inputs=coupled([(texts[a],texts[b]) for p,i,a,b,y,k in rows],feature)
            for seed in [14,37,83]:
                run=result['runs'].setdefault(str(seed),{})
                for masking in (False,True):
                    key=name+('_drop' if masking else '')
                    with torch.no_grad():z=nets[seed,masking](views,inputs)
                    if key=='fixed':
                        prior=torch.tensor(base[condition][str(seed)])
                        if not torch.allclose(z,prior,atol=1e-5,rtol=1e-5) or not torch.equal(z>=0,prior>=0):
                            raise AssertionError('8단계 고정 영역 기준값 재현 실패 · batch_hints를 점검하세요.')
                    run[key]=api['grade'](rows,z)
        print(condition,'· 판독 가능한 쪽 수',*[r['valid_pages'] for r in result['ocr_rule'].values()])
        for key in ('fixed','search','fixed_drop','search_drop'):
            means={}
            for stage in ('before','review_simulation'):
                items=[v[key][stage] for v in result['runs'].values()]
                means[stage]={k:mean(m[k] for m in items) for k in items[0]}
                for v in result['runs'].values():
                    def exact(which):
                        g=v[which]
                        return api['packet_exact']([(p,i,y,y if stage!='before' and (p,i) in g['selected']
                          else int(z>=0)) for (p,i,a,b,y,k),z in zip(rows,g['logits'])])
                    v[key].setdefault('paired',{})[stage]=api['paired_change'](exact('fixed'),exact(key))
            result['means'][key]=means
            means['gate']=api['passes_gate'](result['means']['fixed']['review_simulation'],means['review_simulation'])
            m=means['before']
            print(key,'전체 일치',round(m['exact_packets'],2),'/ 12 · 경계 누락',round(m['missed_same']+m['missed_cross'],2),
                  '· 과분할',round(m['false_splits'],2),'· 검토 후 기준',means['gate'])
        output[condition]=result
    return output


def run_recovery(root,api,source,training,info,features,base,hashes):
    from IPython.display import FileLink, display
    path=root/'recovery_stage09.py'
    if not path.exists():raise FileNotFoundError('2번 셀을 먼저 실행하세요.')
    code=path.read_bytes()
    if any(line.lstrip().startswith(b'raise NotImplementedError') for line in code.splitlines()):
        print('2번 셀의 세 함수를 작성하고 2번과 3번을 다시 실행하세요.')
        return
    student=runpy.run_path(str(path))
    tests=verify_recovery(student,api['parse_footer'],api['footer_features'])
    threads=torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        result=compare_recovery(student,api,source,training,info,features,base)
    finally:torch.set_num_threads(threads)
    digest=hashlib.sha256(code).hexdigest()
    record=dict(stage='recovery-v1',source_sha256=digest,inputs=hashes,tests=tests,results=result,
                python=platform.python_version(),torch=str(torch.__version__),synthetic=True,
                reused_development_set=True,cached_features=True,review_is_oracle=True)
    dest=root/f'recovery-local-{digest[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('models/recovery.py',code)
        z.writestr('validation.json',json.dumps(record,ensure_ascii=False,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:assert z.testzip() is None and z.read('models/recovery.py')==code
    tmp.replace(dest)
    print("개발 실험 완료 · 독립 평가 전")
    print("이번 실행에서 나온 파일",dest)
    display(FileLink(dest.name))
