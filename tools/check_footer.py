"""Three paired CPU runs on the saved synthetic development inputs only."""
from pathlib import Path
import hashlib, json, platform, runpy, zipfile
import torch
from torch import nn
from collections import Counter


def check_footer(module):
    parse,features,fuse=[module[k] for k in ['parse_footer','footer_features','fuse']]
    left=torch.tensor([[3.,4.],[0.,0.]])
    right=torch.tensor([[0.,4.],[4.,3.]])
    extra=torch.tensor([[0.,1.,0.,0.,0.],[1.,0.,1.,0.,0.]])
    saved=[x.clone() for x in (left,right,extra)]
    pair=torch.tensor([[.6,.8,0.,1.,1.,0.,0.,1.],[0.,0.,.8,.6,.8,.6,0.,0.]])
    def check(mode,expected):
        out=fuse(left,right,extra,mode)
        return out.shape==expected.shape and torch.allclose(out,expected)
    def invalid_mode():
        try:
            fuse(left,right,extra,'typo')
        except ValueError:
            return True
        return False
    tests=[
        ('공백과 세 자리',lambda:parse(' 2 / 13 ')==(2,13) and parse('112/112')==(112,112)),
        ('비정상 번호 보류',lambda:all(parse(x) is None for x in [None,3,'','0/4','4/2','1/0','1000/1001','4/8원','O/5','１/３'])),
        ('이어지는 쪽',lambda:features('2/4','3/4')==[0,1,0,0,0]),
        ('새 문서와 다른 전체 쪽 수',lambda:features('3/3','1/2')==[1,0,1,0,0] and features('1/2','2/3')==[0,0,0,0,0]),
        ('한쪽 누락',lambda:features(None,'1/2')==[1,0,0,1,0] and features('1/1','?')==[0,0,1,0,1]),
        ('양쪽 누락',lambda:features(None,None)==[0,0,0,1,1]),
        ('현재 쪽 정규화',lambda:check('single',pair[:,2:4])),
        ('각 블록의 정규화와 영벡터',lambda:check('pair',pair)),
        ('OCR 결합과 배치 차원',lambda:check('hybrid',torch.cat([pair,extra],1)) and fuse(left[:1],right[:1],extra[:1],'hybrid').shape==(1,13)),
        ('잘못된 모드와 입력 보존',lambda:invalid_mode() and all(torch.equal(a,b) for a,b in zip(saved,[left,right,extra])))]
    passed,failed=[],[]
    for label,fn in tests:
        try:
            if fn():passed.append(label)
            else:failed.append(label)
        except Exception as exc:
            failed.append(f"{label} · {type(exc).__name__} {str(exc)[:100]}")
    print(f"검사 {len(passed)}/10 통과")
    if failed:raise AssertionError("셀 2를 수정한 뒤 2번과 3번을 다시 실행하세요.\n"+"\n".join(failed))
    return passed


def grade_dev(dev,logits,api):
    assert len(dev)==len(logits)==65 and torch.isfinite(logits).all()
    selection=api['select_review']([(r[0],r[1],z) for r,z in zip(dev,logits.tolist())])
    assert len(selection)==len(set(selection))==6
    result={'selected':selection,'logits':logits.tolist()}
    for setting in ('before','review_simulation'):
        rows=[]
        unique={}
        for (p,i,a,b,t,k),z in zip(dev,logits.tolist()):
            y=t if setting!='before' and (p,i) in selection else int(z>=0)
            rows.append((p,i,k,y))
            unique.setdefault((a,b),(k,y))
        report=api['score'](rows)
        tp=sum(k!='continue' and y==1 for _,_,k,y in rows)
        fn=report['missed_same']+report['missed_cross']
        fp=report['false_splits']
        report.update(precision=tp/max(tp+fp,1),recall=tp/max(tp+fn,1),f1=2*tp/max(2*tp+fp+fn,1))
        if setting=='before':
            result['unique_errors']=dict(Counter(k for k,y in unique.values() if (k!='continue')!=y))
        result[setting]=report
    return result


def compare(module,info,buf,api):
    if hashlib.sha256(buf).hexdigest()!=info['feature_sha256']:raise ValueError("특징 파일 불일치")
    matrix=torch.frombuffer(bytearray(buf),dtype=torch.float32).reshape(32,512)
    visual=dict(zip(info['keys'],matrix))
    text=info['raw']
    train=[tuple(x) for x in info['train']]
    dev=info['dev']
    assert not ({k for x in train for k in x[:2]} & {k for x in dev for k in x[2:4]})
    def batch(rows,masked=False):
        a,b,y,_=zip(*rows)
        images=torch.stack([torch.stack([visual[k] for k in side]) for side in [a,b]],dim=1)
        hints=[module['footer_features'](None,None) if masked else module['footer_features'](text[l],text[r]) for l,r in zip(a,b)]
        return images,torch.tensor(hints,dtype=torch.float32),torch.tensor(y,dtype=torch.float32)
    class Head(nn.Module):
        def __init__(self,mode,width):
            super().__init__()
            self.mode=mode
            self.fc=nn.Linear(width,1)
            nn.init.zeros_(self.fc.weight)
            nn.init.zeros_(self.fc.bias)
        def forward(self,images,hints):
            x=module['fuse'](images[:,0],images[:,1],hints,self.mode)
            return self.fc(x).squeeze(-1)
    parse=module['parse_footer']
    correct=sum(parse(text[k])==tuple(info['truth'][k]) for k in info['keys'])
    rule=[]
    for p,i,a,b,y,k in dev:
        value=parse(text[b])
        if value is not None:rule.append((p,i,k,int(value[0]==1)))
    naive={'deferred':len(dev)-len(rule),'metrics':api['score'](rule) if len(dev)==len(rule) else None}
    print("가상 서식 쪽 번호 OCR",correct,"/ 32 · 오른쪽 첫 쪽 규칙",naive)
    output={}
    devdata=[r[2:] for r in dev]
    for seed in (14,37,83):
        print("시드",seed,"· 동결한 특징으로 분류층 학습",flush=True)
        batches=[batch(api['sample_batch'](train,8,seed+1000*j)) for j in range(60)]
        report={}
        for mode,width in [('single',512),('pair',2048),('hybrid',2053)]:
            model=Head(mode,width)
            opt=torch.optim.SGD(model.parameters(),lr=.2)
            loss=api['train_epoch'](model,batches,opt,api['boundary_loss'],'cpu')
            for masked in ([False,True] if mode=='hybrid' else [False]):
                key='masked' if masked else mode
                value,z=api['evaluate'](model,[batch(devdata,masked)],api['boundary_loss'],'cpu')
                report[key]=dict(train_loss=loss,dev_loss=value,**grade_dev(dev,z,api))
        output[str(seed)]=report
    avg={}
    for mode in ['single','pair','hybrid','masked']:
        avg[mode]={}
        for stage in ['before','review_simulation']:
            metrics=[run[mode][stage] for run in output.values()]
            avg[mode][stage]={k:sum(v[k] for v in metrics)/len(metrics) for k in metrics[0]}
    print("평균 · 동종 누락 / 이종 누락 / 과분할 / 완전 일치 묶음 / F1")
    for mode,values in avg.items():
        for stage,m in values.items():
            print(mode,stage,*[round(m[k],3) for k in ['missed_same','missed_cross','false_splits','exact_packets','f1']])
    a,b=[avg[k]['review_simulation'] for k in ('pair','hybrid')]
    meets=(b['missed_same']<a['missed_same'] and b['false_splits']<=a['false_splits'] and b['exact_packets']>=a['exact_packets'])
    print("개발 기준 충족 여부",meets,"· 가상 서식만 사용, 독립 평가 전")
    return dict(runs=output,means=avg,ocr_correct=correct,rule=naive,meets_development_criterion=meets)


def run_footer(root,info,buf,api,hashes):
    from IPython.display import FileLink, display
    src=root/'footer_stage07.py'
    if not src.is_file():raise FileNotFoundError("수정한 노트북에서 1번과 2번을 먼저 실행하세요.")
    code=src.read_bytes()
    if any(line.lstrip().startswith(b"raise NotImplementedError") for line in code.splitlines()):
        print("셀 2의 세 함수를 작성하고 셀 2와 3을 다시 실행하세요.")
        return
    module=runpy.run_path(str(src))
    passed=check_footer(module)
    threads=torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        result=compare(module,info,buf,api)
    finally:
        torch.set_num_threads(threads)
    digest=hashlib.sha256(code).hexdigest()
    record=dict(stage="footer-v1",source_sha256=digest,previous=hashes,tests=passed,
                torch=str(torch.__version__),python=platform.python_version(),synthetic=True,
                cached_ocr_and_features=True,review_is_oracle=True,result=result)
    dest=root/f'footer-local-{digest[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('models/footer.py',code)
        z.writestr('validation.json',json.dumps(record,ensure_ascii=False,indent=2,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('models/footer.py')==code
    tmp.replace(dest)
    print("이번 실행에서 나온 파일",dest)
    display(FileLink(dest.name))
