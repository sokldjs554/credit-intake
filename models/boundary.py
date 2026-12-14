# 2. 네 곳의 raise NotImplementedError를 교체하세요. 파일명과 인터페이스는 유지하세요.
import torch
from torch import nn
from torchvision.models import resnet18


def pair_features(left, right):
    """[B,D] 특징 두 개를 [B,4D]로 결합합니다.
    왼쪽, 오른쪽, 두 특징 차의 절댓값, 원소별 곱 순서입니다.
    힌트로 torch.cat의 dim과 torch.abs를 확인하세요.
    """
    return torch.cat(
        (left, right, torch.abs(left - right), left * right),
        dim=1,
    )


class BoundaryNet(nn.Module):
    def __init__(self, use_pair=True):
        super().__init__()
        self.use_pair = use_pair
        # self.encoder에 resnet18(weights=None) 하나만 만드세요.
        # encoder.fc.in_features로 D를 읽고 fc를 nn.Identity()로 교체하세요.
        # self.head는 출력 1개인 nn.Linear입니다. 입력 폭은 두 쪽이면 4D, 한 쪽이면 D입니다.
        self.encoder = resnet18(weights=None)
        feature_dim = self.encoder.fc.in_features
        self.encoder.fc = nn.Identity()
        self.head = nn.Linear(feature_dim * 4 if self.use_pair else feature_dim, 1)

    def forward(self, left, right):
        """left와 right의 크기는 각각 [B,3,224,224]입니다.
        두 쪽 모드에서는 같은 self.encoder로 각각 특징을 추출하고 pair_features로 합칩니다.
        한 쪽 모드에서는 오른쪽만 인코딩합니다.
        self.head를 통과시킨 후 [B] 모양의 로짓을 반환하세요.
        배치가 1이어도 [1]이어야 합니다. 마지막 축만 squeeze하세요.
        sigmoid나 반올림을 적용하지 마세요.
        """
        if self.use_pair:
            left_features = self.encoder(left)
            right_features = self.encoder(right)
            features = pair_features(left_features, right_features)
        else:
            features = self.encoder(right)
        return self.head(features).squeeze(-1)


def boundary_loss(logits, target):
    """[B] 로짓과 [B] float32 정답을 받아 평균 이진 분류 손실 하나를 반환하세요.
    nn.BCEWithLogitsLoss를 사용합니다. 역전파가 가능하도록 텐서로 반환하세요.
    """
    return nn.BCEWithLogitsLoss(reduction="mean")(logits, target)
