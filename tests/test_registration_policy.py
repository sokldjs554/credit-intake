# 2. 세 테스트에서 raise NotImplementedError를 assert 문으로 교체하세요.
from tools.registration_examples import run_case


def test_lost_after_commit():
    """저장 직후 응답이 끊겼습니다. 등록 요청 횟수와 DB 행 수를 따로 검사하세요.
    전송은 한 번, 저장도 한 행, 최종 action은 registered입니다.
    trace에서 action을 순서대로 모으면 ['lookup', 'registered']여야 합니다.
    """
    result = run_case('lost')
    assert result["requests"] == 1, "등록 요청은 한 번이어야 합니다."
    assert result["writes"] == 1, "최종 DB 기록은 한 행이어야 합니다."
    assert result["action"] == "registered", "등록 완료가 확인되어야 합니다."
    assert [step["action"] for step in result["trace"]] == ["lookup", "registered"], "응답 유실 후 조회를 거쳐 등록을 확인해야 합니다."


def test_receipt_mismatch():
    """조회한 등록 결과의 버전이 바뀌었습니다. DB에 한 행이 있더라도 성공으로
    기록하면 안 됩니다. action이 needs_reconciliation이며 재전송이 없는지,
    등록 요청은 1회이고 최종 DB는 1행인지 확인하세요.
    """
    result = run_case('mismatch')
    assert result["action"] == "needs_reconciliation", "다른 버전의 등록 결과는 수동 대조로 보내야 합니다."
    assert result["requests"] == 1, "영수증 불일치 후 등록 요청을 추가하면 안 됩니다."
    assert result["writes"] == 1, "최종 DB 기록은 한 행이어야 합니다."


def test_stale_review():
    """검수 결과와 전송 본문의 버전이 다릅니다. action이 blocked이고
    등록 요청도 DB 행도 0이며 trace가 비어 있는지 확인하세요.
    """
    result = run_case('stale')
    assert result["action"] == "blocked", "이전 버전의 검수 결과는 전송을 차단해야 합니다."
    assert result["requests"] == 0, "등록 요청이 발생하면 안 됩니다."
    assert result["writes"] == 0, "DB에 등록 기록이 생기면 안 됩니다."
    assert result["trace"] == [], "전송이 차단되면 처리 이벤트가 없어야 합니다."
