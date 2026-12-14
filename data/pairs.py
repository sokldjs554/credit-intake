# 2. 직접 작성할 파일 · 아래 세 함수의 raise NotImplementedError 부분을 바꾸세요.
# 표준 라이브러리만 사용합니다. 함수 이름과 인수는 유지하세요.
from collections import Counter


def make_pairs(pages):
    """한 묶음의 페이지를 pos 순서로 정렬해 이웃한 두 쪽을 앞에서부터 반환한다.

    pages는 딕셔너리의 리스트이며 각 원소에는 pos, key, doc, kind가 있다.
    pos는 묶음 안의 쪽 번호(정수), key는 원본 페이지 키, doc은 원본 문서 ID,
    kind는 문서 종류다. 입력을 직접 수정하지 않는다.
    반환은 [(왼쪽 key, 오른쪽 key, 경계 0 또는 1, 유형 조합), ...] 형식이다.
      같은 doc이면 (0, "continue")
      다른 doc이지만 같은 kind이면 (1, "same_type")
      doc과 kind 모두 다르면 (1, "cross_type")
    빈 묶음이나 1쪽짜리는 []를 반환한다. pos가 1부터 빠짐없이 연속하지 않으면
    ValueError를 발생시킨다. 첫 쪽 앞에는 쌍을 만들지 않는다.
    힌트: sorted, enumerate, zip을 활용해 보세요.
    """
    if any(type(page["pos"]) is not int for page in pages):
        raise ValueError("pos는 정수여야 합니다.")
    ordered = sorted(pages, key=lambda page: page["pos"])
    for position, page in enumerate(ordered, start=1):
        if page["pos"] != position:
            raise ValueError("pos는 1부터 빠짐없이 연속해야 합니다.")

    pairs = []
    for left, right in zip(ordered, ordered[1:]):
        if left["doc"] == right["doc"]:
            boundary, pair_type = 0, "continue"
        elif left["kind"] == right["kind"]:
            boundary, pair_type = 1, "same_type"
        else:
            boundary, pair_type = 1, "cross_type"
        pairs.append((left["key"], right["key"], boundary, pair_type))
    return pairs


def count_pairs(pairs):
    """(왼쪽 key, 오른쪽 key)를 키로, 등장 횟수를 값으로 하는 dict 또는 Counter를 반환한다.
    같은 내용이 다시 등장해도 누적한다. 앞뒤가 바뀌면 다른 쌍이다.
    예: [('a','b',0,'continue'), ('a','b',0,'continue')] → {('a','b'): 2}
    """
    return Counter((pair[0], pair[1]) for pair in pairs)


def check_split(train_ids, validation_ids):
    """두 원본 문서 ID 목록이 겹치면 ValueError, 겹치지 않으면 None을 반환한다.
    한쪽 안에서 같은 ID가 반복될 수 있다. 힌트: set의 교집합을 이용해 보세요.
    """
    if set(train_ids) & set(validation_ids):
        raise ValueError("학습과 검증에 같은 원본 문서 ID가 있습니다.")
    return None
