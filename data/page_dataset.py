# 2. 아래 네 부분을 직접 작성하세요. import와 함수 이름은 유지하세요.
import numpy as np
import torch
from PIL import Image, ImageOps
from torch.utils.data import Dataset, DataLoader


def page_tensor(image):
    """PIL 이미지를 float32 CPU 텐서 [3, 224, 224]로 변환합니다.
    1. RGB로 바꾸고 원본 비율을 유지하며 224×224 안에 맞춥니다.
       작은 그림도 확대하고 빈 곳은 흰색으로 중앙 패딩합니다.
       힌트: ImageOps.pad의 method는 Image.Resampling.BILINEAR, color는 "white".
    2. np.array로 복사하고 torch.from_numpy로 텐서를 만듭니다.
    3. HWC에서 CHW로 permute하고 float32로 바꿔 255로 나눕니다.
       값 범위는 0~1이며 원본 이미지는 수정하지 않습니다.
    """
    padded = ImageOps.pad(
        image.convert("RGB"),
        (224, 224),
        method=Image.Resampling.BILINEAR,
        color="white",
    )
    pixels = np.array(padded)
    return torch.from_numpy(pixels).permute(2, 0, 1).to(dtype=torch.float32) / 255.0


class PagePairDataset(Dataset):
    def __init__(self, rows, images):
        self.rows = rows
        self.images = images

    def __len__(self):
        """페이지 쌍 개수를 반환합니다."""
        return len(self.rows)

    def __getitem__(self, index):
        """self.rows[index]는 (left_key, right_key, boundary, relation)입니다.
        self.images는 키를 PIL 이미지로 연결한 딕셔너리입니다.
        두 키로 이미지를 찾아 각각 page_tensor로 변환하고
        (왼쪽 텐서, 오른쪽 텐서, 경계 정답 텐서) 튜플만 반환하세요.
        정답은 torch.float32 스칼라입니다. [boundary]로 감싸지 마세요.
        없는 키는 그대로 KeyError가 나야 합니다. 원본 키, 관계명은 반환하지 않습니다.
        """
        left_key, right_key, boundary, _ = self.rows[index]
        left = page_tensor(self.images[left_key])
        right = page_tensor(self.images[right_key])
        target = torch.tensor(boundary, dtype=torch.float32)
        return left, right, target


def make_loader(dataset, batch_size):
    """DataLoader를 반환합니다. 2단계에서 이미 추출하고 섞었습니다.
    전달받은 batch_size와 shuffle=False, drop_last=False, num_workers=0을 사용합니다.
    """
    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=False,
        drop_last=False,
        num_workers=0,
    )
