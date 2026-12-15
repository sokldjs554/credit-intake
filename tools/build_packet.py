"""Package the frozen single-encoder export exercise. Test inputs are development pages only."""
from hashlib import sha256
import nbformat as nb
import json,inspect
from tools.recheck_recovery import ROOT, replay
from tools.check_train import load_backbone, WEIGHTS_SHA,WEIGHTS_URL
from tools.check_dataset import unpack
from tools.recheck_dataset import image_payload
from tools.checks import fixtures
from data.page_dataset import page_tensor
from models.footer import parse_footer,footer_features,fuse
from models.recovery import batch_hints

summary,heads=replay()
assert summary['head_sha256']==json.loads((ROOT/'records/09/recheck.json').read_text())['head_sha256']
head=heads[14,False].layer
keys,payload=image_payload()
source=json.loads((ROOT/'records/07/inputs.json').read_text())
order=[p['key'] for p in fixtures()[6]]+[p['key'] for p in fixtures()[0][:7]]
assert len(order)==20
sample=dict(keys=keys,payload=payload,order=order,raw=[source['raw'][k] for k in order],
            weight=head.weight.detach().tolist(),bias=head.bias.detach().tolist())
hashes=dict(head=summary['head_sha256']['14-False'],weights=WEIGHTS_SHA,source=summary['source_sha256'],
            images=sha256(payload.encode()).hexdigest())
n=nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"},
    "language_info":{"name":"python"},"kaggle":{"accelerator":"none","isInternetEnabled":True}})
def cell(text,md=False):
    f=nb.v4.new_markdown_cell if md else nb.v4.new_code_cell
    obj=f(text.strip())
    obj.id='packet-export-'+str(len(n.cells)+1)
    n.cells.append(obj)
cell('''# 1. 이 셀부터 실행하세요 · CPU / Internet ON / 별도 입력 파일 없음
import os,sys,subprocess,importlib.util
from pathlib import Path
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
packages=[spec for name,spec in [('onnx','onnx==1.19.1'),('onnxruntime','onnxruntime==1.23.2')]
          if importlib.util.find_spec(name) is None]
if packages:
    print("부족한 패키지를 설치합니다.",packages,flush=True)
    subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:','--disable-pip-version-check',*packages],check=True)
import torch,torchvision,onnx,onnxruntime
print("PyTorch",torch.__version__,"ONNX",onnx.__version__,"ORT",onnxruntime.__version__)
print("3번에서 공식 ResNet-18 가중치 약 45MB를 받습니다. 작업 위치",Path.cwd())''')
cell('''## 2. 앞뒤 쪽이 겹칠 때 CNN 계산을 줄이기

13쪽의 문서에는 12개 경계가 있습니다. 두 쪽씩 따로 인코딩하면 24장을 처리하게 됩니다. 한 번에 13쪽을 인코딩하고 특징을 한 칸씩 밀어서 짝지어 보세요.

- 바로 아래 첫 줄 `%%writefile`을 유지하고 세 곳을 작성합니다. 모델 입력은 **한 묶음의 정규화된 이미지와 이미 계산된 OCR 단서**입니다. OCR과 후보 탐색은 ONNX에 들어가지 않습니다.
- `pages`의 첫 축은 2~20쪽, `hints`와 `logits`는 그보다 하나 적습니다. 1쪽은 추론할 경계가 없으므로 Python에서 처리합니다. [torch.onnx.export 문서](https://docs.pytorch.org/docs/stable/onnx.html)를 참고하세요.
- 동적 축 예제는 호환성을 위해 `dynamo=False` 경로와 opset 17을 씁니다. 변환 과정에서 구형 내보내기 경고가 나올 수 있습니다.

9단계의 누락 학습을 하지 않은 시드 14 분류층을 사용합니다. 새 양식 평가에서 하단 탐색만 확장했을 때 결과가 좋았던 조건을 변환용으로 골랐습니다. 번호가 없는 문서에서 실패하므로 운영 배포용이 아닙니다.''',True)
cell('%%writefile export_stage10.py\n'+(ROOT/'templates/export_packet.py').read_text())
cell('''## 3. 변환 및 실행 확인

이 셀은 그대로 실행하세요. 3단계 가상 서식에서 조합한 기술 검증용 입력입니다. OCR 원문과 분류층은 저장본이며 PyTorch와 ONNX 추론은 실제로 실행합니다. 2·5·13·20쪽에서 결과를 비교하고 5쪽 입력에서 두 런타임을 각각 준비 3회, 측정 30회 실행합니다. CPU 스레드는 2개로 고정합니다.

모델 시간에는 PDF 읽기, OCR, 이미지 전처리와 세션 생성이 빠져 있습니다. PyTorch와 ONNX 모두 한 번 인코딩하는 구조로 측정합니다. 더 느려도 실측을 그대로 남기세요.

**검사 10/10 통과**를 확인한 뒤 **export-local-…zip**만 전달하세요. 45MB 안팎의 `packet-fp32.onnx`와 가중치는 올릴 필요가 없습니다. 셀을 수정하면 2번과 3번을 다시 실행하고 세션 종료 전 비공개로 저장하세요.''',True)
load_code=inspect.getsource(load_backbone).replace(' 오프라인 검사만 원하면 셀 1에서 False로 바꾸세요.','')
cell('''# 3. 검사 및 변환 · 이 셀은 수정하지 마세요.
import os,urllib.request,lzma,base64,re
from PIL import Image,ImageOps
from pathlib import Path
import torch.nn.functional as F
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
'''+(ROOT/'tools/check_packet.py').read_text()+f'''
WEIGHTS_URL={WEIGHTS_URL!r}
WEIGHTS_SHA={WEIGHTS_SHA!r}
'''+load_code+'\n'+'\n'.join(inspect.getsource(f) for f in [unpack,page_tensor,parse_footer,footer_features,fuse,batch_hints])+f'''
sample={sample!r}
run_packet(Path.cwd(),globals(),sample,{hashes!r})
''')
nb.validate(n)
nb.write(n,ROOT/'notebooks'/'10-onnx.ipynb')
