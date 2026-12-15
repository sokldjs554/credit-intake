# 2. 아래 세 함수의 raise NotImplementedError를 직접 바꾸세요.
import random
import torch


def choose_number(readings, parse):
    """한 쪽에서 받았다면 OCR 원문 리스트가 ['2/3', ' 2 / 3 ', '']일 수 있습니다.
    각 원문에 7단계 파서인 parse(text)를 호출하세요. 정상 값은 (현재, 전체), 실패는 None입니다.
    유효한 튜플만 set에 모으세요. 서로 다른 유효 값이 정확히 하나이면
    '현재/전체' 형식의 공백 없는 문자열을 반환하고, 없거나 충돌하면 None으로 보류합니다.
    같은 값의 반복 횟수로 다수결하지 마세요. 입력 순서를 바꾸지 마세요.
    """
    valid = set()
    for text in readings:
        value = parse(text)
        if value is not None:
            valid.add(value)
    if len(valid) != 1:
        return None
    current, total = next(iter(valid))
    return f"{current}/{total}"


def drop_inputs(pairs, probability, seed):
    """(왼쪽 원문, 오른쪽 원문) 리스트에서 각 원문을 독립적으로 None으로 바꾼 새 리스트를 만듭니다.
    학습 전용입니다. 한 쌍의 두 쪽에 같은 난수를 쓰지 않습니다.
    probability는 0 이상 1 이하이며 범위를 벗어나거나 NaN이면 ValueError입니다.
    random.Random(seed)를 한 번 생성하세요. 리스트 순서대로 왼쪽, 오른쪽에 대해 각각
    rng.random()을 한 번씩 뽑고 probability보다 작을 때만 None을 넣으세요.
    원래 None도 난수를 소비합니다. 입력과 전역 난수 상태를 바꾸지 마세요.
    """
    if not 0 <= probability <= 1:
        raise ValueError("probability는 0 이상 1 이하의 값이어야 합니다.")
    rng = random.Random(seed)
    result = []
    for left, right in pairs:
        masked_left = None if rng.random() < probability else left
        masked_right = None if rng.random() < probability else right
        result.append((masked_left, masked_right))
    return result


def batch_hints(pairs, feature_fn):
    """7단계의 feature_fn(left_text, right_text)를 각 쌍에 적용합니다.
    각 함수 출력은 [첫 쪽, 연속, 마지막 쪽, 왼쪽 누락, 오른쪽 누락] 리스트입니다.
    입력 순서대로 쌓아 CPU float32 텐서 [N,5]를 반환하세요.
    빈 입력에서도 [0,5]여야 합니다. torch.tensor와 reshape(-1, 5)를 참고하세요.
    """
    features = [feature_fn(left, right) for left, right in pairs]
    return torch.tensor(features, dtype=torch.float32, device="cpu").reshape(-1, 5)
