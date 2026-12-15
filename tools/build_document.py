"""Stage 12. Bundle only the saved feature vectors and boundary predictions."""
import nbformat as nb
import json,base64
from hashlib import sha256
from itertools import groupby
from pathlib import Path
from tools.checks import fixtures

ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'records'

def pack():
    meta=json.loads((R/'07/inputs.json').read_text())
    known=(R/'07/features.f32').read_bytes()
    unknown=(R/'12/unknown.f32').read_bytes()
    assert sha256(known).hexdigest()==meta['feature_sha256']
    assert sha256(unknown).hexdigest()==json.loads((R/'12/unknown.json').read_text())['sha256']
    groups=fixtures()
    classes=['application','business','financial','tax','account']
    def packet(pages):
        ids=[meta['keys'].index(p['key']) for p in pages]
        docs=[]
        i=1
        for _,items in groupby(pages,lambda p:p['doc']):
            rows=list(items)
            docs.append((i,i+len(rows)-1,classes.index(rows[0]['kind'])))
            i+=len(rows)
        return dict(ids=ids,docs=docs)
    unique={p['key']:p for group in groups[:6] for p in group}
    train=packet(list(unique.values()))
    assert len(train['docs'])==7
    dev=[packet(g) for g in groups[6:]]
    sub=json.loads((R/'11/submission.json').read_text())
    for name,case in sub['results'].items():
        for i,g in enumerate(dev,1):
            starts=[1]+[r['right_page'] for r in case['rows'] if r['packet']==i and r['int8']>=0]+[len(g['ids'])+1]
            g[name]=[(a,b-1) for a,b in zip(starts,starts[1:])]
    buf=known+unknown
    inputs={p:sha256((R/p).read_bytes()).hexdigest() for p in ['07/inputs.json','11/submission.json','12/unknown.json']}
    return dict(train=train,dev=dev,classes=classes,features=base64.b64encode(buf).decode(),
                sha256=sha256(buf).hexdigest(),inputs=inputs)

def build():
    n=nb.v4.new_notebook(metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'language_info':{'name':'python'},'kaggle':{'accelerator':'none','isInternetEnabled':False}})
    def cell(text,md=False):
        c=(nb.v4.new_markdown_cell if md else nb.v4.new_code_cell)(text.strip())
        c.id='document-'+str(len(n.cells)+1)
        n.cells.append(c)
    cell('''# 1. 여기부터 실행하세요 · CPU / 인터넷과 추가 파일 불필요
import os, torch
from pathlib import Path
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
print("1번 완료 · PyTorch",torch.__version__,Path.cwd())
print("다음 셀에서 네 곳을 작성하세요.")''')
    cell("""## 2. 분할한 문서가 어떤 서류인지 분류하기

15쪽 접수 건에서 1~3쪽과 4~5쪽은 서로 다른 기업의 신청서입니다. 둘 다 신청서로 분류해도 하나로 합쳤다면 실패입니다. 이번에는 5종 분류기를 직접 학습하고 경계 오류가 분류에 미치는 영향을 확인합니다.

- 아래 첫 줄 %%writefile을 유지하고 네 곳을 작성하세요. 입력은 ResNet-18로 미리 계산한 쪽별 512차원 특징입니다. 첫 쪽과 전체 쪽 평균을 연결하면 1,024차원이 됩니다.
- 출력 열의 순서는 여신 신청서, 사업자등록증, 재무제표, 납세증명서, 거래내역서입니다. 최대 확률이 0.8 미만이면 -1로 보류합니다. 미지원 서류는 별도로 시험합니다.
- 입력 1~3쪽은 파이썬 슬라이스 [0:3]입니다. 구간 길이가 1이어도 출력의 첫 축을 유지하세요. 수정하면 2번부터 다시 실행하세요.""",True)
    cell('%%writefile document_stage12.py\n'+(ROOT/'templates/document.py').read_text())
    cell("""## 3. 이 셀은 그대로 실행하세요

분류층만 실제로 학습합니다. 기존 7단계 이미지 특징과 11단계 제출본의 INT8 판정을 사용합니다. PDF 렌더링, OCR과 경계 모델은 이 노트북에서 다시 실행하지 않습니다. 시드 14, Adam 0.005, 전체 배치 80회입니다.

- truth는 정답 구간, recorded는 OCR 단서를 사용한 예측 구간, missing은 쪽 번호를 읽지 못한 예측 구간입니다. 오류 전파를 보기 위해 검수 보류 정책을 적용하기 전 구간을 채점합니다.
- 구간이 정확히 일치할 때만 분류 결과를 채점합니다. 경계 불일치는 별도 집계합니다. 미지원 문서를 통과시킨 경우도 그대로 기록합니다.
- 가상 학습 자료 7건과 개발 6묶음은 서로 다른 문서이지만 양식을 공유합니다. 개발용 원본 7건이 여러 묶음에 반복됩니다. 새 양식 성능이나 운영 보류 기준을 판단할 수 없습니다.

**검사 및 학습 완료**가 뜨면 마지막 document-local-…zip만 보내세요. 작성한 노트북은 세션 종료 전 별도로 저장하세요.""",True)
    cell('# 3. 구현 검사와 분류층 학습\n'+(ROOT/'tools/check_document.py').read_text()+
         '\nrun_document(Path.cwd(),'+repr(pack())+')')
    nb.validate(n)
    nb.write(n,ROOT/'notebooks/12-document.ipynb')

if __name__=='__main__':
    build()
