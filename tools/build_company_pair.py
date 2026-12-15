"""Make a standalone CPU notebook with two synthetic source pages for inspection."""
from tools.identity_forms import pair,render,ROOT
import nbformat as nb
from io import BytesIO
from hashlib import sha256
import json,base64
def build():
    n=nb.v4.new_notebook(metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'language_info':{'name':'python'},'kaggle':{'accelerator':'none','isInternetEnabled':False}})
    def cell(s,md=False):
        c=(nb.v4.new_markdown_cell if md else nb.v4.new_code_cell)(s.strip())
        c.id='pair16-'+str(len(n.cells)+1)
        n.cells.append(c)
    pictures=[]
    for pg,fields in enumerate(pair(3),1):
        im,_=render('P04',pg,fields)
        s=BytesIO()
        im.save(s,'PNG')
        pictures.append(base64.b64encode(s.getvalue()).decode())
    cell('''# 1. 여기서 시작하세요 · CPU / Internet OFF / 추가 파일 없음
import os
from pathlib import Path
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
print("1번 완료 · 아래 신청서와 등록증에서 서로 다른 값을 먼저 찾아보세요.")''')
    cell('''## 2. 상호가 같아도 같은 기업일까?

아래는 모의 접수 P04의 두 문서입니다. 기업번호는 연습용 6자리입니다. 상호만 보고 묶으면 다른 기업의 서류가 섞일 수 있습니다.

'''+''.join('<img width="47%" alt="가상 서류" src="data:image/png;base64,'+s+'">' for s in pictures)+'''

아래 셀의 %%writefile을 유지하고 세 함수를 작성하세요. 신청서와 등록증의 기업번호, 상호, 대표자를 각각 추출하고 대조합니다. 같은 접수의 지난 버전 행은 제외하세요. 값이 빠지거나 같은 항목에서 두 값을 읽으면 해당 필드를 보류합니다. 다른 회사의 정보를 자동 수정하지 마세요.''',True)
    cell('%%writefile company_stage16.py\n'+(ROOT/'templates/company_pair.py').read_text())
    cell('''## 3. 바로 아래 셀을 실행하세요

합성 접수 12건에 대해 미리 읽은 OCR 행과 원본 좌표를 제공합니다. 1쪽은 신청서, 2쪽은 등록증입니다. 현재 버전은 2이고 이전 버전의 행은 의도적으로 섞었습니다. 단위 검사에서는 페이지 순서와 버전도 달라집니다. 숫자 앞자리 0은 보존하세요.

실행 범위는 세 필드 추출과 문서 간 검증입니다. 문서 분할과 OCR을 다시 실행하지 않습니다. 전산 등록이나 금액 전달은 일어나지 않습니다. **검사 및 서류 대조 완료**가 나오면 이번 company-local-…zip만 보내세요. 수정 후에는 2번과 3번을 다시 실행하세요.''',True)
    raw=(ROOT/'records/16/pairs.json').read_bytes()
    cell('# 3. 검사 및 근거 저장 · 그대로 실행하세요\n'+(ROOT/'tools/check_company_pair.py').read_text()+f'\nrun_pair(Path.cwd(),{json.loads(raw)!r},{sha256(raw).hexdigest()!r})')
    nb.validate(n)
    nb.write(n,ROOT/'notebooks/16-company.ipynb')
if __name__=='__main__':
    build()
