from pathlib import Path
import nbformat as nb
root=Path(__file__).resolve().parents[1]
n=nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","language":"python","display_name":"Python 3"},"language_info":{"name":"python"},"kaggle":{"accelerator":"none","isInternetEnabled":False}})
def cell(text,md=False):
    f=nb.v4.new_markdown_cell if md else nb.v4.new_code_cell
    a=f(text.strip());a.id='packet-step-'+str(len(n.cells)+1);n.cells.append(a)
cell('''# 1. 시작 · 이 코드 셀부터 실행하세요. GPU, 인터넷, 설치, 첨부 데이터가 모두 필요 없습니다.
from pathlib import Path
import os
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
print("1단계 · 한 파일로 들어온 서류를 인접한 페이지 쌍으로 만들기")
print("작업 위치", Path.cwd())
print("직접 작성할 곳은 바로 아래 2번 코드 셀 하나입니다. 작성 전 비공개 사본을 저장하세요.")
print("한 묶음 예시     1  2  3  4  5  6  7  8")
print("원본 문서 ID     A  B  B  B  B  C  C  C")
print("정답 경계        -  1  0  0  0  1  0  0")
print("모두 같은 종류의 편지입니다. 2쪽과 6쪽 앞에서 새 문서가 시작합니다.")''')
cell('''## 2. 직접 작성 · 코드 셀 맨 위의 %%writefile 한 줄은 그대로 두세요
**순서**　셀 1 실행 → 셀 2의 세 함수 작성 후 실행 → 셀 3 실행. 번호는 왼쪽 실행 횟수와 무관합니다. 셀 2를 고칠 때마다 실행해야 파일에 반영됩니다.

한 페이지는 `{"pos": 1, "key": "p7", "doc": "A", "kind": "letter"}` 형태입니다. `pos`는 PDF 전체의 쪽 번호, `key`는 원본 페이지를 가리키는 키입니다. 같은 원문 쪽이 다른 묶음에 다시 나오면 같은 키를 씁니다. doc과 kind는 **정답 생성용**이며 모델에 입력하지 않습니다.

예를 들어 1쪽과 2쪽의 키가 p7, p9이고 서로 다른 편지라면 첫 쌍은 `("p7", "p9", 1, "same_type")`입니다. 쌍마다 네 항목을 담은 튜플을 만든 뒤 리스트에 넣으세요. 2쪽과 3쪽은 같은 편지이므로 세 번째 값은 0입니다.

모델 학습과 PDF 업로드는 이후에 진행합니다. 지금은 메타데이터와 검사 코드만 다룹니다.''',True)
cell('%%writefile pairs_stage01.py\n'+(root/'templates/pairs.py').read_text())
cell('''## 3. 검사 및 제출 파일 생성
수정할 필요 없이 실행하세요. 셀 2의 마지막 실행본을 읽습니다. 결과 맨 아래에서 **검사 13/13 통과**와 **이번 실행에서 나온 파일**을 확인하세요. 예전 ZIP이 남아 있어도 이번 출력 경로를 사용하세요.

**세션이 초기화됐을 때**　작성한 내용이 남은 노트북 사본에서 1~3을 순서대로 다시 실행하세요. 코드가 사라지지 않도록 수정한 노트북도 저장해 두세요.''',True)
cell('# 3. 검사와 저장 · 작성한 2번 셀을 먼저 실행하세요.\n'+(root/'tools/checks.py').read_text()+'\nlocal_result = run_stage(False)')
cell('''## 4. 선택 · DocSplit 공개 목록으로 추가 검증
3번 셀의 검사가 끝나면 제출할 수 있습니다. 추가 검증을 원하면 Kaggle 인터넷을 켜고 아래의 `False`를 `True`로 바꾸세요. 세션이 바뀌었으면 1~3을 다시 실행하세요.

[Amazon DocSplit](https://huggingface.co/datasets/amazon/doc_split) · Islam 외, 2026 · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)의 이용 범위에 맞는 비상업적 연구에서만 사용하세요. 외부 요청은 공개 학습·검증 CSV 4개(약 65MB)의 다운로드뿐입니다. 묶음별 페이지를 이웃 쌍으로 바꿔 통계만 집계합니다. 원본 이름과 경로, 실제 PDF, 최종 평가 목록은 결과 파일에 넣지 않습니다.

학습·검증 원본명 수는 519·191개, 고유 쌍은 33,811·6,637개입니다. 이름이 같지 않아도 내용이 중복될 수 있습니다. 이 검사는 모델 성능을 측정하지 않습니다. 성공하면 **page-pairs-docsplit-…zip 하나만** 전달하세요. 연결이 막히면 3번의 local ZIP으로 진행해도 됩니다.''',True)
cell('''# 4. 선택 사항 · 기본값 그대로면 다운로드하지 않습니다.
USE_DOCSPLIT = False
if USE_DOCSPLIT:
    if "run_stage" not in globals():
        raise RuntimeError("세션이 바뀌었습니다. 셀 1, 2, 3을 다시 실행하세요.")
    public_result = run_stage(True)
else:
    print("외부 자료 사용 안 함 · 셀 3의 이번 실행 결과를 사용하세요.")''')
nb.validate(n)
nb.write(n,root/'notebooks'/'01-page-pairs.ipynb')
