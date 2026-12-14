# 2. 세 함수의 raise NotImplementedError를 직접 작성한 코드로 교체하세요.
import torch


def configure_training(model, fine_tune):
    """분류층은 항상 학습하고 fine_tune=True일 때만 encoder.layer4도 학습합니다.
    1. model.train() 후 model.encoder.eval()로 인코더의 BatchNorm 통계를 고정하세요.
       eval()은 기울기 계산을 막지 않습니다. 작은 배치라 layer4도 eval 모드를 유지합니다.
    2. model.encoder 전체에 requires_grad_(False)를 적용합니다.
       fine_tune이면 model.encoder.layer4만 다시 풀고, model.head는 항상 풀어 두세요.
    3. 반환값은 없습니다. 검증 직후나 같은 모델에서 반복 호출해도 동작해야 합니다.
    """
    model.train()
    model.encoder.eval()
    model.encoder.requires_grad_(False)
    if fine_tune:
        model.encoder.layer4.requires_grad_(True)
    model.head.requires_grad_(True)


def train_epoch(model, loader, optimizer, loss_fn, device):
    """한 바퀴 학습하고 샘플 기준 평균 손실 하나를 Python float로 반환합니다.
    호출 직전 configure_training이 설정한 모드는 그대로 두세요.
    - 매 배치의 left, right, target을 device로 옮기세요.
    - 매번 기울기 초기화, 순전파, loss_fn(logits, target), 역전파, 갱신을 실행하세요.
    - loss_fn은 배치 평균입니다. 각 loss.item()에 해당 배치 크기를 곱해 누적하고
      전체 샘플 수로 나눕니다. 빈 loader면 ValueError를 발생시키세요.
    """
    total_loss = 0.0
    total_samples = 0
    for left, right, target in loader:
        left = left.to(device)
        right = right.to(device)
        target = target.to(device)

        optimizer.zero_grad()
        logits = model(left, right)
        loss = loss_fn(logits, target)
        loss.backward()
        optimizer.step()

        batch_size = target.shape[0]
        total_loss += loss.item() * batch_size
        total_samples += batch_size

    if total_samples == 0:
        raise ValueError("학습 데이터가 비어 있습니다.")
    return total_loss / total_samples


def evaluate(model, loader, loss_fn, device):
    """model.eval() 및 torch.no_grad() 또는 inference_mode()로 평가하세요.
    입력과 정답을 device로 옮기고 학습과 같은 방법으로 평균 손실을 구하세요.
    (평균 손실 float, 원래 순서의 전체 로짓 CPU 텐서 [N])를 반환하세요.
    sigmoid를 적용하지 않습니다. 배치별 로짓을 리스트에 모아 torch.cat으로 합치세요.
    마지막 한 쌍도 유지하고, 빈 loader면 ValueError를 발생시키세요.
    종료 시 모델은 eval 상태로 유지합니다.
    """
    model.eval()
    total_loss = 0.0
    total_samples = 0
    all_logits = []
    with torch.no_grad():
        for left, right, target in loader:
            left = left.to(device)
            right = right.to(device)
            target = target.to(device)

            logits = model(left, right)
            loss = loss_fn(logits, target)
            batch_size = target.shape[0]
            total_loss += loss.item() * batch_size
            total_samples += batch_size
            all_logits.append(logits.detach().cpu())

    if total_samples == 0:
        raise ValueError("검증 데이터가 비어 있습니다.")
    return total_loss / total_samples, torch.cat(all_logits, dim=0)
