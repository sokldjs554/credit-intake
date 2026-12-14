# 2. 세 함수의 raise NotImplementedError를 교체하세요. 첫 줄의 %%writefile은 유지합니다.
import re
import torch
import torch.nn.functional as F


def parse_footer(text):
    """' 2 / 13 '을 정수 튜플 (2, 13)으로 바꾸세요.
    앞뒤와 / 양쪽 공백을 허용합니다. 각 숫자는 ASCII 숫자 1~3자리입니다.
    1 <= 현재 쪽 <= 전체 쪽일 때만 반환하고, 나머지는 None으로 보류하세요.
    None과 문자열이 아닌 값도 보류합니다. 숫자 추측과 임의 보정은 하지 마세요.
    힌트로 re.fullmatch, [0-9], 그룹 두 개, int를 사용해 보세요.
    """
    if not isinstance(text, str):
        return None
    match = re.fullmatch(r"\s*([0-9]{1,3})\s*/\s*([0-9]{1,3})\s*", text)
    if match is None:
        return None
    current, total = map(int, match.groups())
    if 1 <= current <= total:
        return current, total
    return None


def footer_features(left_text, right_text):
    """두 OCR 원문을 parse_footer로 읽고 아래 순서로 0 또는 1 다섯 개의 리스트를 만드세요.
    ① 오른쪽이 첫 쪽인가
    ② 양쪽의 전체 쪽 수가 같고 오른쪽 현재 쪽이 왼쪽 현재 쪽보다 1 큰가
    ③ 왼쪽이 마지막 쪽인가
    ④ 왼쪽을 읽을 수 없는가
    ⑤ 오른쪽을 읽을 수 없는가
    필요한 쪽을 읽지 못한 단서는 0으로 둡니다. 두 쪽이 모두 없으면 [0,0,0,1,1]입니다.
    """
    left = parse_footer(left_text)
    right = parse_footer(right_text)
    return [
        int(right is not None and right[0] == 1),
        int(left is not None and right is not None
            and left[1] == right[1] and right[0] == left[0] + 1),
        int(left is not None and left[0] == left[1]),
        int(left is None),
        int(right is None),
    ]


def fuse(left, right, hints, mode):
    """입력 left와 right는 각각 [B,D]이며 hints는 [B,5]입니다.
    1. single 모드는 오른쪽만 F.normalize(..., p=2, dim=1)로 정규화해 반환하세요.
    2. pair 모드는 왼쪽, 오른쪽, 절대 차, 원소별 곱을 원래 입력에서 만드세요.
       각 블록을 개별적으로 L2 정규화한 뒤 torch.cat(..., dim=1)으로 결합합니다.
    3. hybrid 모드는 pair 결과 뒤에 정규화하지 않은 hints를 이어 붙이세요.
    위의 세 모드 외에는 ValueError를 발생시키세요. 원본 텐서는 수정하지 않습니다.
    결과 모양은 각각 [B,D], [B,4D], [B,4D+5]입니다.
    """
    if mode == "single":
        return F.normalize(right, p=2, dim=1)
    if mode not in ("pair", "hybrid"):
        raise ValueError("mode는 single, pair, hybrid 중 하나여야 합니다.")

    blocks = (left, right, torch.abs(left - right), left * right)
    paired = torch.cat([F.normalize(block, p=2, dim=1) for block in blocks], dim=1)
    if mode == "hybrid":
        return torch.cat((paired, hints), dim=1)
    return paired
