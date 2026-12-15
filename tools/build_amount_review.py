import json,nbformat as nb
from pathlib import Path
from hashlib import sha256

ROOT=Path(__file__).resolve().parents[1]

def build():
    paths=['records/15/cells.json','extract/application_amount.py','records/14/holdout/results.json']
    hashes={k:sha256((ROOT/k).read_bytes()).hexdigest() for k in paths}
    assert hashes[paths[1]]==json.loads((ROOT/'records/14/submission.json').read_text())['source_sha256']
    data=json.loads((ROOT/paths[0]).read_text())
    sample=next(r['cells'][0] for r in data['regression'] if r['key']=='K11' and r['condition']=='blur')
    n=nb.v4.new_notebook(metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'language_info':{'name':'python'},'kaggle':{'accelerator':'none','isInternetEnabled':False}})
    def cell(text,md=False):
        c=(nb.v4.new_markdown_cell if md else nb.v4.new_code_cell)(text.strip())
        c.id='amount-review-'+str(len(n.cells)+1)
        n.cells.append(c)
    cell('''# 1. 여기부터 실행하세요 · CPU / Internet OFF / 별도 파일 없음
import os,base64
from io import BytesIO
from pathlib import Path
from IPython.display import display
from PIL import Image
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
print("K11 · 두 OCR 결과가 모두 7111 원입니다. 아래에서 71 뒤의 작은 획을 찾아보세요.")
'''+f"im=Image.open(BytesIO(base64.b64decode({sample['png']!r})))\n"+'''
display(im.resize((im.width*2,im.height*2)))
print("1번 완료 · 다음 코드 셀 세 곳을 직접 작성하세요.")''')
    cell("""## 2. 금액을 전달하기 전에 원본에 남은 획과 대조하기

14단계의 K11은 원문이 ‘71,11 원’입니다. 흐려지면서 쉼표가 사라진 두 판독이 일치해도 이를 통과시키면 위험합니다. 숫자를 고치지 않고 검수 대상으로 보낼지 판단하세요.

아래 %%writefile은 유지하세요. 세 함수의 빈칸을 작성합니다. 예를 들어 높이 10인 글자 사이에 아래쪽 4픽셀만 채워진 작은 획이 있으면 1개로 셉니다. 14단계에서 작성한 parse_won은 3번이 자동으로 연결합니다. 색상·축·띄어쓰기를 구분하세요. 정답 키에 따른 분기는 쓰지 마세요.""",True)
    cell('%%writefile review_stage15.py\n'+(ROOT/'templates/amount_review.py').read_text())
    cell("""## 3. 잘못된 전달과 정상 금액의 보류 비용 비교

저장된 1차 OCR(2배 확대), 추가 OCR(원본 크기 선명화)과 실제 회색조 금액 칸을 사용합니다. 이 셀에서 다시 실행하는 부분은 픽셀 분석과 전달 정책입니다. base는 14단계 양수만, ocr은 추가 판독 일치까지, ink는 획 검사까지 적용합니다.

새 합성 개발 원본 12건과 이미 본 14단계 회귀 원본 24건을 각각 기본·흐림 조건으로 비교합니다. 미기입과 0원은 전달 대상에서 제외합니다. 잘못된 금액이 통과했는지, 올바른 양수까지 몇 건 보류했는지 확인하세요. 작은 획은 쉼표가 아닐 수도 있으며 손상된 이미지는 모든 판독이 틀릴 수 있습니다. 개선이 없어도 그대로 남기세요.

**검사 및 비교 완료** 뒤에 나온 amount-review-local-…zip만 보내세요. 수정 시 2번과 3번을 다시 실행하세요.""",True)
    cell('# 3. 검사 및 비교 · 그대로 실행하세요\n'+(ROOT/paths[1]).read_text()+'\n'+
         (ROOT/'tools/check_amount_review.py').read_text()+f'\nrun_review(Path.cwd(),parse_won,{data!r},{hashes!r})')
    nb.validate(n)
    nb.write(n,ROOT/'notebooks/15-amount-review.ipynb')
if __name__=='__main__':
    build()
