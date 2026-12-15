# 셀 2 · 세 곳의 raise NotImplementedError를 직접 바꾸세요.
import math

# 12단계 출력 열과 같은 순서입니다.
TITLES = ("기업여신신청서", "사업자등록증", "재무제표", "납세증명서", "거래내역서")


def normalize_title(text):
    """문자열이면 탭·줄바꿈을 포함한 모든 공백만 제거하세요.
    문자열이 아니면 빈 문자열을 반환하세요. 숫자나 문장부호를 임의로 지우지 마세요.
    힌트 · isinstance, split, join
    """
    return "".join(text.split()) if isinstance(text, str) else ""


def title_vote(readings):
    """2배, 3배 확대 OCR의 원문 두 개를 받아 (종류 번호, 사유)를 반환하세요.
    아래 순서대로 검사하세요. 두 판독은 같은 원본을 사용합니다.
    1. 개수가 2가 아니거나 정리한 글자 중 하나라도 비면 (-1, "missing")
    2. 서로 다르면 (-1, "conflict")
    3. TITLES의 항목과 정확히 일치하지 않으면 (-1, "unsupported")
    4. 일치하면 (0부터 시작하는 열 번호, "matched")
    부분 문자열 일치는 허용하지 않습니다. TITLES.index를 참고하세요.
    """
    if len(readings) != 2:
        return -1, "missing"
    cleaned = [normalize_title(text) for text in readings]
    if not all(cleaned):
        return -1, "missing"
    if cleaned[0] != cleaned[1]:
        return -1, "conflict"
    if cleaned[0] not in TITLES:
        return -1, "unsupported"
    return TITLES.index(cleaned[0]), "matched"


def review(probabilities, readings):
    """12단계 확률 5개와 원문 두 개를 받아 (최종 종류 번호, 사유)를 반환하세요.
    1. 확률 길이가 5가 아니거나, 유한하지 않거나, 0~1 밖이거나, 합과 1의 차이가
       0.00001보다 크면 (-1, "invalid")입니다. math.isfinite를 참고하세요.
    2. title_vote가 보류하면 그 결과를 그대로 반환하세요.
    3. 최대 확률이 동점이면 (-1, "tie")입니다.
    4. 최대 확률의 열과 제목의 열이 다르면 (-1, "disagree")입니다.
    5. 같고 최대 확률이 0.8 이상이면 (열 번호, "confirmed")입니다.
       같지만 0.8 미만이면 (열 번호, "recovered")입니다.
    입력을 수정하지 마세요. 이 규칙은 합성 개발 실험용입니다.
    """
    if (
        len(probabilities) != 5
        or any(not math.isfinite(value) or not 0 <= value <= 1 for value in probabilities)
        or abs(sum(probabilities) - 1.0) > 0.00001
    ):
        return -1, "invalid"
    title, reason = title_vote(readings)
    if title == -1:
        return title, reason
    maximum = max(probabilities)
    if probabilities.count(maximum) != 1:
        return -1, "tie"
    prediction = probabilities.index(maximum)
    if prediction != title:
        return -1, "disagree"
    return prediction, "confirmed" if maximum >= 0.8 else "recovered"
