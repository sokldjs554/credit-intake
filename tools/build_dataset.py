from pathlib import Path
from hashlib import sha256
import inspect
import nbformat as nb
from tools import checks
from tools.sample_forms import pack

root = Path(__file__).resolve().parents[1]
prior = {name:(root/'data'/name).read_bytes() for name in ['pairs.py','sampling.py']}
hashes = {name:sha256(code).hexdigest() for name,code in prior.items()}
assert hashes['pairs.py'].startswith('8782b321') and hashes['sampling.py'].startswith('89bbfdda')
n = nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"},
    "language_info":{"name":"python"}, "kaggle":{"accelerator":"none","isInternetEnabled":False}})


def cell(text,md=False):
    f = nb.v4.new_markdown_cell if md else nb.v4.new_code_cell
    obj = f(text.strip())
    obj.id = 'dataset-'+str(len(n.cells)+1)
    n.cells.append(obj)


cell('''# 1. 먼저 실행 · CPU 사용 · 인터넷 및 추가 파일 불필요
import os
from pathlib import Path
import torch
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
print("3단계 · 두 페이지를 함께 읽는 PyTorch Dataset")
print("작업 위치",Path.cwd()," / PyTorch",torch.__version__)
print("2번 코드 셀에서 네 부분을 작성한 뒤 실행하세요. 1·2단계 제출 코드가 포함되어 있습니다.")''')
cell('''## 2. 페이지 이미지 두 장을 한 쌍으로 읽기

앞에서 만든 쌍의 키를 이미지로 바꿉니다. 2단계에서 8쌍의 순서를 이미 정했기 때문에 DataLoader에서 다시 섞지 않습니다. 왼쪽·오른쪽 이미지만 모델에 입력하고 정답은 손실 계산에 따로 사용합니다.

- 셀 맨 위의 `%%writefile` 줄은 유지하세요. 네 곳의 `raise NotImplementedError`를 직접 구현하세요.
- `page_tensor`는 224×224 크기의 정사각형을 만듭니다. 가로세로 비율을 유지하고 상하 또는 좌우에 흰 여백을 채웁니다.
- 두 페이지가 서로 바뀌면 새 문서의 시작을 학습할 수 없으므로 이미지 순서도 검사합니다.
- `batch_size=3`으로 8개를 읽으면 세 묶음의 크기가 3, 3, 2가 되어야 합니다.

필요할 때 [Pillow의 pad](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.pad)와 [PyTorch 공식 예제](https://pytorch.org/tutorials/beginner/basics/data_tutorial.html)를 참고하세요.''',True)
cell('%%writefile page_dataset_stage03.py\n'+(root/'templates/page_dataset.py').read_text())
cell('''## 3. 검사 및 ZIP 저장

아래 긴 코드 셀을 수정 없이 실행하세요. 마지막 부분에는 자체 제작한 한국어 가상 서식 32쪽이 압축되어 있습니다. 이미지 입력 검사에만 사용하며 모델 훈련·평가는 하지 않습니다.

**검사 10/10 통과**를 확인하세요. 같은 종류의 다른 문서 두 쪽을 텐서에서 다시 그려 줍니다. 세션 초기화 전에 노트북을 비공개로 저장하고 출력에 표시된 **dataset-local-…zip** 파일만 전달하세요. 수정했다면 셀 2와 3을 다시 실행하세요.''',True)
keys, payload = pack(checks.fixtures())
cell('''# 3. 검사와 저장 · 이 셀은 수정하지 마세요.
import os
from pathlib import Path
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
'''+'\n'.join(code.decode() for code in prior.values())+'\n'+
'\n'.join(inspect.getsource(f) for f in [checks.digest,checks.example,checks.fixtures])+
(root/'tools/check_dataset.py').read_text()+f'''
raw = [r for g in fixtures() for r in make_pairs(g)]
rows = sample_batch(unique_train(raw),8,14)
images = unpack({keys!r}, {payload!r})
run_dataset(Path.cwd()/"page_dataset_stage03.py", rows, images, {hashes!r})
''')
nb.validate(n)
nb.write(n,root/'notebooks'/'03-page-dataset.ipynb')
