from pathlib import Path
from hashlib import sha256
import inspect
import nbformat as nb
from tools import checks

root = Path(__file__).resolve().parents[1]
pairs = (root/'data/pairs.py').read_bytes()
token = sha256(pairs).hexdigest()
assert token.startswith("8782b321")
n = nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"},
    "language_info":{"name":"python"}, "kaggle":{"accelerator":"none","isInternetEnabled":False}})


def cell(text,md=False):
    f = nb.v4.new_markdown_cell if md else nb.v4.new_code_cell
    obj = f(text.strip())
    obj.id = 'sampling-'+str(len(n.cells)+1)
    n.cells.append(obj)


cell('''# 1. 여기부터 실행 · CPU, 인터넷 끔, 별도 파일 없음
from pathlib import Path
import os
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
print("2단계 · 같은 두 쪽이 961번 나오면 어떻게 학습시킬까?")
print("1단계 코드 8782b321 포함 · 저장 위치",Path.cwd())
print("아래 2번 코드 셀의 함수 두 개를 작성하고 2번과 3번을 순서대로 실행하세요.")''')
cell('''## 2. 직접 작성할 두 함수

[DocSplit](https://huggingface.co/datasets/amazon/doc_split) 학습 목록을 1단계 코드로 집계한 결과입니다. 숫자는 두 목록을 합친 통계이며 현재 셀은 인터넷에 접속하지 않습니다.

|쌍의 관계|전체|중복 제거 후|
|---|---:|---:|
|같은 문서에서 이어짐|132,745|1,092|
|같은 종류의 다른 문서|16,038|10,137|
|다른 종류로 바뀜|25,933|22,582|

중복을 없애면 오히려 이어지는 쪽의 비중이 작아집니다. **중복 제거와 학습 비율 조절을 분리**해 이후 전체 고유 쌍 학습과 비교합니다. 검증과 최종 평가에는 이 두 함수를 적용하지 않습니다.

첫 줄 `%%writefile`을 유지하세요. 두 함수의 설명을 읽고 `raise NotImplementedError` 두 줄을 각각 구현으로 바꾸세요. 예를 들어 입력 한 행은 `("p7", "p9", 1, "same_type")`입니다. 함수 본문은 다른 셀의 변수에 의존하지 않도록 작성하세요.''',True)
cell('%%writefile sampling_stage02.py\n'+(root/'templates/sampling.py').read_text())
cell('''## 3. 검사와 저장
아래 코드는 수정 없이 실행하세요. 1단계에 제출한 세 함수와 가상 묶음 12개를 사용합니다. **검사 11/11 통과** 후 130쌍 → 고유 44쌍 → 8쌍 한 배치(4·2·2)를 확인하고 출력에 표시된 ZIP만 전달하세요. 실제 이미지나 모델은 실행하지 않습니다.

세션 초기화에 대비해 수정한 노트북을 비공개로 저장하세요. 초기화되면 저장한 사본에서 1~3번을 다시 실행하세요.''',True)
cell('''# 3. 검사 · 셀 2를 작성하고 실행한 다음 실행하세요.
from pathlib import Path
import os
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
src = Path.cwd() / "sampling_stage02.py"
if not src.is_file():
    raise FileNotFoundError("작성한 노트북 사본에서 1번과 2번을 실행한 뒤 다시 실행하세요.")

# 제출한 1단계 코드
''' + pairs.decode() + '\n' + (root/'tools/check_sampling.py').read_text() + '\n' +
'\n'.join(inspect.getsource(f) for f in [checks.digest,checks.example,checks.fixtures]) +
f'''
prior = dict(make_pairs=make_pairs, count_pairs=count_pairs, check_split=check_split)
save_sampling(src, prior, "{token}", fixtures())
''')
nb.validate(n)
nb.write(n,root/'notebooks'/'02-sampling.ipynb')
