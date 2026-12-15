# 2. 세 함수의 raise NotImplementedError를 교체하세요.
from collections import Counter

KINDS = ("application", "business_registration", "financial_statement",
         "tax_certificate", "account_statement")


def covers_pages(documents, pages):
    """모든 구간이 원본 1~pages쪽을 순서대로 정확히 한 번 덮으면 True입니다.
    pages는 1~20의 정수여야 합니다. 정수 검사 시 bool은 거부합니다.
    documents는 문서 dict 리스트입니다. d["range"]의 first, last는 양끝 포함입니다.
    구간도 정수이고 first <= last여야 합니다. 잘못된 값이나 누락된 경계는 False입니다.
    격리 구간도 포함합니다. 정렬하거나 입력을 수정하지 마세요.
    힌트 · 기대하는 첫 쪽을 1로 두고 매번 last + 1로 옮기세요. type(x) is int
    """
    if type(pages) is not int or not 1 <= pages <= 20:
        return False
    expected = 1
    for document in documents:
        span = document.get("range")
        if not isinstance(span, dict):
            return False
        first, last = span.get("first"), span.get("last")
        if type(first) is not int or type(last) is not int:
            return False
        if first != expected or first > last:
            return False
        expected = last + 1
    return expected == pages + 1


def document_issues(documents):
    """문서 dict의 disposition이 included인 항목만 kind별로 세세요.
    quarantined는 reason이 공백이 아닌 문자열일 때만 사유가 유효합니다.
    아래 순서대로 해당하는 코드만 리스트에 넣으세요. 같은 코드는 한 번만 넣습니다.
    1. 'disposition' · included와 quarantined 이외의 상태가 있음
    2. 'reason' · 격리 사유가 누락되거나 잘못됨
    3. 'unknown' · 포함된 문서 중 KINDS 밖의 유형이 있음
    4. KINDS를 순회하며 0부면 'missing:유형', 2부 이상이면 'duplicate:유형'
    예 · 신청서 중복과 납세증명서 누락이면
    ['duplicate:application', 'missing:tax_certificate']입니다.
    힌트 · d.get, Counter, str.strip. kind와 disposition은 문자열 또는 None입니다.
    """
    counts = Counter()
    bad_disposition = False
    bad_reason = False
    unknown = False
    for document in documents:
        disposition = document.get("disposition")
        if disposition == "included":
            kind = document.get("kind")
            counts[kind] += 1
            if kind not in KINDS:
                unknown = True
        elif disposition == "quarantined":
            reason = document.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                bad_reason = True
        else:
            bad_disposition = True
    issues = []
    if bad_disposition:
        issues.append("disposition")
    if bad_reason:
        issues.append("reason")
    if unknown:
        issues.append("unknown")
    for kind in KINDS:
        if counts[kind] == 0:
            issues.append("missing:" + kind)
        elif counts[kind] >= 2:
            issues.append("duplicate:" + kind)
    return issues


def review(documents, pages, packet_id, revision, checked):
    """(상태 문자열, 사유 리스트) 튜플을 반환합니다. 확인할 문제가 없으면
    ('ready', [])이고, 하나라도 있으면 ('needs_review', 사유 리스트)입니다.
    1. covers_pages가 False이면 'coverage'를 추가합니다.
    2. document_issues의 모든 사유를 이어 붙입니다.
    3. checked는 서버에서 받은 필드 검사 결과입니다. dict가 아니거나
       packet_id 또는 revision이 다르면 'stale'만 이어 붙입니다.
       현재 packet_id는 비어 있지 않은 문자열이고 revision은 양의 정수입니다.
       검사 결과의 revision도 실제 int여야 합니다. bool과 float는 거부합니다.
    4. 같은 접수와 버전일 때만 checked['issues']를 확인합니다.
       리스트가 아니거나 공백 아닌 문자열 이외의 원소가 있으면 'invalid_checks'만
       이어 붙입니다. 빈 리스트는 검사 통과입니다. 그 밖에는 중복을 제거하고
       원래 순서대로 각 코드 앞에 'field:'를 붙여 이어 붙입니다.
    입력은 변경하지 마세요. ready는 모의 검수 상태이며 전송을 실행하지 않습니다.
    """
    issues = []
    if not covers_pages(documents, pages):
        issues.append("coverage")
    issues.extend(document_issues(documents))
    if (
        not isinstance(checked, dict)
        or checked.get("packet_id") != packet_id
        or type(checked.get("revision")) is not int
        or checked.get("revision") != revision
    ):
        issues.append("stale")
    else:
        field_issues = checked.get("issues")
        if not isinstance(field_issues, list) or any(
            not isinstance(issue, str) or not issue.strip()
            for issue in field_issues
        ):
            issues.append("invalid_checks")
        else:
            seen = set()
            for issue in field_issues:
                if issue not in seen:
                    seen.add(issue)
                    issues.append("field:" + issue)
    return ("needs_review" if issues else "ready"), issues
