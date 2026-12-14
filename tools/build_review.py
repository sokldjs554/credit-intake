from pathlib import Path
from hashlib import sha256
from io import BytesIO
import base64,json
import nbformat as nb
from tools.check_dataset import unpack
from tools.recheck_dataset import image_payload
from PIL import Image,ImageDraw

root=Path(__file__).resolve().parents[1]
folder=root/'records/05'
submission=(folder/'submission.json').read_bytes()
runs=json.loads(submission)['transfer']['runs']
models={mode:rs[-1] for mode,rs in runs.items()}
rows=json.loads((folder/'parts.json').read_text())
assert [r['logit'] for r in rows]==models['pair']['development_logits']
images=unpack(*image_payload())
example=[r for r in rows if r['packet']=='P02' and r['page'] in [3,4]]
assert [r['target'] for r in example]==[0,1]
preview=Image.new('RGB',(1128,415),'#eef0fc')
d=ImageDraw.Draw(preview)
for n,r in enumerate(example):
    for j,key in enumerate(['left','right']):
        im=images[r[key]].resize((266,372))
        preview.paste(im,(10+568*n+274*j,9))
    d.text((12+568*n,387),f"{n+2} -> {n+3}     logit {r['logit']:+.6f}",fill='#132041',font_size=17)
buf=BytesIO()
preview.save(buf,format='PNG')
asset=base64.b64encode(buf.getvalue()).decode()

n=nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"},
    "language_info":{"name":"python"},"kaggle":{"accelerator":"none","isInternetEnabled":False}})


def cell(text,md=False):
    f=nb.v4.new_markdown_cell if md else nb.v4.new_code_cell
    obj=f(text.strip())
    obj.id='review-'+str(len(n.cells)+1)
    n.cells.append(obj)


cell('''# 1. 여기부터 실행 · CPU, 인터넷 끔, 추가 파일 없음
import os
from pathlib import Path
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
print("6단계 · 5단계에 저장된 예측값을 다시 채점합니다. 새 추론이나 학습은 없습니다.")
print("가상 묶음 6개 / 후보 65곳 / 검토 예산 6곳")
print("P02에서 2→3쪽은 이어지고, 3→4쪽은 새 신청서입니다. 아래 점수 차이를 확인하세요.")
print("작업 위치",Path.cwd())''')
cell('''## 2. 같은 신청서가 이어지는 곳과 다른 기업 신청서가 시작되는 곳

가상 묶음 P02의 2→3쪽은 같은 신청서인데 점수는 **+0.03469**입니다. 3→4쪽은 회사가 바뀌지만 점수는 **+0.03333**으로 더 낮습니다. 둘 다 0 이상이라 모델은 두 곳을 모두 잘랐습니다. 단일 임계값을 높이는 방식으로는 두 곳을 동시에 맞힐 수 없습니다.

아래 코드 셀 첫 줄 `%%writefile`은 유지하고 세 함수만 작성하세요.

1. 시작 쪽을 원래 PDF의 문서 구간으로 바꿉니다. 쪽 번호는 1부터 시작합니다.
2. 모델마다 65곳 중 **최대 10%인 6곳**을 검토 대상으로 고릅니다. 정답·문서 종류·회사명을 보지 않고 로짓이 0에 가까운 순으로 고릅니다.
3. 같은 종류의 서류를 합친 오류, 다른 종류의 서류를 합친 오류, 과분할과 묶음 전체 일치 수를 구합니다.

첫 쪽 자체는 채점하지 않습니다. 가상 자료에는 각 묶음이 두 쪽 이상입니다. 확인용 여섯 묶음에는 반복된 쌍이 있어 독립된 65개 문서를 뜻하지 않습니다.''',True)
cell('%%writefile review_stage06.py\n'+(root/'templates/review.py').read_text())
cell('''## 3. 검사와 결과 저장

아래 셀을 그대로 실행하세요. 5단계에서 직접 제출한 마지막 미세조정 로짓과 가상 서식을 사용합니다. 비교 이미지 왼쪽 두 장은 이어지는 쪽, 오른쪽 두 장은 새 신청서가 시작되는 곳입니다.

`before`는 원래 예측, `review_simulation`은 골라낸 위치를 사람이 전부 맞혔다고 가정한 결과입니다. 실제 사람 검수나 모델 개선 성능에 해당하지 않습니다. 검토가 끝나도 두 쪽 모델의 오분할이 더 많다면 그 수치를 그대로 남기세요.

10개 검사 통과 후 출력에 표시된 **review-local-…zip**만 전달하세요. 함수를 수정하면 2번과 3번을 다시 실행하세요.''',True)
cell('''# 3. 검사와 저장 · 이 셀은 수정하지 마세요.
import base64,os
from pathlib import Path
from IPython.display import display, Image
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
''' + (root/'tools/check_review.py').read_text()+f'''
display(Image(data=base64.b64decode({asset!r}),width=940))
rows = {rows!r}
models = {models!r}
run_review(Path.cwd(),rows,models,{sha256(submission).hexdigest()!r})
''')
nb.validate(n)
nb.write(n,root/'notebooks'/'06-review.ipynb')
