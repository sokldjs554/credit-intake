# 2. 세 곳의 raise NotImplementedError를 교체하세요.
import torch
from torch import nn
import numpy as np


class PacketBoundary(nn.Module):
    def __init__(self,encoder,head,fuse):
        super().__init__()
        self.encoder=encoder
        self.head=head
        self.fuse=fuse

    def forward(self,pages,hints):
        """입력은 정규화된 한 묶음의 이미지 [P,3,224,224]와 OCR 단서 [P-1,5]입니다.
        self.encoder(pages)를 한 번만 호출하면 [P,512] 특징이 나옵니다.
        특징의 마지막 쪽을 제외한 부분이 왼쪽, 첫 쪽을 제외한 부분이 오른쪽입니다.
        self.fuse(left, right, hints, "hybrid")에 두 특징과 단서를 전달하세요.
        self.head 통과 후 마지막 차원만 없애 [P-1] 로짓을 반환하세요.
        첫 쪽은 자동으로 문서 시작이므로 따로 예측하지 않습니다.
        """
        features = self.encoder(pages)
        left = features[:-1]
        right = features[1:]
        combined = self.fuse(left, right, hints, "hybrid")
        return self.head(combined).squeeze(-1)


def export_onnx(model,pages,hints,path):
    """model.eval() 후 torch.onnx.export로 ONNX FP32 파일을 path에 저장하세요.
    입력 예시는 (pages, hints), 이름은 input_names=["pages","hints"], output_names=["logits"]입니다.
    dynamic_axes에서 pages의 0번 축은 "P", hints와 logits의 0번 축은 "B"로 지정하세요.
    예를 들어 한 입력의 동적 크기는 {"pages": {0: "P"}}로 표시합니다.
    opset_version=17, dynamo=False를 명시하세요. 경로는 str(path)를 쓰세요.
    """
    model.eval()
    torch.onnx.export(
        model,
        (pages, hints),
        str(path),
        input_names=["pages", "hints"],
        output_names=["logits"],
        dynamic_axes={
            "pages": {0: "P"},
            "hints": {0: "B"},
            "logits": {0: "B"},
        },
        opset_version=17,
        dynamo=False,
    )


def ort_logits(session,pages,hints):
    """입력은 이미 변환된 float32 NumPy 배열입니다. session은 미리 만든 ONNX Runtime 세션입니다.
    페이지 수가 1~20이 아니거나 hints.shape가 (페이지 수-1, 5)가 아니면 ValueError입니다.
    한 쪽이면 추론을 건너뛰고 np.empty((0,),dtype=np.float32)를 반환하세요.
    그 외에는 session.run(["logits"], {"pages": pages, "hints": hints})의 첫 결과를 반환하세요.
    """
    n_pages = pages.shape[0]
    if not 1 <= n_pages <= 20 or hints.shape != (n_pages - 1, 5):
        raise ValueError("페이지 수는 1~20이고 OCR 단서는 [페이지 수-1, 5]여야 합니다.")
    if n_pages == 1:
        return np.empty((0,), dtype=np.float32)
    return session.run(["logits"], {"pages": pages, "hints": hints})[0]
