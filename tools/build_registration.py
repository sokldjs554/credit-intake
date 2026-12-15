"""Prepare stage 19 with minimal verified inputs, no outside services."""
from hashlib import sha256
import nbformat as nb
from rules.intake_dates import parse_day
from tools.recheck_packet_review import replay, replay_dates, ROOT
from tools.check_registration import wire


def inputs():
    reviews = replay()['rows']
    r = replay_dates()['rows'][0]
    assert reviews[0]['packet_id']=='F01' and reviews[0]['state']=='ready' and not r['issues']
    fields = {k:parse_day(r['inputs'][k]).isoformat() for k in ('applied','closed','expires','end')}
    fields.update(requested_krw=str(r['request']),holder=r['inputs']['holder'])
    return dict(fields=fields, reviews=[{k:s[k] for k in ('packet_id','revision','state','issues')}
                                         for s in reviews])


def build():
    n = nb.v4.new_notebook(metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'language_info':{'name':'python'},'kaggle':{'accelerator':'none','isInternetEnabled':False}})
    def cell(text, md=False):
        c = (nb.v4.new_markdown_cell if md else nb.v4.new_code_cell)(text.strip())
        c.id = 'dispatch19-'+str(len(n.cells)+1)
        n.cells.append(c)
    cell('''# 1. 여기서 시작하세요 · CPU / Internet OFF / 추가 파일 없음
import os, sqlite3
from pathlib import Path
if Path("/kaggle/working").is_dir():
    os.chdir("/kaggle/working")
print("모의 전산 준비 완료 · SQLite",sqlite3.sqlite_version)
print("접수 F01 · 등록 요청 후 응답이 오지 않습니다. 이미 저장됐는지 어떻게 확인할까요?")''')
    cell('''## 2. 전송한 건이 실제로 저장됐을까?

검수한 접수 ID와 버전을 확인하고, 응답을 잃으면 먼저 등록 기록을 조회합니다. 다른 버전이나 금액이 담긴 등록 기록은 사람이 대조해야 합니다. 등록 상태를 확정할 수 있을 때만 성공으로 표시합니다.

**%%writefile**은 유지하고 아래 세 함수의 **raise NotImplementedError**를 교체하세요.

| 받은 이벤트 | 의미 |
|---|---|
| created / reused / found | 새로 저장됨 / 이미 등록된 결과 반환 / 조회 성공 |
| timeout / unavailable | 응답 유실 / 일시 장애 |
| not_found | 해당 접수 참조로 조회한 결과 미등록 |
| rejected / conflict / lookup_error | 입력 검증 실패 / 기존 등록과 충돌 / 조회 자체가 실패 |

등록 요청 횟수는 조회 횟수와 구분합니다. 같은 건을 다시 보낼 때 저장소 코드가 같은 전송 키와 본문을 유지합니다.''',True)
    cell('%%writefile dispatch_stage19.py\n'+(ROOT/'templates/registration.py').read_text())
    cell('''## 3. 모의 등록과 장애 복구 검사

아래 셀을 실행하세요. 18단계에 저장된 검수 판정과 17단계 F01의 합성 값을 사용합니다. SQLite를 메모리에 열어 시나리오마다 독립적으로 저장합니다. 실제 네트워크 호출과 대기 시간은 없습니다. **lost**에서 응답이 사라진 뒤 등록 요청 1회, DB 1행으로 끝나는지 확인하세요. **outage**에서는 등록 요청 4회가 최대입니다.

마지막에 생성된 **registration-local-…zip**을 내려받아 보내세요. 수정했다면 2번과 3번을 다시 실행하고 마지막 출력의 파일명을 확인하세요.''',True)
    data=inputs()
    digest=sha256(wire(data)).hexdigest()
    cell('# 3. 그대로 실행하세요\n'+(ROOT/'tools/check_registration.py').read_text()+
         f'\nrun_registration(Path.cwd(), {data!r}, {digest!r})')
    nb.validate(n)
    nb.write(n,ROOT/'notebooks/19-registration.ipynb')


if __name__=='__main__':
    build()
