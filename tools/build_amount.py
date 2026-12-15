"""Build an offline Kaggle exercise from development-only amounts and OCR."""
import json,nbformat as nb
from hashlib import sha256
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def build():
    raw=(ROOT/'records/14/ocr.json').read_bytes()
    fixture=json.loads(raw)
    n=nb.v4.new_notebook(metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'language_info':{'name':'python'},'kaggle':{'accelerator':'none','isInternetEnabled':False}})
    def cell(text,md=False):
        c=(nb.v4.new_markdown_cell if md else nb.v4.new_code_cell)(text.strip())
        c.id='amount-'+str(len(n.cells)+1)
        n.cells.append(c)
    cell('''# 1. 여기부터 실행하세요 · GPU와 인터넷은 필요 없습니다
import os
from pathlib import Path
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
print("1번 완료 · 2번에서 세 함수를 작성하세요.")
print("예시 · 같은 신청서의 기존 한도 50,000,000 원과 신청 금액 32,000,000 원 중 신청 금액만 선택합니다.")''')
    cell("""## 2. 신청서 본문에서 신청금액과 원문 근거를 연결하기

13단계에서 제목과 이미지 모델이 모두 신청서라고 판단한 거래내역서가 있었습니다. 이번에는 신청서로 전달된 구간에 신청금액 행이 있는지 확인합니다. 구간 밖에 있는 다른 신청서의 금액과 입금·출금은 선택하지 마세요.

아래 첫 줄 %%writefile을 유지하고 세 함수의 빈칸을 작성하세요. 숫자와 단위를 함께 읽고, 해석이 다른 근거가 여러 개면 보류합니다. 명시된 0원은 추출한 뒤 필드 검사에서 막습니다. 반환한 후보 id로 3번 셀이 원문과 좌표를 연결합니다.""",True)
    cell('%%writefile amount_stage14.py\n'+(ROOT/'templates/application_amount.py').read_text())
    cell("""## 3. 검사와 실행

이 셀은 그대로 실행하세요. 새로운 합성 개발 예제 12묶음에 대해 미리 읽은 한국어 OCR과 지정된 문서 구간을 제공합니다. 한 묶음의 2쪽은 다른 신청서입니다. 고정 셀 좌표가 주어지며 제목 분류·문서 분할·OCR은 다시 실행하지 않습니다. 이번 구현 범위는 신청금액 한 필드의 규칙 기반 KIE입니다.

정답 금액이 있는 경우와 보류가 필요한 경우를 따로 채점합니다. 'ready'는 금액 필드에만 적용됩니다. **검사 및 추출 완료**가 나오면 이번 실행의 amount-local-…zip을 보내세요. 수정하면 2번과 3번을 다시 실행하세요.""",True)
    cell('# 3. 검사와 근거 저장\n'+(ROOT/'tools/check_amount.py').read_text()+
         f'\nrun_amount(Path.cwd(),{fixture!r},{sha256(raw).hexdigest()!r})')
    nb.validate(n)
    nb.write(n,ROOT/'notebooks/14-amount.ipynb')

if __name__=='__main__':
    build()
