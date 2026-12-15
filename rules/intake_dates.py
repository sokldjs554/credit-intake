# 2. 세 곳의 raise NotImplementedError를 교체하세요.
import re
from datetime import date, datetime, timezone, timedelta


def parse_day(text):
    """앞뒤 공백을 제외한 YYYY-MM-DD 또는 YYYY.MM.DD 문자열을 date로 반환합니다.
    ASCII 숫자만 허용합니다. 섞인 구분자, 없는 날짜, 빈칸, 다른 자료형은 None입니다.
    힌트 · re.fullmatch와 [0-9], date.fromisoformat, ValueError
    """
    if not isinstance(text, str):
        return None
    value = text.strip()
    if re.fullmatch(r"[0-9]{4}([.-])[0-9]{2}\1[0-9]{2}", value) is None:
        return None
    try:
        return date.fromisoformat(value.replace(".", "-"))
    except ValueError:
        return None


def seoul_day(received_at):
    """최초 접수 시각은 datetime 객체입니다. 시간대가 없거나 datetime이 아니면 None입니다.
    서울(고정 UTC+9)으로 변환한 뒤 date를 반환하세요. 현재 시각을 사용하지 마세요.
    힌트 · utcoffset(), astimezone(), timezone(timedelta(hours=9))
    """
    if not isinstance(received_at, datetime) or received_at.utcoffset() is None:
        return None
    return received_at.astimezone(timezone(timedelta(hours=9))).date()


def date_issues(fields, received_at):
    """두 함수를 이용합니다. fields는 날짜 문자열을 담은 dict입니다.
    최초 접수일을 구할 수 없으면 ["received_at"]만 반환합니다.
    나머지는 다음 순서로 위반한 코드만 리스트에 모으세요. 모두 정상이면 []입니다.
    "application" · applied가 접수일 이하여야 합니다.
    "financial"   · closed가 접수일 이하여야 합니다.
    "tax"         · issued <= 접수일 <= expires여야 합니다.
    "account"     · start <= end <= 접수일이어야 합니다.
    키가 없거나 날짜를 읽지 못한 경우에도 해당 코드를 한 번 넣으세요.
    입력은 바꾸지 마세요. 힌트 · fields.get, None 검사 후 비교
    """
    received_day = seoul_day(received_at)
    if received_day is None:
        return ["received_at"]
    applied = parse_day(fields.get("applied"))
    closed = parse_day(fields.get("closed"))
    issued = parse_day(fields.get("issued"))
    expires = parse_day(fields.get("expires"))
    start = parse_day(fields.get("start"))
    end = parse_day(fields.get("end"))
    issues = []
    if applied is None or applied > received_day:
        issues.append("application")
    if closed is None or closed > received_day:
        issues.append("financial")
    if issued is None or expires is None or not issued <= received_day <= expires:
        issues.append("tax")
    if start is None or end is None or not start <= end <= received_day:
        issues.append("account")
    return issues
