"""Build one uploadable notebook with a checksummed feature table, no PDFs or installation."""
from pathlib import Path
from hashlib import sha256
import json,base64,lzma
from .train import dataset,examples,TRAIN,DEV
from .policy import R,load,vector
from .plan import jobs
from audit79 import rows

def payload():
    model=load()
    packets,_=dataset(R/'visual.jsonl')
    width=[len(model[k]['keys']) for k in ('single','window')]
    assert model['window']['keys'][:width[0]]==model['single']['keys']
    def subset(tags):
        return [(list(x.values()),y,w) for x,y,w in examples(packets,tags,True)]
    test=[]
    for (v,i,s,g),r in zip(jobs(),rows(R/'output.jsonl'),strict=True):
        if v=='repeat':
            continue
        assert (v,i)==(r['group'],r['packet'])
        truth=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
        for j,y in enumerate(truth):
            h=r['window'][j]
            test.append((list(vector(r,j).values()),y,h['single'],h['context'],v))
    return dict(train=subset(TRAIN),dev=subset(DEV),test=test,widths=width)

def create():
    blob=lzma.compress(json.dumps(payload(),separators=(',',':')).encode())
    h=sha256(blob).hexdigest()
    data=base64.b64encode(blob).decode()
    body=Path(__file__).with_name('gpu.py').read_text()
    header="""# 79단계 | 낱장과 앞뒤 두 쪽을 함께 보는 분류기
Kaggle에서 GPU T4를 선택하고 Run All을 누르세요. 인터넷과 Add Input이 필요 없습니다.
학습과 체크포인트 선택은 과거 자료로만 합니다. 시험 결과는 선택 후 대조합니다.
본문에는 공개 서식의 숫자 특징과 정답, 대조 점수가 들어 있습니다. 원본 PDF, 고객 자료, 인증키가 없습니다.
실측은 이미 GPU에 있는 특징의 분류 시간입니다. OCR, 전처리, 대기열 정책과 전체 PDF 시간은 포함하지 않습니다.
두 모델의 match와 both_match를 확인하세요. false이면 차이가 있는 상태 그대로 결과 JSON을 보관하세요."""
    cells=[]
    def add(text,md=False):
        d=dict(cell_type='markdown' if md else 'code',metadata={},source=text.splitlines(keepends=True))
        if not md:
            d.update(execution_count=None,outputs=[])
        cells.append(d)
    add(header,True)
    add(body)
    add("""# 숫자 특징만 복원합니다. 아래 압축 문자열을 편집하지 마세요.
import base64, hashlib, lzma
packed=base64.b64decode((
"""+''.join(repr(data[i:i+100])+'\n' for i in range(0,len(data),100))+"""))
fingerprint=hashlib.sha256(packed).hexdigest()
if fingerprint!='"""+h+"""':
    raise ValueError('압축 데이터 지문 불일치')
features=json.loads(lzma.decompress(packed))
print('학습, 개발, 시험',*[len(features[k]) for k in ('train','dev','test')])
""")
    cells[-1]['metadata']={'collapsed':True,'jupyter':{'source_hidden':True}}
    add("""result=run(features,'cuda')
result['input_sha256']=fingerprint
dest=Path('/kaggle/working/gpu79-result.json')
dest.write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf8')
print('CPU 기준 대조',result['both_match'],'결과 저장',dest)
""")
    return dict(cells=cells,nbformat=4,nbformat_minor=4,metadata={'kernelspec':{
        'name':'python3','language':'python','display_name':'Python 3'}})

if __name__=='__main__':
    Path('gpu79.ipynb').write_text(json.dumps(create(),ensure_ascii=False))
