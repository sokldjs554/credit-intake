"""Create the offline stage 18 exercise with the verified stage 17 field results."""
from hashlib import sha256
from pathlib import Path
import json
import nbformat as nb

ROOT = Path(__file__).resolve().parents[1]


def build():
    n = nb.v4.new_notebook(metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'language_info':{'name':'python'},'kaggle':{'accelerator':'none','isInternetEnabled':False}})
    def cell(text, md=False):
        c = (nb.v4.new_markdown_cell if md else nb.v4.new_code_cell)(text.strip())
        c.id = 'packet18-'+str(len(n.cells)+1)
        n.cells.append(c)
    cell('''# 1. 여기서 시작하세요 · CPU / Internet OFF / 추가 파일 없음
import os
from pathlib import Path
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
print("접수 M · 15쪽 · 1차 검수")
print("1~3 신청서 | 4~5 다른 기업 신청서 | 6 등록증 | 7~10 재무제표 | 11 납세증명서 | 12~15 거래내역서")
print("4~5쪽을 격리하면 1차 검사 결과를 계속 사용해도 될까요?")''')
    cell('''## 2. 한 접수에 두 기업의 신청서가 섞였습니다

필드 검사가 모두 정상이어도 같은 서류가 두 부면 멈춰야 합니다. 검수자가 다른 기업의 신청서를 격리하면 원본 페이지는 유지되고 접수 버전이 바뀝니다. 이전 판정은 새 버전에 사용할 수 없습니다.

아래 **%%writefile**을 그대로 두고 세 함수의 **raise NotImplementedError**를 교체하세요. 각 문서는 아래 형태입니다. 첫 쪽과 끝 쪽은 모두 포함합니다.

```python
{"kind": "application", "range": {"first": 4, "last": 5},
 "disposition": "quarantined", "reason": "다른 기업 신청서"}
```

검사 예시는 `{"packet_id": "M", "revision": 1, "issues": []}`입니다. 구간·값·격리 변경 때마다 서버가 버전을 올린다고 가정합니다. 입력은 신뢰된 시뮬레이션에서 공급합니다.''',True)
    cell('%%writefile review_stage18.py\n'+(ROOT/'templates/packet_review.py').read_text())
    cell('''## 3. 검사 후 결과 받기

아래 셀은 본인이 제출한 17단계의 합성 시나리오 11개에서 저장한 필드 판정을 읽습니다. 마지막 세 줄은 중복 신청서, 격리 후 이전 버전, 격리 후 새 버전 순으로 구성한 별도 모의 상태입니다. OCR 재실행, 실제 서버의 버전 관리와 전산 등록은 포함하지 않습니다.

실행이 끝나면 마지막 출력에 표시된 **packet-review-local-…zip**만 내려받아 보내세요. 고쳤을 때는 2번과 3번을 다시 실행하세요.''',True)
    raw = (ROOT/'records/17/submission.json').read_text()
    digest = sha256(raw.encode()).hexdigest()
    assert digest == json.loads((ROOT/'records/17/recheck.json').read_text())['submission_sha256']
    cell('# 3. 그대로 실행하세요\n'+(ROOT/'tools/check_packet_review.py').read_text()+
         f'\nrun_review(Path.cwd(), {raw!r}, {digest!r})')
    nb.validate(n)
    nb.write(n,ROOT/'notebooks/18-packet-review.ipynb')


if __name__ == '__main__':
    build()
