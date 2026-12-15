# 2. 세 테스트에서 raise NotImplementedError를 assert 문으로 교체하세요.
from tools.registration_examples import run_case


def test_lost_after_commit():
    """저장 직후 응답이 끊겼습니다. 등록 요청 횟수와 DB 행 수를 따로 검사하세요.
    전송은 한 번, 저장도 한 행, 최종 action은 registered입니다.
    trace에서 action을 순서대로 모으면 ['lookup', 'registered']여야 합니다.
    """
    result = run_case('lost')
    raise NotImplementedError


def test_receipt_mismatch():
    """조회한 등록 결과의 버전이 바뀌었습니다. DB에 한 행이 있더라도 성공으로
    기록하면 안 됩니다. action이 needs_reconciliation이며 재전송이 없는지,
    등록 요청은 1회이고 최종 DB는 1행인지 확인하세요.
    """
    result = run_case('mismatch')
    raise NotImplementedError


def test_stale_review():
    """검수 결과와 전송 본문의 버전이 다릅니다. action이 blocked이고
    등록 요청도 DB 행도 0이며 trace가 비어 있는지 확인하세요.
    """
    result = run_case('stale')
    raise NotImplementedError
