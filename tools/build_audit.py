from pathlib import Path
from hashlib import sha256
import nbformat as nb
import base64,zlib
root=Path(__file__).resolve().parents[1]
raw=(root/'records/08/results.json').read_bytes()
payload=base64.b64encode(zlib.compress(raw,9)).decode()
n=nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"},
    "language_info":{"name":"python"},"kaggle":{"accelerator":"none","isInternetEnabled":False}})
def cell(text,md=False):
    f=nb.v4.new_markdown_cell if md else nb.v4.new_code_cell
    obj=f(text.strip())
    obj.id='audit-'+str(len(n.cells)+1)
    n.cells.append(obj)

cell('''# 1. 먼저 실행 · CPU, 인터넷 끔, 추가 파일 없음
from pathlib import Path
import os
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
print("8단계 · 처음 보는 합성 서식에서 쪽 번호가 없으면 어떻게 될까?")
print("거래 12건 × 4조건 · 거래당 12쪽 · 같은 거래의 변형을 따로 세지 않습니다.")
print("저장한 추론 결과를 재채점합니다. 모델과 OCR은 다시 실행하지 않습니다.")
print("작업 위치", Path.cwd())''')
cell('''## 2. 접수 건별로 결과 비교하기

새 양식 두 계열의 기업 12곳을 대상으로 각 거래를 ① 원본(clean) ② 흐림(blur) ③ 번호 없음(absent) ④ 하단 중앙으로 번호 이동(moved)으로 렌더링했습니다. 각 조건의 후보는 132곳입니다. 같은 회사의 네 버전을 독립적인 네 건으로 세지 마세요.

아래 코드 셀의 `%%writefile`을 유지하고 세 함수를 작성하세요.

1. `packet_exact`로 한 묶음의 경계가 전부 맞았는지 확인합니다. 보류가 있으면 전체 일치에서 제외합니다.
2. `paired_change`로 두 쪽 이미지 모델과 OCR 결합 모델의 결과를 같은 접수 ID로 대조합니다.
3. `passes_gate`로 채택 기준을 판정합니다. 13곳을 검토해 모두 맞혔다고 가정한 세 시드 평균을 사용합니다. 동종 경계 누락이 같으면 엄격한 감소 조건은 미충족입니다.

프로젝트의 공개 서비스 성능이나 실제 대출 서류의 처리 정확도로 해석할 수 없습니다.''',True)
cell('%%writefile audit_stage08.py\n'+(root/'templates/audit.py').read_text())
cell('''## 3. 원시 결과 재채점

이 셀은 그대로 실행하세요. 7단계 사용자 코드로 Codex가 별도 실행한 로짓과 정답을 포함합니다. 조건별 판정이 False여도 실패한 실험을 그대로 기록합니다. 정답에 맞춰 임계값이나 규칙을 바꾸지 마세요.

검사 10건과 네 조건의 표를 확인하고 이번 실행의 **audit-local-…zip**을 전달하세요. 편집한 노트북도 비공개로 저장하세요.''',True)
cell('''# 3. 검사와 저장 · 수정 없이 실행하세요.
import os,zlib,base64
from pathlib import Path
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
'''+(root/'tools/check_audit.py').read_text()+f'''
raw=zlib.decompress(base64.b64decode({payload!r}))
run_audit(Path.cwd(),raw,{sha256(raw).hexdigest()!r})
''')
nb.validate(n)
nb.write(n,root/'notebooks'/'08-audit.ipynb')
