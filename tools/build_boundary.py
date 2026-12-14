from pathlib import Path
from hashlib import sha256
import inspect
import nbformat as nb
from tools import checks
from tools.check_dataset import unpack
from tools.recheck_dataset import image_payload

root = Path(__file__).resolve().parents[1]
prior = {name:(root/'data'/name).read_bytes() for name in ['pairs.py','sampling.py','page_dataset.py']}
hashes = {name:sha256(code).hexdigest() for name,code in prior.items()}
assert [x[:8] for x in hashes.values()]==['8782b321','89bbfdda','7c4bbb80']
n = nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"},
    "language_info":{"name":"python"}, "kaggle":{"accelerator":"none","isInternetEnabled":False}})


def cell(text,md=False):
    f = nb.v4.new_markdown_cell if md else nb.v4.new_code_cell
    obj = f(text.strip())
    obj.id = 'boundary-'+str(len(n.cells)+1)
    n.cells.append(obj)


cell('''# 1. 여기부터 실행 · CPU, 인터넷 끔, 추가 파일 없음
import os
from pathlib import Path
import torch, torchvision
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
print("4단계 · 현재 쪽만 볼 때와 앞뒤 두 쪽을 함께 볼 때")
print("PyTorch",torch.__version__,"torchvision",torchvision.__version__)
print("다음 코드 셀에서 네 부분을 작성하세요. 1~3단계 코드는 이미 포함되어 있습니다.")''')
cell('''## 2. 같은 종류의 신청서가 이어지면 어디에서 나눌까?

첫 신청서의 마지막 쪽 뒤에 다른 신청서의 첫 쪽이 들어올 수 있습니다. 현재 쪽만 보는 방식과 이전 쪽까지 보는 방식을 같은 코드로 구현합니다. 정답 1은 **오른쪽이 새 문서의 시작**, 0은 문서가 계속된다는 뜻입니다.

|모드|분류층에 입력할 특징|배치 8개일 때|
|---|---|---|
|한 쪽|오른쪽 특징|8 × 512|
|두 쪽|왼쪽, 오른쪽, 절대 차이, 원소별 곱|8 × 2048|

**작성할 곳은 바로 아래 코드 셀 하나입니다.** 첫 줄의 `%%writefile`은 유지하세요. 특징 결합, 모델 초기화, 순전파, 손실 계산 네 곳을 작성합니다. 두 쪽에 같은 CNN을 적용하면 서로 같은 기준으로 특징을 비교할 수 있습니다.

- ResNet-18은 `weights=None`으로 만드세요. 이번에는 구조와 역전파만 확인합니다.
- 출력은 확률로 바꾸기 전의 값인 로짓입니다. `[B,1]`에서 마지막 축만 없애세요. `squeeze()`로 모든 축을 없애면 배치가 한 개일 때 문제가 생깁니다.
- [ResNet-18](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html) · [특징 결합](https://docs.pytorch.org/docs/stable/generated/torch.cat.html) · [이진 분류 손실](https://docs.pytorch.org/docs/stable/generated/torch.nn.BCEWithLogitsLoss.html)''',True)
cell('%%writefile boundary_stage04.py\n'+(root/'templates/boundary.py').read_text())
cell('''## 3. 검사와 저장

아래 긴 셀은 그대로 실행하세요. 3단계의 가상 서식과 Dataset을 사용합니다. 8쌍과 1쌍을 각각 넣어 출력 모양을 확인하고 2쌍으로 역전파를 검사합니다. 가중치를 업데이트하거나 정확도를 측정하지 않습니다.

**검사 10/10 통과**와 이번 실행에서 만들어진 `boundary-local-…zip`을 확인하세요. 수정 후에는 셀 2와 3을 차례로 다시 실행하세요. 세션이 초기화될 때를 대비해 노트북을 비공개로 저장하세요. 결과 ZIP에는 작성한 코드와 검사 기록만 담깁니다.''',True)
keys,payload=image_payload()
cell('''# 3. 전체 검사 · 수정 없이 실행하세요.
import os, lzma, base64
from hashlib import sha256
from pathlib import Path
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
'''+'\n'.join(code.decode() for code in prior.values())+'\n'+
'\n'.join(inspect.getsource(f) for f in [checks.digest,checks.example,checks.fixtures,unpack])+
(root/'tools/check_boundary.py').read_text()+f'''
raw = [r for g in fixtures() for r in make_pairs(g)]
rows = sample_batch(unique_train(raw),8,14)
images = unpack({keys!r}, {payload!r})
batch = next(iter(make_loader(PagePairDataset(rows,images),8)))
run_boundary(Path.cwd()/"boundary_stage04.py",batch,{hashes!r})
''')
nb.validate(n)
nb.write(n,root/'notebooks'/'04-boundary.ipynb')
