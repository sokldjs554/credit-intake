"""Make a standalone test-writing notebook with the actual submitted policy."""
from hashlib import sha256
import nbformat as nb
from tools.recheck_registration import ROOT,replay


def inputs():
    files = ['rules/registration.py','tools/check_registration.py','tools/registration_examples.py']
    sources = {file:(ROOT/file).read_text() for file in files}
    hashes = {k:sha256(v.encode()).hexdigest() for k,v in sources.items()}
    assert hashes['rules/registration.py']==replay()['source_sha256']
    return sources,hashes


def build():
    n=nb.v4.new_notebook(metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'language_info':{'name':'python'},'kaggle':{'accelerator':'none','isInternetEnabled':False}})
    def cell(text, md=False):
        c=(nb.v4.new_markdown_cell if md else nb.v4.new_code_cell)(text.strip())
        c.id='policy20-'+str(len(n.cells)+1)
        n.cells.append(c)
    cell('''# 1. 여기서 시작하세요 · CPU / Internet OFF / 별도 파일 없음
import os, importlib.util
from pathlib import Path
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
print("검사 도구", "pytest" if importlib.util.find_spec("pytest") else "Python 직접 실행")
print("DB에는 1행만 남았지만 등록 요청은 두 번 나갔습니다. 어떤 단언이 이 결함을 잡을까요?")''')
    cell('''## 2. 등록 코드가 바뀌어도 지켜야 하는 동작

네가 제출한 19단계 코드를 그대로 사용합니다. 아래 **%%writefile**과 함수 이름, **run_case** 호출은 유지하세요. 세 함수의 **raise NotImplementedError**를 지우고 직접 **assert** 문을 작성하세요.

| 결과 키 | 의미 |
|---|---|
| action | 최종 처리 상태 |
| requests | 등록 요청 횟수. 조회는 제외 |
| writes | SQLite에 최종적으로 남은 행 수 |
| trace | 순서대로 기록한 이벤트 목록. 각 항목의 action은 해당 시점의 다음 동작 |

문자열은 따옴표로 감싸고 같음을 비교할 때는 ==를 사용합니다. trace의 각 항목은 dict입니다. 테스트가 실패한 이유를 바로 볼 수 있게 조건별로 나눠 작성하세요.''',True)
    cell('%%writefile test_policy_stage20.py\n'+(ROOT/'templates/registration_policy_tests.py').read_text())
    cell('''## 3. 원본 통과와 결함 검출 확인

검사 셀은 임시 폴더마다 원본 또는 한 가지 결함을 넣은 복사본을 준비합니다. 원본은 모두 통과해야 하고 복사본은 해당 테스트가 AssertionError로 실패해야 합니다. 응답 유실처럼 여러 검사에 영향을 주는 결함은 두 테스트에서 검출될 수 있습니다. SQLite 모의 전산만 사용합니다. pytest가 없으면 Python으로 세 함수를 실행하고 이 사실을 결과에 남깁니다.

완료 후 마지막에 출력된 **policy-tests-local-…zip**만 보내세요. 수정한 경우 2번과 3번을 다시 실행하세요.''',True)
    sources,hashes=inputs()
    cell('# 3. 그대로 실행하세요\n'+(ROOT/'tools/check_policy_tests.py').read_text()+
         f'\nrun_tests(Path.cwd(), {sources!r}, {hashes!r})')
    nb.validate(n)
    nb.write(n,ROOT/'notebooks/20-policy-tests.ipynb')


if __name__=='__main__':
    build()
