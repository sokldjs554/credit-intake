# 셀 2 · 세 곳의 raise NotImplementedError를 바꾸세요.
import numpy as np


def ink_runs(gray):
    """흰 바탕의 회색조 금액 칸 [H,W]입니다. 배열을 바꾸지 마세요.
    밝기 200 미만인 픽셀을 잉크로 봅니다. 세로로 잉크가 하나라도 있는 열은 활성 열입니다.
    연속된 활성 열을 왼쪽부터 (시작 x, 끝 x) 리스트로 묶으세요. 끝 x는 포함하지 않습니다.
    예를 들어 [True, True, False, True]라면 [(0,2),(3,4)]입니다. 전부 흰 칸이면 []입니다.
    힌트 · (gray < 200).any(axis=0), enumerate, 끝까지 활성인 경우를 확인하세요.
    """
    active = (gray < 200).any(axis=0)
    runs = []
    start = None
    for x, present in enumerate(active):
        if present:
            if start is None:
                start = x
        elif start is not None:
            runs.append((start, x))
            start = None
    if start is not None:
        runs.append((start, len(active)))
    return runs


def small_marks(gray):
    """ink_runs로 찾은 각 구간에서 잉크가 있는 행 번호의 최솟값과 최댓값을 구하세요.
    높이 = 최댓값 - 최솟값 + 1입니다. 모든 구간을 통틀어 가장 위의 행을 top,
    가장 아래의 행을 bottom, 전체 높이를 H = bottom - top + 1이라고 할 때,
    높이가 H의 45% 이하이면서 첫 잉크 행이 top + H * 0.5 이상인 구간의 수를 반환하세요.
    잉크가 아예 없을 때는 None을 반환하세요. 힌트 · np.flatnonzero, any(axis=1)
    작은 획을 쉼표 후보로 보는 실험입니다. 이 수로 숫자를 수정하지 않습니다.
    """
    runs = ink_runs(gray)
    if not runs:
        return None
    ink = gray < 200
    bounds = []
    for start, end in runs:
        rows = np.flatnonzero(ink[:, start:end].any(axis=1))
        bounds.append((int(rows[0]), int(rows[-1])))
    top = min(first for first, last in bounds)
    bottom = max(last for first, last in bounds)
    height = bottom - top + 1
    return sum(
        last - first + 1 <= height * 0.45
        and first >= top + height * 0.5
        for first, last in bounds
    )


def review_amount(initial, cells, parse_won, use_ink):
    """initial은 14단계의 원 단위 정수 또는 None입니다. parse_won은 네가 작성한 함수입니다.
    cells에는 선택된 근거 행마다 value(1차 OCR), second(재판독), gray(금액 칸)가 있습니다.
    아래 순서대로 (다음 단계에 전달할 금액 또는 None, 사유) 튜플을 반환하세요.
    1. initial이 None 또는 0 이하이거나 cells가 비었으면 (None, "blocked")
    2. 한 행이라도 value 또는 second의 parse_won 결과가 initial과 다르면 (None, "ocr")
    3. use_ink가 True일 때 각 행에서 small_marks(gray)가 value의 쉼표 개수와
       다르거나 None이면 (None, "ink")입니다. 모든 행의 2번 검사를 먼저 마치세요.
    4. 통과하면 (initial, "ready")입니다. 입력과 원문을 수정하지 마세요.
    """
    if initial is None or initial <= 0 or not cells:
        return None, "blocked"
    for cell in cells:
        if parse_won(cell["value"]) != initial or parse_won(cell["second"]) != initial:
            return None, "ocr"
    if use_ink:
        for cell in cells:
            marks = small_marks(cell["gray"])
            if marks is None or marks != cell["value"].count(","):
                return None, "ink"
    return initial, "ready"
