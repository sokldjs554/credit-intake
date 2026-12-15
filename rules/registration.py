# 2. 세 함수의 raise NotImplementedError를 교체하세요.
import re


def can_dispatch(review, case_id, revision):
    """18단계 검수 결과 review가 현재 접수와 일치하고 통과한 경우에만 True입니다.
    현재 case_id는 유효한 문자열, revision은 양의 정수로 주어집니다.
    review는 dict이며 packet_id가 case_id와 같고 revision은 실제 int이고
    현재 버전과 같아야 합니다. state가 'ready'이고 issues가 빈 리스트여야 합니다.
    누락, 다른 자료형, 이전 버전은 False입니다. 입력을 변경하지 마세요.
    힌트 · type(x) is int는 True나 1.0을 거부합니다.
    """
    if not isinstance(review, dict):
        return False
    issues = review.get("issues")
    return (
        review.get("packet_id") == case_id
        and type(review.get("revision")) is int
        and review.get("revision") == revision
        and review.get("state") == "ready"
        and isinstance(issues, list)
        and not issues
    )


def same_receipt(payload, receipt):
    """payload는 전송 직전에 고정한 유효한 dict입니다. receipt가 dict이고
    case_id, revision, payload_sha256이 payload와 모두 같아야 합니다.
    receipt의 revision은 실제 int, 해시는 소문자 16진수 64자리여야 합니다.
    registration_id는 공백뿐인 문자열을 제외한 비어 있지 않은 문자열이어야 합니다.
    모두 맞으면 True, 나머지는 False입니다. 등록 시각은 이번 검사에서 제외합니다.
    힌트 · re.fullmatch(r'[0-9a-f]{64}', text), str.strip()
    """
    if not isinstance(receipt, dict):
        return False
    receipt_revision = receipt.get("revision")
    checksum = receipt.get("payload_sha256")
    registration_id = receipt.get("registration_id")
    return (
        receipt.get("case_id") == payload["case_id"]
        and type(receipt_revision) is int
        and receipt_revision == payload["revision"]
        and isinstance(checksum, str)
        and re.fullmatch(r"[0-9a-f]{64}", checksum) is not None
        and checksum == payload["payload_sha256"]
        and isinstance(registration_id, str)
        and bool(registration_id.strip())
    )


def decide(event, payload, receipt, attempt):
    """반환값은 (다음 동작 문자열, 대기 초 int)입니다. 실제로 기다리거나 요청하지 마세요.
    attempt는 최초 등록 요청을 1로 세는 양의 정수입니다. 조회는 횟수에 포함하지 않습니다.
    - 'created', 'reused', 'found'는 same_receipt가 True일 때만 ('registered', 0)
    - 'timeout', 'unavailable'은 마지막 시도여도 ('lookup', 0)
    - 'not_found'는 조회에서 미등록이 확인된 경우입니다. receipt가 None이고
      attempt가 1, 2, 3이면 각각 ('retry', 1), ('retry', 5), ('retry', 25)입니다.
      4회 이상이며 receipt가 None이면 ('exhausted', 0)입니다.
    - 'rejected'는 유효성 검사 실패(422)입니다. ('rejected', 0)을 반환합니다.
    - 나머지 모든 경우는 ('needs_reconciliation', 0)입니다.
      예 · 영수증 불일치, 충돌, 조회 장애, 미등록 응답에 영수증이 섞인 경우
    """
    if event in ("created", "reused", "found"):
        if same_receipt(payload, receipt):
            return "registered", 0
        return "needs_reconciliation", 0
    if event in ("timeout", "unavailable"):
        return "lookup", 0
    if event == "not_found" and receipt is None:
        if 1 <= attempt <= 3:
            return "retry", (1, 5, 25)[attempt - 1]
        if attempt >= 4:
            return "exhausted", 0
    if event == "rejected":
        return "rejected", 0
    return "needs_reconciliation", 0
