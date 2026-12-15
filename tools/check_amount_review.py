"""Exercise a conservative secondary check, leaving stage 14 values immutable."""
from pathlib import Path
from hashlib import sha256
from PIL import Image
from io import BytesIO
import numpy as np
import runpy,json,zipfile,base64

def check_user(user,parse):
    runs,marks,review=[user[k] for k in ('ink_runs','small_marks','review_amount')]
    a=np.full((10,12),255,np.uint8)
    a[:,0:2]=0
    a[6:,4:6]=199
    a[0:3,7]=0
    a[1:9,10:]=50
    empty=np.full_like(a,200)
    solid=np.zeros_like(a)
    def cell(img,s='5,000원',second='5000 원'):
        return dict(value=s,second=second,gray=img.copy())
    ok=cell(a)
    lost=cell(a,'5000원')
    bad=cell(solid,second='50원')
    probes=[(runs,[a],[(0,2),(4,6),(7,8),(10,12)]),(runs,[empty],[]),
            (runs,[solid],[(0,12)]),(marks,[empty],None),(marks,[solid],0),
            (marks,[a],1),(marks,[np.pad(a,((12,0),(0,0)),constant_values=255)],1)]
    for initial,cells,ink,want in [
        (None,[ok],True,(None,'blocked')),(0,[ok],True,(None,'blocked')),
        (-1,[ok],False,(None,'blocked')),(5000,[],False,(None,'blocked')),
        (5000,[lost],False,(5000,'ready')),(5000,[lost],True,(None,'ink')),
        (5000,[ok],True,(5000,'ready')),(5000,[ok,bad],False,(None,'ocr')),
        (5000,[lost,bad],True,(None,'ocr')),(5000,[cell(empty,'5000 원')],True,(None,'ink')),
        (5000,[cell(a,'500원')],True,(None,'ocr')),(5000,[cell(a,second='5천원')],True,(5000,'ready'))]:
        probes.append((review,[initial,cells,parse,ink],want))
    for i,(fn,args,want) in enumerate(probes,1):
        before=repr(args)
        actual=fn(*args)
        if actual!=want or repr(args)!=before:
            raise AssertionError(f'{i}번 {fn.__name__} · 기대 {want!r} · 실제 {actual!r} · 입력 변경 여부도 확인하세요.')
    print('구현 검사',len(probes),'건 통과')
    return len(probes)

def evaluate(user,parse,items):
    rows=[]
    for t in items:
        cells=[]
        for raw in t['cells']:
            img=Image.open(BytesIO(base64.b64decode(raw['png'])))
            cells.append(dict(id=raw['id'],gray=np.array(img.convert('L')),value=raw['value'],second=raw['second']))
        initial=t['initial']
        out={'base':(initial,'ready') if initial and initial>0 else (None,'blocked')}
        for name,flag in [('ocr',False),('ink',True)]:
            value,reason=user['review_amount'](initial,cells,parse,flag)
            if value is not None and (value!=initial or value<=0):
                raise AssertionError('금액을 새로 채우거나 수정하면 안 됩니다.')
            out[name]=(value,reason)
        trace=[dict(id=c['id'],value=c['value'],second=c['second'],marks=user['small_marks'](c['gray'])) for c in cells]
        rows.append(dict(key=t['key'],condition=t['condition'],target=t['expected'],initial=initial,
                         evidence=trace,methods=out))
    summary={}
    for mode in ['clean','blur']:
        selected=[r for r in rows if r['condition']==mode]
        summary[mode]={}
        for name in ['base','ocr','ink']:
            counts=dict(correct=0,unsafe=0,held_positive=0,held_other=0)
            for r in selected:
                v=r['methods'][name][0]
                y=r['target']
                if v is not None:
                    key='correct' if v==y and v>0 else 'unsafe'
                else:
                    key='held_positive' if y is not None and y>0 else 'held_other'
                counts[key]+=1
            summary[mode][name]=counts
            print(mode,name,'정상 전달',counts['correct'],'위험 전달',counts['unsafe'],'양수 보류',counts['held_positive'])
    return dict(rows=rows,summary=summary)

def run_review(root,parse,data,hashes):
    from IPython.display import display,FileLink
    path=root/'review_stage15.py'
    if not path.exists():raise FileNotFoundError('1번과 2번을 먼저 실행하세요.')
    code=path.read_bytes()
    if any(x.lstrip().startswith(b'raise NotImplementedError') for x in code.splitlines()):
        print('2번의 세 함수를 작성하고 2번과 3번을 다시 실행하세요. 이번에는 ZIP을 만들지 않았습니다.')
        return
    user=runpy.run_path(str(path))
    tests=check_user(user,parse)
    results={}
    for key in ['development','regression']:
        print('새 개발 자료' if key=='development' else '14단계 회귀 자료')
        results[key]=evaluate(user,parse,data[key])
    k=next(r for r in results['regression']['rows'] if r['key']=='K11' and r['condition']=='blur')
    print('K11 흐림',k['evidence'],k['methods'])
    digest=sha256(code).hexdigest()
    report=dict(stage='amount-review-v1',synthetic=True,tests=tests,source_sha256=digest,inputs=hashes,results=results)
    dest=root/f'amount-review-local-{digest[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    def scalar(x):
        if isinstance(x,np.generic):return x.item()
        raise TypeError(type(x))
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('extract/amount_review.py',code)
        z.writestr('validation.json',json.dumps(report,ensure_ascii=False,allow_nan=False,default=scalar))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('extract/amount_review.py')==code
    tmp.replace(dest)
    print('검사 및 비교 완료',dest)
    display(FileLink(dest.name))
