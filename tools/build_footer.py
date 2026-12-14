import base64,hashlib,inspect,json,zlib
from pathlib import Path
import nbformat as nb
from models.boundary import boundary_loss
from data.sampling import sample_batch
from training.train import train_epoch,evaluate
from evaluation.review import select_review,score

root=Path(__file__).resolve().parents[1]
files=['data/sampling.py','models/boundary.py','training/train.py','evaluation/review.py','records/07/inputs.json','records/07/features.f32','docs/stage07.md']
hashes={k:hashlib.sha256((root/k).read_bytes()).hexdigest() for k in files}
info=json.loads((root/'records/07/inputs.json').read_text())
asset=base64.b64encode(zlib.compress((root/'records/07/features.f32').read_bytes())).decode()
n=nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"},
    "language_info":{"name":"python"},"kaggle":{"accelerator":"none","isInternetEnabled":False}})


def cell(text,md=False):
    f=nb.v4.new_markdown_cell if md else nb.v4.new_code_cell
    obj=f(text.strip())
    obj.id='footer-'+str(len(n.cells)+1)
    n.cells.append(obj)


cell('''# 1. 여기부터 실행 · GPU와 인터넷 끔 · 별도 파일 없음
import os,torch
from pathlib import Path
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
print("7단계 · 인쇄된 쪽 번호가 문서 경계 판단에 도움이 될까?")
print("가상 서식 32쪽의 OCR 원문과 동결된 ResNet-18 특징이 들어 있습니다.")
print("이 노트북은 저장된 입력으로 분류층을 새로 학습합니다. OCR과 CNN은 다시 실행하지 않습니다.")
print("작업 위치",Path.cwd(),"PyTorch",torch.__version__)''')
cell('''## 2. 신청서가 이어지는 곳과 바뀌는 곳 구별하기

6단계의 가상 묶음 P02에서 2→3쪽은 같은 문서인데 잘못 잘랐습니다. 이때 인쇄된 쪽 번호는 `2/3 → 3/3`입니다. 3→4쪽은 다른 기업의 신청서가 시작하므로 `3/3 → 1/2`가 됩니다.

**아래 셀 맨 위의 %%writefile은 유지합니다.** 세 함수에서 raise NotImplementedError를 각각 교체하세요.

1. OCR 원문을 파싱합니다. 판독할 수 없으면 추측하지 않습니다.
2. 인쇄된 쪽 번호에서 연속 여부와 누락 등 다섯 가지 특징을 만듭니다.
3. 이미지 특징을 블록별로 정규화해 결합합니다. [정규화 함수](https://docs.pytorch.org/docs/stable/generated/torch.nn.functional.normalize.html)의 dim 인수를 확인하세요.

이 실험은 같은 양식을 공유하는 개발용입니다. 영수증, 실제 고객 PDF, 처음 보는 양식의 평가 결과로 쓰지 마세요.''',True)
cell('%%writefile footer_stage07.py\n'+(root/'templates/footer.py').read_text())
cell('''## 3. 학습과 비교

이 셀은 수정 없이 실행하세요. 가상 이미지에서 Tesseract로 읽은 우하단 숫자와 ImageNet ResNet-18에서 추출한 512차원 벡터를 사용합니다. 세 시드에 같은 학습 순서로 각각 분류층 세 개를 새로 학습합니다. 5단계와 학습 조건이 달라 이번 표 안에서만 비교하세요.

|표시|입력|
|---|---|
|single|현재 쪽|
|pair|이전 쪽과 현재 쪽|
|hybrid|두 쪽과 OCR 단서|
|masked|학습된 hybrid에서 추론할 때만 양쪽 쪽 번호를 누락 처리|

오른쪽 첫 쪽만으로 자르는 규칙의 결과도 확인하세요. 각 모델이 65곳 중 6곳을 골라 모두 정확히 고쳤다고 가정한 검토 결과와 검토 전을 분리합니다. 개발 기준은 같은 검토량에서 pair 대비 hybrid의 동종 경계 누락 감소, 과분할 비증가, 완전 일치 수 유지 또는 증가입니다. 기준에 못 미쳐도 정상적인 실험 결과입니다.

검사 10건, 시드 14·37·83, 검토 전후 표를 확인하고 **footer-local-…zip**만 전달하세요. 세션 초기화 전에 비공개로 저장하세요.''',True)
cell('''# 3. 검사와 분류층 학습 · 수정 없이 실행하세요.
import os,base64,zlib,random,math
from pathlib import Path
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
'''+'\n'.join(inspect.getsource(f) for f in [sample_batch,boundary_loss,train_epoch,evaluate,select_review,score])+
(root/'tools/check_footer.py').read_text()+f'''
info={info!r}
buf=zlib.decompress(base64.b64decode({asset!r}))
run_footer(Path.cwd(),info,buf,globals(),{hashes!r})
''')
nb.validate(n)
nb.write(n,root/'notebooks'/'07-footer.ipynb')
