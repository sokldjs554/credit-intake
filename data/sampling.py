# 2. 아래 두 함수의 raise NotImplementedError 줄을 직접 작성한 코드로 교체하세요.
import random


def unique_train(pairs):
    """입력은 1단계에서 만든 (left, right, boundary, relation) 튜플의 리스트입니다.

    (left, right)가 같은 쌍은 처음 등장한 것만 남겨 리스트로 반환하세요.
    순서를 보존하고 입력은 수정하지 않습니다. (a,b)와 (b,a)는 별개입니다.
    같은 키에서 boundary 또는 relation이 서로 다르면 ValueError를 발생시키세요.
    빈 리스트는 []로 반환합니다. 힌트로, dict는 삽입 순서를 보존합니다.
    """
    seen = {}
    for pair in pairs:
        key = (pair[0], pair[1])
        if key in seen:
            if pair[2:] != seen[key][2:]:
                raise ValueError("같은 페이지 쌍의 경계 또는 유형이 서로 다릅니다.")
        else:
            seen[key] = pair
    return list(seen.values())


def sample_batch(unique_pairs, batch_size, seed):
    """고유 학습 쌍에서 한 배치만 뽑아 섞은 뒤, 튜플의 리스트로 반환하세요.

    batch_size는 양의 4의 배수인 정수만 허용합니다. bool과 실수도 거부하세요.
    continue, same_type, cross_type을 2대1대1로 뽑습니다. 8개면 4, 2, 2개입니다.
    한 배치 안에서 중복 추출하지 않습니다. 수량 부족이나 잘못된 크기는 ValueError입니다.
    세 그룹만 포함된 고유 쌍 목록이 주어집니다. 입력 목록은 수정하지 않습니다.
    random.Random(seed) 객체를 하나 만들어 sample과 shuffle에 사용하세요.
    시드가 같으면 순서까지 재현돼야 하며 전역 난수 상태는 바꾸지 마세요.
    """
    if type(batch_size) is not int or batch_size <= 0 or batch_size % 4 != 0:
        raise ValueError("batch_size는 양의 4의 배수인 정수여야 합니다.")

    groups = {"continue": [], "same_type": [], "cross_type": []}
    for pair in unique_pairs:
        groups[pair[3]].append(pair)

    quotas = {
        "continue": batch_size // 2,
        "same_type": batch_size // 4,
        "cross_type": batch_size // 4,
    }
    if any(len(groups[relation]) < count for relation, count in quotas.items()):
        raise ValueError("배치 비율에 맞는 학습 쌍이 부족합니다.")

    rng = random.Random(seed)
    batch = []
    for relation, count in quotas.items():
        batch.extend(rng.sample(groups[relation], count))
    rng.shuffle(batch)
    return batch
