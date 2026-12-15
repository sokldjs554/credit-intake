"""Build the self-contained stage 17 notebook using previously submitted sources."""
import json
from hashlib import sha256
from pathlib import Path
import nbformat as nb

ROOT = Path(__file__).resolve().parents[1]


def inputs():
    sources, hashes = {}, {}
    for key, stage, file in [('company',16,'company_pair'),('amount',14,'application_amount')]:
        sources[key] = (ROOT/f'extract/{file}.py').read_text()
        hashes[key] = json.loads((ROOT/f'records/{stage}/submission.json').read_text())['source_sha256']
        assert sha256(sources[key].encode()).hexdigest()==hashes[key]
    raw = (ROOT/'records/16/pairs.json').read_bytes()
    assert sha256(raw).hexdigest() == json.loads((ROOT/'records/16/submission.json').read_text())['inputs_sha256']
    pairs = {p['key']: {k:v for k,v in p.items() if k!='expected_match'}
             for p in json.loads(raw)['cases'] if p['key'] in ['P01','P04']}
    return sources, hashes, pairs


def build():
    n = nb.v4.new_notebook(metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'language_info':{'name':'python'},'kaggle':{'accelerator':'none','isInternetEnabled':False}})
    def cell(text, md=False):
        c = (nb.v4.new_markdown_cell if md else nb.v4.new_code_cell)(text.strip())
        c.id = 'dates17-'+str(len(n.cells)+1)
        n.cells.append(c)
    cell('''# 1. 여기서 시작하세요 · CPU / Internet OFF / 추가 파일 없음
import os
from pathlib import Path
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
print("최초 접수 2026-12-14 15시 00분 UTC · 증명서 만료일 2026-12-14")
print("한국에서 유효한 증명서인지 먼저 판단해 보세요.")''')
    cell('''## 2. 접수한 순간이 서울에서는 며칠일까요?

심사자가 다음 날 문서를 다시 열더라도 최초 접수일은 그대로입니다. 신청서 작성일과 재무제표 결산일, 납세증명서 유효기간, 거래내역서의 조회 기간을 같은 날을 기준으로 검사합니다. 등록증은 16단계 기업 정보 대조에 사용합니다.

아래 셀의 **%%writefile**을 그대로 두고 세 함수의 **raise NotImplementedError**를 작성한 코드로 바꾸세요. 발급일과 만료일 당일도 유효합니다. 날짜가 두 곳에서 틀리면 두 사유를 모두 남기세요.''',True)
    cell('%%writefile dates_stage17.py\n'+(ROOT/'templates/intake_dates.py').read_text())
    cell('''## 3. 검사하고 결과를 받으세요

바로 아래 셀을 실행하세요. 날짜 규칙과 다섯 종류의 서류를 묶은 모의 접수 11개를 검사합니다. 14단계 금액 코드와 16단계 기업 대조 코드를 포함했습니다. P01과 P04의 기업 정보에는 저장한 합성 OCR 행을 사용합니다. 날짜·금액·다른 서류의 필드는 직접 구성한 가상 입력입니다. 새 OCR 추론, 금융 심사, 실제 전송은 실행하지 않습니다.

완료되면 출력된 **dates-local-…zip**을 내려받으세요. 수정한 경우 2번과 3번을 차례로 다시 실행하고 마지막 출력의 파일명과 일치하는 ZIP만 보내세요.''',True)
    sources, hashes, pairs = inputs()
    cell('# 3. 그대로 실행하세요\n'+(ROOT/'tools/check_intake_dates.py').read_text()+
         f'\nrun_dates(Path.cwd(), {sources!r}, {hashes!r}, {pairs!r})')
    nb.validate(n)
    nb.write(n,ROOT/'notebooks/17-dates.ipynb')


if __name__=='__main__':
    build()
