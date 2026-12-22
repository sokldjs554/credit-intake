# 32단계 · 아래 A, B, C의 raise NotImplementedError만 직접 교체하세요.
from math import isfinite


def accept(same, score, threshold):
    """A. 검수 후보로 남기면 True, 보류하면 False.

    threshold가 None이면 정책을 적용할 수 없으므로 모두 보류합니다.
    same이 정확히 True이고, 유효한 score가 threshold보다 클 때만 True입니다.
    경계값과 같으면 보류합니다. 아래 valid_score를 양쪽 숫자 검사에 쓰세요.
    실시간 판단에는 정답 정보인 exact를 전달하지 않습니다.
    """
    return (
        same is True
        and valid_score(score)
        and valid_score(threshold)
        and score > threshold
    )


def measure(rows, threshold):
    """B. 보정 자료의 판독 결과를 집계합니다.

    rows는 dict 목록. 각 행의 same은 두 판독기의 일치 여부, score는 신뢰 점수,
    exact는 첫 판독기가 정답을 맞혔는지 나타내는 bool입니다.
    accept가 True인 행만 exact로 정답과 오기입을 구분합니다.
    반환 예시: {"correct": 7, "wrong": 1, "hold": 2, "risk": 0.125}
    risk = 오기입 / (정답 + 오기입). 반올림 금지. 분모가 0이면 None.
    """
    correct = wrong = hold = 0
    for row in rows:
        if not accept(row["same"], row["score"], threshold):
            hold += 1
        elif row["exact"]:
            correct += 1
        else:
            wrong += 1

    passed = correct + wrong
    risk = wrong / passed if passed else None
    return {"correct": correct, "wrong": wrong, "hold": hold, "risk": risk}


def choose(rows, max_bps, capacity):
    """C. 허용 오기입률과 검수 한도를 동시에 만족하는 임계값을 고릅니다.

    먼저 validate_limits를 호출하세요. candidates(rows)가 후보 목록을 제공합니다.
    각 후보를 measure로 집계합니다. 통과한 칸이 하나 이상이어야 합니다.
    hold는 capacity 이하여야 하고, 통과한 칸 중 오기입 비율은 max_bps 이하여야 합니다.
    100 bp = 1%. 반올림 오차를 피하려면 정수끼리 비교하세요.
    조건을 만족하는 후보 중 통과 수가 가장 큰 임계값을 반환합니다.
    동률이면 더 작은 임계값을 택합니다. 가능한 후보가 없으면 None입니다.
    원본을 수정하지 마세요. 반환값은 숫자 하나 또는 None입니다.
    """
    validate_limits(max_bps, capacity)
    best_threshold = None
    best_count = 0
    for threshold in candidates(rows):
        result = measure(rows, threshold)
        passed = result["correct"] + result["wrong"]
        if not passed or result["hold"] > capacity:
            continue
        if result["wrong"] * 10_000 > max_bps * passed:
            continue
        # 후보가 오름차순이므로 동률이면 먼저 선택한 임계값을 유지한다.
        if passed > best_count:
            best_threshold = threshold
            best_count = passed
    return best_threshold


# 아래는 제공 코드입니다.
def valid_score(x):
    return type(x) in (int, float) and 0 <= x <= 1 and isfinite(x)


def validate_limits(max_bps, capacity):
    if type(max_bps) is not int or not 0 <= max_bps <= 10000:
        raise ValueError("max_bps는 0부터 10000까지의 정수입니다.")
    if type(capacity) is not int or capacity < 0:
        raise ValueError("capacity는 0 이상의 정수입니다.")


def candidates(rows):
    return sorted({0.0} | {r["score"] for r in rows
                           if r["same"] is True and valid_score(r["score"])})
