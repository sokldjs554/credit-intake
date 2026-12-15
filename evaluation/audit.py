# 2. 아래 세 함수의 raise NotImplementedError를 직접 구현하세요.


def packet_exact(rows):
    """각 묶음에서 모든 경계를 맞혔는지 {묶음 ID: bool}로 반환하세요.
    각 행은 (packet, page, truth, prediction)입니다. truth는 0 또는 1,
    prediction은 0, 1 또는 None입니다. 보류(None)도 완전 일치에서 제외합니다.
    오답 뒤에 정답이 나와도 같은 묶음의 실패를 유지하세요.
    중복된 (packet, page)가 있으면 ValueError입니다. 빈 입력은 {}입니다.
    """
    result = {}
    seen = set()
    for packet, page, truth, prediction in rows:
        key = (packet, page)
        if key in seen:
            raise ValueError("같은 묶음과 쪽이 중복되었습니다.")
        seen.add(key)
        correct = prediction is not None and prediction == truth
        result[packet] = result.get(packet, True) and correct
    return result


def paired_change(base, candidate):
    """두 모델의 packet_exact 결과를 같은 ID끼리 대조합니다.
    키 집합이 다르면 ValueError입니다. 아래 네 키로 묶음 수를 세어 반환하세요.
    gained  : 기준 실패, 후보 성공
    lost    : 기준 성공, 후보 실패
    both    : 둘 다 성공
    neither : 둘 다 실패
    입력 딕셔너리의 순서가 달라도 됩니다. 각 값은 0 이상의 정수입니다.
    """
    if set(base) != set(candidate):
        raise ValueError("비교할 묶음 ID가 일치하지 않습니다.")

    result = {"gained": 0, "lost": 0, "both": 0, "neither": 0}
    for packet, base_ok in base.items():
        candidate_ok = candidate[packet]
        if base_ok and candidate_ok:
            result["both"] += 1
        elif base_ok:
            result["lost"] += 1
        elif candidate_ok:
            result["gained"] += 1
        else:
            result["neither"] += 1
    return result


def passes_gate(base, candidate):
    """한 조건의 모의 검토 후 세 시드 평균 지표 두 개를 받습니다.
    아래 세 조건을 모두 만족할 때만 True를 반환하세요.
    missed_same은 기준보다 작아야 하고, false_splits는 늘면 안 됩니다.
    exact_packets는 기준 이상이어야 합니다. 평균을 반올림하지 마세요.
    나머지 지표는 이 함수의 판정에 관여하지 않습니다.
    """
    return (
        candidate["missed_same"] < base["missed_same"]
        and candidate["false_splits"] <= base["false_splits"]
        and candidate["exact_packets"] >= base["exact_packets"]
    )
