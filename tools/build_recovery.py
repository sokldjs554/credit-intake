from pathlib import Path
from hashlib import sha256
import base64,zlib,json,inspect
import nbformat as nb
from training.train import train_epoch
from data.sampling import sample_batch
from models.boundary import boundary_loss
from models.footer import parse_footer,footer_features,fuse
from evaluation.review import select_review,score
from evaluation.audit import packet_exact,paired_change,passes_gate
from tools.evaluate_holdout import metrics,grade

root=Path(__file__).resolve().parents[1]
def content(name):
    return (root/name).read_bytes()
def encode(data):
    return base64.b64encode(zlib.compress(data,9)).decode()
raw=json.loads(content('records/08/results.json'))
base={k:{s:run['hybrid']['logits'] for s,run in item['runs'].items()} for k,item in raw['conditions'].items()}
files=['records/07/inputs.json','records/07/features.f32','records/09/inputs.json','records/09/features.f32']
hashes={k:sha256(content(k)).hexdigest() for k in files+['records/08/results.json','docs/stage09.md','models/footer.py','evaluation/audit.py','training/train.py','evaluation/review.py','data/sampling.py','models/boundary.py']}
payloads=[encode(content(k)) for k in files]
n=nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"},
    "language_info":{"name":"python"},"kaggle":{"accelerator":"none","isInternetEnabled":False}})
def cell(text,md=False):
    f=nb.v4.new_markdown_cell if md else nb.v4.new_code_cell
    obj=f(text.strip())
    obj.id='recovery-'+str(len(n.cells)+1)
    n.cells.append(obj)

cell('''# 1. 먼저 실행 · CPU 사용 · 인터넷 끔 · 첨부 데이터 필요 없음
import os, torch
from pathlib import Path
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
print("9단계 · 쪽 번호 위치가 바뀌거나 단서가 사라지면 어떻게 될까?")
print("실제 학습은 분류층만 진행합니다. OCR과 CNN은 저장한 결과를 씁니다.")
print("작업 위치",Path.cwd()," · PyTorch",torch.__version__)''')
cell('''## 2. 판독 후보를 검증하고 누락 상황을 학습하기

8단계에서 고정된 오른쪽 아래 영역은 중앙에 인쇄된 번호를 놓쳤습니다. 이번에는 하단 전체에서 글자가 있는 구간을 찾은 다음 원본과 선명도를 조절한 이미지로 OCR을 실행한 기록을 준비했습니다. 추출 후보가 서로 충돌하면 한 쪽을 임의로 고르지 않습니다.

**아래 셀의 첫 줄 %%writefile을 유지하고 세 함수만 작성하세요.** 각 함수는 독립된 파일에 저장됩니다.

- `choose_number`에 전달되는 `parse`는 7단계의 parse_footer입니다. `parse("1 / 3")`은 (1, 3)을 반환합니다.
- `drop_inputs`는 학습할 때만 좌우 원문을 각각 50% 확률로 숨깁니다. 양쪽을 따로 뽑습니다. 번호가 없을 때도 이미지로 판단하도록 학습시키는 실험입니다.
- `batch_hints`의 feature_fn은 7단계의 footer_features입니다. 원문을 숨긴 **다음에** 다섯 단서를 다시 계산합니다.

8단계에 사용한 12건은 이제 개발 자료입니다. 각 조건의 결과를 새 문서 성능으로 기록하지 마세요.''',True)
cell('%%writefile recovery_stage09.py\n'+(root/'templates/recovery.py').read_text())
cell('''## 3. 검사와 분류층 학습

아래 긴 셀은 그대로 실행하세요. 세 시드로 기존 분류층과 누락을 학습한 분류층을 새로 훈련합니다. 첫 번째 조건에서 8단계 로짓과 판정이 재현되는지 검사합니다.

|출력|OCR 범위|학습 중 원문 가림|
|---|---|---|
|fixed|기존 오른쪽 아래|없음|
|search|하단 후보 추가|없음|
|fixed_drop|기존 오른쪽 아래|있음|
|search_drop|하단 후보 추가|있음|

clean은 원본, blur는 흐림, absent는 번호 미인쇄, moved는 하단 중앙 이동입니다. 표의 누락과 과분할은 검토 전 세 시드 평균입니다. 마지막 판정은 13곳에 정답을 넣은 모의 검토 후의 엄격한 기준입니다. False도 유효한 결과입니다. 세션 초기화에 대비해 비공개 노트북을 저장하세요.

검사 10건과 네 조건 출력을 확인하고 **recovery-local-…zip**만 전달하세요. 셀 2를 수정할 때마다 2번과 3번을 순서대로 다시 실행합니다.''',True)
funcs=[sample_batch,train_epoch,boundary_loss,parse_footer,footer_features,fuse,select_review,score,
       packet_exact,paired_change,passes_gate,metrics,grade]
cell('''# 3. 검사와 학습 · 이 셀은 수정하지 마세요.
from pathlib import Path
import os, base64, zlib, math, re
import torch.nn.functional as F
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
'''+'\n'.join(inspect.getsource(f) for f in funcs)+'\n'+(root/'tools/check_recovery.py').read_text()+f'''
payloads={payloads!r}
files={files!r}
hashes={hashes!r}
values=[zlib.decompress(base64.b64decode(p)) for p in payloads]
assert all(hashlib.sha256(x).hexdigest()==hashes[k] for x,k in zip(values,files))
prior={base!r}
run_recovery(Path.cwd(),globals(),json.loads(values[0]),values[1],json.loads(values[2]),values[3],prior,hashes)
''')
nb.validate(n)
nb.write(n,root/'notebooks'/'09-recovery.ipynb')
