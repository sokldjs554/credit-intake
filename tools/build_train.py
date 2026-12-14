from pathlib import Path
from hashlib import sha256
import inspect
import nbformat as nb
from tools import checks
from tools.check_dataset import unpack
from tools.recheck_dataset import image_payload

root=Path(__file__).resolve().parents[1]
files=['data/pairs.py','data/sampling.py','data/page_dataset.py','models/boundary.py']
prior={name:(root/name).read_bytes() for name in files}
hashes={k:sha256(v).hexdigest() for k,v in prior.items()}
assert [h[:8] for h in hashes.values()]==['8782b321','89bbfdda','7c4bbb80','ec9b325b']
n=nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"},
    "language_info":{"name":"python"},"kaggle":{"accelerator":"none","isInternetEnabled":True}})


def cell(text,md=False):
    f=nb.v4.new_markdown_cell if md else nb.v4.new_code_cell
    obj=f(text.strip())
    obj.id='training-'+str(len(n.cells)+1)
    n.cells.append(obj)


cell('''# 1. 먼저 실행 · CPU 사용 · Internet ON · 별도 파일 없음
RUN_TRANSFER = True  # 인터넷이 막혀 있을 때 코드 검사만 하려면 False
import os
from pathlib import Path
import torch, torchvision
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
print("5단계 · 문서 경계 모델의 학습과 미세조정")
print("작업 위치",Path.cwd(),"PyTorch",torch.__version__,"torchvision",torchvision.__version__)
print("공식 가중치 약 45 MB 사용" if RUN_TRANSFER else "인터넷 없이 코드 검사만 실행")''')
cell('''## 2. 학습할 부분을 바꾸고 실제로 갱신되는지 확인하기

바로 아래 셀에서 첫 줄 `%%writefile`을 유지하고 **세 함수**를 직접 작성하세요. `loss_fn`에는 4단계의 `boundary_loss`가 전달됩니다. 코드를 독립된 파일로 저장하므로 셀 밖의 변수는 사용하지 마세요.

1. `configure_training`은 분류층만 학습하다가 마지막 블록까지 풀 수 있게 만듭니다. `eval()`은 BatchNorm의 통계를 고정하는 역할을 하고 `requires_grad_`는 가중치의 기울기 계산 여부를 정합니다.
2. `train_epoch`에 들어오기 직전에 모드가 설정됩니다. 함수 안에서 `model.train()`을 다시 호출하면 인코더의 BatchNorm까지 학습 모드로 바뀌니 주의하세요. 각 배치에서 `optimizer.zero_grad()`, 순전파, 손실 계산, `backward()`, `optimizer.step()`을 진행합니다.
3. `evaluate`에서는 평가 모드와 기울기 차단을 함께 사용합니다. 65개를 8개씩 읽으면 마지막 배치는 1개입니다. 이 한 쌍이 여덟 쌍과 같은 비중을 갖지 않도록 샘플 수로 평균을 계산합니다.

[PyTorch 학습 루프](https://pytorch.org/tutorials/beginner/basics/optimization_tutorial.html) · [미세조정](https://pytorch.org/tutorials/beginner/transfer_learning_tutorial.html)''',True)
cell('%%writefile train_stage05.py\n'+(root/'templates/train.py').read_text())
cell('''## 3. 코드 검사와 CPU 학습

아래 셀을 그대로 실행하세요. 먼저 작은 수치 예제로 검사 10건을 수행합니다. 그다음 공식 [ResNet-18 ImageNet 가중치](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html)를 내려받아 해시를 확인하고 4단계 모델의 CNN에 불러옵니다. 외부에 문서를 보내지 않습니다.

가상 서식 32쪽을 두 묶음군으로 나눕니다. 학습 6묶음의 고유 22쌍에서 배치마다 8쌍을 뽑고, 확인용 6묶음의 65쌍은 그대로 둡니다. 양쪽에 같은 양식을 사용하므로 새 양식 일반화나 실제 고객 문서 성능으로 해석하지 마세요.

한 쪽과 두 쪽 모델에 동일한 배치로 각각 분류층 3회, 분류층과 layer4를 함께 3회 갱신합니다. 각 모델에서 변경 목록이 `['head']` 다음 `['head', 'layer4']`인지 확인하세요. BatchNorm 통계가 변하면 실패합니다. 손실이 내려가더라도 경계를 놓치거나 한 문서를 잘못 자른 수가 늘 수 있습니다. 두 모델에서 이 두 오류와 전체가 맞은 묶음 수를 함께 확인하세요.

**제출** · 실행이 끝나면 `train-transfer-…zip`만 전달하세요. 모델 가중치 파일은 제외합니다. 인터넷을 켤 수 없으면 첫 셀의 RUN_TRANSFER를 False로 바꿔 1~3번을 실행하면 `train-checks-…zip`이 생성됩니다. 이 경우 학습 실행은 남습니다. 세션 초기화 전 노트북을 비공개로 저장하세요.''',True)
keys,payload=image_payload()
cell('''# 3. 검사와 학습 · 이 셀은 수정하지 마세요.
import os, lzma, base64
from pathlib import Path
if "RUN_TRANSFER" not in globals():
    raise RuntimeError("편집한 노트북에서 셀 1과 2를 먼저 실행하세요.")
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
'''+'\n'.join(code.decode() for code in prior.values())+'\n'+
'\n'.join(inspect.getsource(f) for f in [checks.digest,checks.example,checks.fixtures,unpack])+
(root/'tools/check_train.py').read_text()+f'''
images = unpack({keys!r}, {payload!r})
run_training(Path.cwd(), RUN_TRANSFER, globals(), images, {hashes!r})
''')
nb.validate(n)
nb.write(n,root/'notebooks'/'05-training.ipynb')
