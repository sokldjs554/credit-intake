# 셀 2 · 세 함수의 raise NotImplementedError를 교체하세요.
import re

FIELDS = ("기업번호", "상호", "대표자")


def normalize(field, text):
    """지원 필드가 아니거나 text가 문자열이 아니거나 빈 값이면 None입니다.
    상호와 대표자는 공백만 모두 제거하세요. 기호와 법인 표기는 보존합니다.
    기업번호는 모의 번호입니다. 앞뒤 공백을 제거하고 6자리 또는 3자리-3자리 형식만
    허용합니다. 001-234는 '001234'로 반환합니다. ASCII 숫자만 허용하며
    중간 공백, 다른 기호, 잘못된 위치의 하이픈은 거부하세요.
    힌트 · re.fullmatch, [0-9], text.strip(), text.split()
    """
    if field not in FIELDS or not isinstance(text, str):
        return None
    if field == "기업번호":
        value = text.strip()
        if re.fullmatch(r"[0-9]{3}-?[0-9]{3}", value) is None:
            return None
        return value.replace("-", "")
    value = "".join(text.split())
    return value if value else None


def extract_field(rows, span, revision, field):
    """반환 형식은 (정규화한 값 또는 None, 근거 id 리스트, 사유) 튜플입니다.
    1. row['revision']이 revision과 같고 row['page']가 span 양끝 포함 범위인 행에서
       문자열 label의 공백을 제거한 결과가 field와 정확히 같은 행만 고릅니다.
       후보 id는 원래 순서대로 모두 보존하고 입력을 변경하지 마세요.
    2. 후보가 없으면 (None, [], "missing")입니다.
    3. 각 value에 normalize를 적용합니다. 한 값이라도 None이면 (None, ids, "invalid")입니다.
    4. 두 가지 이상 값이 있으면 (None, ids, "conflict")입니다. 다수결은 하지 마세요.
    5. 모두 같은 값이면 (해당 값, ids, "ok")입니다.
    """
    start, end = span
    candidates = [
        row for row in rows
        if row["revision"] == revision
        and start <= row["page"] <= end
        and isinstance(row["label"], str)
        and "".join(row["label"].split()) == field
    ]
    ids = [row["id"] for row in candidates]
    if not candidates:
        return None, ids, "missing"
    values = [normalize(field, row["value"]) for row in candidates]
    if any(value is None for value in values):
        return None, ids, "invalid"
    if len(set(values)) > 1:
        return None, ids, "conflict"
    return values[0], ids, "ok"


def compare(rows, application, registration, revision):
    """application과 registration은 각각 [시작 쪽, 끝 쪽]입니다.
    시작이 1 미만, 끝이 시작보다 작거나 두 구간이 한 쪽이라도 겹치면 ValueError입니다.
    구간 순서는 바뀔 수 있습니다. 각 필드에 대해 extract_field로 양쪽을 읽고
    아래 두 값을 튜플로 반환합니다.
      (세 필드 모두 일치하는지 나타내는 bool, 필드별 상태 dict)
    상태 dict의 키는 FIELDS의 세 문자열입니다. 양쪽 중 하나라도 사유가 ok가 아니면
    "review", 양쪽이 ok이면서 값이 다르면 "mismatch", 같으면 "match"입니다.
    한 필드가 달라도 나머지 필드까지 검사하세요.
    """
    for start, end in (application, registration):
        if start < 1 or end < start:
            raise ValueError("문서 구간의 시작과 끝을 확인하세요.")
    if max(application[0], registration[0]) <= min(application[1], registration[1]):
        raise ValueError("신청서와 사업자등록증의 구간이 겹칩니다.")
    checks = {}
    for field in FIELDS:
        left, _, left_reason = extract_field(rows, application, revision, field)
        right, _, right_reason = extract_field(rows, registration, revision, field)
        if left_reason != "ok" or right_reason != "ok":
            checks[field] = "review"
        elif left != right:
            checks[field] = "mismatch"
        else:
            checks[field] = "match"
    return all(state == "match" for state in checks.values()), checks
