# 2. 아래 세 함수의 raise NotImplementedError 부분을 직접 구현하세요.
import math


def split_ranges(n_pages, starts):
    """전체 쪽 수와 새 문서의 시작 쪽 목록을 받아 각 문서의 (첫 쪽, 끝 쪽) 리스트를 반환합니다.
    양쪽 끝을 모두 포함합니다. 첫 쪽은 항상 1이며 starts 안에는 넣지 않습니다.
    예를 들어 8쪽, [6, 2] → [(1, 1), (2, 5), (6, 8)]. 1쪽, [] → [(1, 1)]입니다.
    n_pages는 양의 정수, starts는 2부터 n_pages까지의 서로 다른 정수입니다.
    bool과 실수, 중복이나 범위 오류에는 ValueError를 발생시키세요. 입력은 변경하지 마세요.
    힌트로 정렬한 시작 쪽 앞에 1, 뒤에 n_pages + 1을 넣어 보세요.
    """
    raise NotImplementedError("split_ranges")


def select_review(candidates):
    """후보 (packet, page, logit) 튜플의 리스트에서 검토할 (packet, page) 리스트를 반환합니다.
    전체 후보 수를 10으로 나눈 몫만큼 선택하세요. 65개이면 6개, 9개이면 0개입니다.
    abs(logit)이 작은 순서입니다. 동점은 packet 오름차순, 이후 page 숫자 오름차순입니다.
    같은 (packet, page)가 반복되거나 NaN 또는 무한대가 있으면 ValueError입니다.
    개수가 적어도 먼저 유효성을 검사하세요. 원본 리스트는 변경하지 마세요.
    힌트로 math.isfinite와 sorted의 key 인수를 확인하세요.
    """
    raise NotImplementedError("select_review")


def score(rows):
    """입력 한 행은 (packet, page, relation, prediction) 튜플입니다.
    relation은 정답 유형, prediction은 예측한 경계 0 또는 1입니다.
    아래 네 키를 갖는 정수 딕셔너리를 반환하세요. 빈 입력은 모두 0입니다.
    missed_same  : 같은 종류의 다른 문서(same_type)를 0으로 잘못 합친 횟수
    missed_cross : 다른 종류의 문서(cross_type)를 0으로 잘못 합친 횟수
    false_splits : 한 문서 안(continue)을 1로 잘못 자른 횟수
    exact_packets: 입력에 나온 packet 중 한 번도 틀리지 않은 묶음의 수
    행 순서는 섞일 수 있습니다. 전체 묶음 ID와 오답 묶음 ID의 집합을 활용해 보세요.
    """
    raise NotImplementedError("score")
