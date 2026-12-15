"""Run only the three student tests against the original and three local mutant copies."""
import ast
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

NAMES = ('test_lost_after_commit','test_receipt_mismatch','test_stale_review')
CHANGES = {
    'retry_without_lookup': (NAMES[0], '''
_original_decide = decide
def decide(event, payload, receipt, attempt):
    if event == 'timeout' and attempt == 1:
        return 'retry', 1
    return _original_decide(event, payload, receipt, attempt)
'''),
    'accept_other_revision': (NAMES[1], '''
_original_same = same_receipt
def same_receipt(payload, receipt):
    if isinstance(receipt, dict):
        receipt = dict(receipt, revision=payload['revision'])
    return _original_same(payload, receipt)
'''),
    'skip_revision_check': (NAMES[2], '''
_original_can = can_dispatch
def can_dispatch(review, case_id, revision):
    if isinstance(review,dict):
        review = dict(review, revision=revision)
    return _original_can(review, case_id, revision)
''')
}
# Pytest's exit code alone does not distinguish a failed assertion from an exception.
PLUGIN = '''
import json
from pathlib import Path
outcomes = {}
def pytest_runtest_makereport(item, call):
    if call.when == 'call':
        outcomes[item.name] = 'ok' if not call.excinfo else call.excinfo.type.__name__
def pytest_sessionfinish(session, exitstatus):
    Path('outcomes.json').write_text(json.dumps(outcomes))
'''
DIRECT = '''
import json, test_policy
from pathlib import Path
outcomes = {}
for name in %r:
    try:
        getattr(test_policy,name)()
        outcomes[name]='ok'
    except AssertionError:
        outcomes[name]='AssertionError'
Path('outcomes.json').write_text(json.dumps(outcomes))
''' % (NAMES,)


def check_suite(code, sources, engine):
    tree = ast.parse(code)
    functions = {t.name:t for t in tree.body if isinstance(t,ast.FunctionDef)}
    assert set(functions)==set(NAMES), '세 테스트 이름을 유지하세요.'
    for name, fn in functions.items():
        assert any(isinstance(x,ast.Assert) for x in ast.walk(fn)), f'{name}에 assert를 작성하세요.'
    checks = {}
    for variant, (failed, suffix) in {'original':(None,''),**CHANGES}.items():
        with tempfile.TemporaryDirectory() as d:
            wd = Path(d)
            for mod, src in sources.items():
                file = wd/mod
                file.parent.mkdir(exist_ok=True)
                (file.parent/'__init__.py').touch()
                file.write_text(src+(suffix if mod=='rules/registration.py' else ''),encoding='utf-8')
            (wd/'test_policy.py').write_bytes(code)
            (wd/'conftest.py').write_text(PLUGIN)
            (wd/'run_direct.py').write_text(DIRECT)
            cmd = ([sys.executable,'-m','pytest','-q','-p','no:cacheprovider','--confcutdir=.', 'test_policy.py']
                   if engine=='pytest' else [sys.executable,'run_direct.py'])
            env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', PYTEST_ADDOPTS='')
            env['PYTHONPATH'] = os.pathsep.join(x for x in sys.path if x and Path(x).is_dir())
            result = subprocess.run(cmd,cwd=d,env=env,text=True,capture_output=True,timeout=60)
            out = wd/'outcomes.json'
            if not out.is_file() or result.returncode not in (0,1):
                raise AssertionError((result.stdout+result.stderr)[-1200:])
            actual = json.loads(out.read_text())
            valid = set(actual)==set(NAMES) and set(actual.values()) <= {'ok','AssertionError'}
            caught = actual.get(failed)=='AssertionError' if failed else set(actual.values())=={'ok'}
            if not valid or not caught or result.returncode!=int(bool(failed) and engine=='pytest'):
                if not failed:
                    print(result.stdout[-1300:])
                    raise AssertionError('원본 코드에서 세 테스트 모두 통과해야 합니다.')
                raise AssertionError(f'{variant} · {failed}에서 assert가 실패해야 합니다. 현재 {actual}')
            print(variant,'·',failed+' 검출 성공' if failed else '원본 3건 통과')
            checks[variant] = actual
    return checks


def run_tests(root, sources, hashes):
    from IPython.display import display,FileLink
    for path,src in sources.items():
        assert sha256(src.encode()).hexdigest()==hashes[path]
    file=root/'test_policy_stage20.py'
    if not file.is_file():
        raise FileNotFoundError('1번과 2번을 먼저 실행하세요.')
    code=file.read_bytes()
    if any(line.strip().startswith(b'raise NotImplementedError') for line in code.splitlines()):
        print('2번의 세 테스트를 작성한 뒤 2번과 3번을 다시 실행하세요. ZIP을 만들지 않았습니다.')
        return
    engine='pytest' if importlib.util.find_spec('pytest') else 'python'
    print('검사 실행 환경',engine)
    groups=check_suite(code,sources,engine)
    h=sha256(code).hexdigest()
    report=dict(stage='registration-tests-v1',synthetic=True,engine=engine,
                source_sha256=h,dependencies=hashes,groups=groups)
    dest=root/f'policy-tests-local-{h[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('tests/test_registration_policy.py',code)
        z.writestr('validation.json',json.dumps(report,ensure_ascii=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('tests/test_registration_policy.py')==code
    tmp.replace(dest)
    print('원본과 결함 복사본 검사 완료',dest)
    display(FileLink(dest.name))
