"""Build the standalone CPU notebook without bundling model files."""
from hashlib import sha256
import nbformat as nb
import inspect,json
from tools.recheck_packet import ROOT, frozen, network, normalized
from tools.check_train import load_backbone, WEIGHTS_SHA, WEIGHTS_URL
from tools.check_dataset import unpack
from tools.checks import fixtures
from data.page_dataset import page_tensor
from data.pairs import make_pairs
from models.footer import parse_footer, footer_features, fuse
from models.recovery import batch_hints

sample,sub,raw=frozen()
del sample['order'],sample['raw']
hashes=dict(sub['inputs'],export=sub['source_sha256'],
            ocr=sha256((ROOT/'records/07/inputs.json').read_bytes()).hexdigest())
prev=nb.read(ROOT/'notebooks/10-onnx.ipynb',4)
n=nb.v4.new_notebook(metadata=prev.metadata)
def cell(text,md=False):
    c=(nb.v4.new_markdown_cell if md else nb.v4.new_code_cell)(text.strip())
    c.id='packet-int8-'+str(len(n.cells)+1)
    n.cells.append(c)

cell(prev.cells[0].source+'\nfrom onnxruntime.quantization import quantize_static\nprint("1번 완료 · 아래 2번 셀 네 곳을 작성하세요.")')
cell("""## 2. 파일을 줄이면 경계 판정도 바뀔까?

한 묶음에서 새 서류가 시작되는 쪽을 찾는 모델입니다. 10단계에서 만든 ONNX를 다시 생성한 뒤 **CNN의 Conv 20개만** 정적 양자화합니다. 다섯 개의 쪽 번호 단서와 분류층은 FP32로 둡니다.

1. 아래 첫 줄의 %%writefile을 유지하세요. 네 곳의 raise NotImplementedError를 교체합니다.
2. rewind와 get_next로 보정 묶음을 하나씩 공급합니다. 입력 dict의 두 키는 pages와 hints입니다. 각 묶음의 길이가 다르므로 서로 이어 붙이지 마세요.
3. quantize_cnn에서 [ONNX Runtime 정적 양자화](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html)를 적용하세요. MinMax는 보정 입력에서 활성값의 범위를 추정합니다. QDQ는 양자화와 역양자화 연산을 그래프에 삽입합니다.
4. elapsed_summary에서 실측의 중앙값과 p95를 계산합니다. 30개 중 p95는 오름차순 29번째입니다.

2번을 실행하면 작성한 코드가 저장됩니다. 수정하면 2번부터 다시 실행하세요.""",True)
cell('%%writefile quant_stage11.py\n'+(ROOT/'templates/quantize_packet.py').read_text())
cell("""## 3. 실제 변환과 CPU 추론

아래 셀은 그대로 실행하세요. 10단계 제출 코드와 시드 14 분류층이 포함돼 있습니다. 가상 서류 r1의 6묶음으로 보정하고 r2의 6묶음으로 비교합니다. 두 집합은 문서와 이미지가 분리돼 있고 양식은 공유합니다. 각 집합에서 16쪽을 재조합했습니다. 개발용 경계 65곳 중 고유 쌍은 22개입니다.

- recorded는 저장된 OCR에서 계산한 단서를 씁니다. missing은 쪽 번호를 모두 놓쳤다고 가정합니다. 두 조건 모두 같은 이미지로 실제 추론합니다. 로짓이 0 이상이면 새 문서입니다.
- 판정 변화와 정답 대비 경계 누락·과분할을 구분하세요. 경계 하나라도 틀리면 그 묶음은 전체 일치에서 제외합니다.
- CPU 2스레드, 첫 개발 묶음 앞 5쪽으로 준비 3회 후 실행 순서를 바꿔 가며 각각 30회 측정합니다. PDF 렌더링, OCR, 전처리, 모델 로딩과 양자화 시간은 빠집니다. 더 느리거나 오답이 늘어도 결과를 그대로 남기세요.

구형 ONNX 내보내기와 전처리 권고 경고가 표시될 수 있습니다. **검사 및 실측 완료**가 뜨면 마지막에 나온 quant-local-…zip만 보내세요. 세션이 끝나기 전에 작성한 노트북도 비공개로 저장하세요.""",True)
functions=[load_backbone,unpack,page_tensor,make_pairs,parse_footer,footer_features,fuse,batch_hints,network,normalized]
src='\n'.join(inspect.getsource(f) for f in functions).replace(' 오프라인 검사만 원하면 셀 1에서 False로 바꾸세요.','')
cell('''# 3. 변환 및 검사 · 그대로 실행하세요
import os,urllib.request,lzma,base64,re
from PIL import Image,ImageOps
from pathlib import Path
import torch.nn.functional as F
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
'''+(ROOT/'tools/check_quant.py').read_text()+'\n'+(ROOT/'serving/export_packet.py').read_text()+f'''
WEIGHTS_URL={WEIGHTS_URL!r}
WEIGHTS_SHA={WEIGHTS_SHA!r}
{src}
sample={sample!r}
run_quant(Path.cwd(),globals(),sample,{raw!r},{fixtures()!r},{hashes!r})
''')
nb.validate(n)
nb.write(n,ROOT/'notebooks/11-int8.ipynb')
