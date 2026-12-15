# 셀 2 · 세 함수의 raise NotImplementedError를 직접 교체하세요.
import re

UNITS = {"원": 1, "천원": 1000, "백만원": 1000000}


def parse_won(text):
    """명시된 금액을 원 단위 int로 변환하세요. 읽지 못하면 None입니다.
    문자열만 허용합니다. 앞뒤와 금액·단위 사이 공백은 허용하고 숫자 내부 공백은 금지합니다.
    숫자는 ASCII 정수 또는 올바른 세 자리 쉼표 형식만 허용하세요. 0 원은 0입니다.
    단위가 없거나 부호·소수·잘못된 쉼표가 있으면 None입니다. 숫자를 추측하지 마세요.
    힌트 · re.fullmatch, 숫자 부분 [0-9]+ 또는 [0-9]{1,3}(?:,[0-9]{3})+
    단위 부분 (백만원|천원|원). 일치한 뒤에만 쉼표를 제거하세요.
    """
    if not isinstance(text, str):
        return None
    match = re.fullmatch(
        r"\s*([0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)\s*(백만원|천원|원)\s*",
        text,
    )
    if match is None:
        return None
    number, unit = match.groups()
    return int(number.replace(",", "")) * UNITS[unit]


def select_amount(rows, span):
    """span은 첫 쪽과 끝 쪽을 모두 포함합니다. 입력은 바꾸지 마세요.
    각 행은 id, page, label, value, label_box, value_box를 가집니다.
    1. 구간 안에서 label의 공백을 제거했을 때 정확히 '신청금액'인 행만 남기세요.
       label이 문자열이 아니면 제외하세요. 원래 순서대로 모든 후보 id를 모으세요.
    2. (원 단위 값 또는 None, 후보 id 리스트, 사유 문자열) 튜플을 반환하세요.
       후보가 없으면 (None, [], "missing")입니다.
       parse_won 결과가 하나라도 None이면 (None, 후보 id 리스트, "unreadable")입니다.
       서로 다른 금액이 있으면 (None, 후보 id 리스트, "conflict")입니다.
       모두 같은 금액이면 (해당 금액, 후보 id 리스트, "matched")입니다.
    중복 후보를 다수결로 해결하지 마세요. 0과 None을 구분하세요.
    """
    start, end = span
    candidates = [
        row for row in rows
        if start <= row["page"] <= end
        and isinstance(row["label"], str)
        and "".join(row["label"].split()) == "신청금액"
    ]
    ids = [row["id"] for row in candidates]
    if not candidates:
        return None, ids, "missing"
    amounts = [parse_won(row["value"]) for row in candidates]
    if any(amount is None for amount in amounts):
        return None, ids, "unreadable"
    if len(set(amounts)) > 1:
        return None, ids, "conflict"
    return amounts[0], ids, "matched"


def field_status(amount, reason):
    """신청금액 필드만 검사합니다. 다른 문서의 등록·승인과 분리합니다.
    reason이 matched가 아니거나 amount가 None이면 "review"를 반환하세요.
    명시된 값이 0 이하이면 "nonpositive", 양수이면 "ready"를 반환하세요.
    """
    if reason != "matched" or amount is None:
        return "review"
    return "nonpositive" if amount <= 0 else "ready"
