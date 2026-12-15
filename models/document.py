# 셀 2 · 네 곳의 raise NotImplementedError를 직접 바꾸세요.
import torch
from torch import nn
from torch.nn import functional as F


class DocumentHead(nn.Module):
    def __init__(self, dim=512, classes=5):
        super().__init__()
        # 첫 쪽 특징과 전체 쪽 평균 특징을 이어 붙입니다.
        # self.fc에 입력 2*dim, 출력 classes인 nn.Linear를 만드세요.
        self.fc = nn.Linear(2 * dim, classes)

    def forward(self, features, spans):
        """features는 한 묶음의 [P,D] 특징입니다. spans는 1부터 시작하는 양끝 포함 구간 목록입니다.
        예시 [(1,3),(4,4)]의 첫 구간은 features[0:3]입니다.
        구간이 없거나 1 <= start <= end <= P가 깨지면 ValueError를 내세요.
        각 구간에서 첫 행과 전체 행의 평균(dim=0)을 순서대로 torch.cat 하세요.
        구간별 벡터를 torch.stack하고 self.fc를 한 번 통과한 로짓 [구간 수,classes]를 반환하세요.
        여기서는 softmax를 적용하지 않습니다.
        """
        if not spans:
            raise ValueError("문서 구간이 비어 있습니다.")
        vectors = []
        page_count = features.shape[0]
        for start, end in spans:
            if not 1 <= start <= end <= page_count:
                raise ValueError("문서 구간이 페이지 범위를 벗어났습니다.")
            pages = features[start - 1:end]
            vectors.append(torch.cat((pages[0], pages.mean(dim=0)), dim=0))
        return self.fc(torch.stack(vectors, dim=0))


def train_step(model, optimizer, features, spans, targets):
    """optimizer로 기존 기울기를 지우고 model을 학습 모드로 바꾸세요.
    model(features, spans)와 정수 정답 targets로 F.cross_entropy를 계산하세요.
    역전파 후 한 번 갱신하고, 갱신 전 계산한 loss를 파이썬 float로 반환하세요.
    """
    optimizer.zero_grad()
    model.train()
    logits = model(features, spans)
    loss = F.cross_entropy(logits, targets)
    loss.backward()
    optimizer.step()
    return loss.item()


def decide(logits, threshold):
    """logits는 [문서 수,종류 수]입니다. threshold가 [0,1] 밖이면 ValueError입니다.
    각 행의 softmax 최대 확률이 threshold 이상이면 해당 종류의 열 번호(0부터)를,
    그보다 낮거나 행에 NaN 또는 무한대가 있으면 -1을 반환하세요.
    결과는 int의 리스트입니다. 동점일 때는 가장 앞쪽 열을 사용하세요.
    힌트 · torch.isfinite(row).all(), row.softmax(dim=0).max(dim=0), .item()
    """
    if not 0 <= threshold <= 1:
        raise ValueError("threshold는 0 이상 1 이하여야 합니다.")
    predictions = []
    for row in logits:
        if not torch.isfinite(row).all():
            predictions.append(-1)
            continue
        probability, index = row.softmax(dim=0).max(dim=0)
        predictions.append(int(index.item()) if probability.item() >= threshold else -1)
    return predictions
