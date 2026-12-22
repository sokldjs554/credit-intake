"""문자 위치별 Strip ViT 순전파와 CTC 학습 한 단계."""

import torch


def forward(net, x):
    """흑백 이미지 배치를 위치별 문자 로짓 [B, 40, 11]로 변환한다."""
    # 높이 축만 제거해 배치 크기가 1이어도 배치 축을 유지한다.
    patches = net.patch(x).squeeze(2)
    features = patches + net.local(patches)
    tokens = features.transpose(1, 2) + net.pos

    for block in net.blocks:
        tokens = block(tokens)
    return net.head(net.norm(tokens))


def step(net, x, y, lengths, optimizer, criterion):
    """CTC 손실을 계산하고 기울기 노름을 제한한 뒤 가중치를 갱신한다."""
    optimizer.zero_grad(set_to_none=True)
    logits = forward(net, x)
    # CTC 입력은 시간, 배치, 문자 클래스 순서다.
    log_probs = logits.log_softmax(dim=-1).transpose(0, 1)
    input_lengths = torch.full_like(lengths, log_probs.size(0))
    loss = criterion(log_probs, y, input_lengths, lengths)
    if not torch.isfinite(loss):
        raise FloatingPointError("CTC 손실이 유한하지 않아 학습을 중단합니다.")

    loss.backward()
    torch.nn.utils.clip_grad_norm_(net.parameters(), max_norm=3.0, error_if_nonfinite=True)
    optimizer.step()
    return loss
