# 셀 2 · 아래 네 곳의 raise NotImplementedError를 교체하세요.
import math
from statistics import median
from onnxruntime.quantization import (
    CalibrationDataReader, CalibrationMethod, QuantFormat, QuantType, quantize_static
)


class PageCalibrationReader(CalibrationDataReader):
    def __init__(self, feeds):
        # 한 원소가 한 묶음입니다. 각 원소는 pages와 hints가 들어 있는 dict입니다.
        self.feeds = list(feeds)
        self.rewind()

    def rewind(self):
        """처음부터 읽도록 self.feeds의 새 이터레이터를 self.it에 저장하세요.
        힌트 · iter를 사용하세요. 원본 리스트를 바꾸지 마세요.
        """
        self.it = iter(self.feeds)

    def get_next(self):
        """호출 때마다 self.it에서 입력 딕셔너리 하나를 순서대로 반환하세요.
        모두 읽었다면 계속 None을 반환하세요. next의 두 번째 인수를 참고하세요.
        """
        return next(self.it, None)


def quantize_cnn(fp32_path, int8_path, reader):
    """quantize_static으로 CNN의 합성곱만 정적 양자화하세요.
    첫 세 인수는 str(fp32_path), str(int8_path), reader입니다.
    quant_format은 QuantFormat.QDQ, op_types_to_quantize는 Conv만 든 리스트입니다.
    per_channel을 켜고 activation_type은 QuantType.QUInt8, weight_type은 QuantType.QInt8,
    calibrate_method는 CalibrationMethod.MinMax를 사용하세요.
    변환 결과는 int8_path에 저장합니다. 원래 FP32 파일을 보존하세요.
    """
    quantize_static(
        str(fp32_path),
        str(int8_path),
        reader,
        quant_format=QuantFormat.QDQ,
        op_types_to_quantize=["Conv"],
        per_channel=True,
        activation_type=QuantType.QUInt8,
        weight_type=QuantType.QInt8,
        calibrate_method=CalibrationMethod.MinMax,
    )


def elapsed_summary(samples_ms):
    """원본 목록을 변경하지 않고 다음 키 두 개를 가진 dict를 반환하세요.
    median_ms는 중앙값, p95_ms는 오름차순에서 ceil(0.95 × 개수)번째 값입니다.
    인덱스는 0부터 시작합니다. 반올림하지 마세요. 빈 목록은 ValueError입니다.
    """
    if not samples_ms:
        raise ValueError("측정값 목록이 비어 있습니다.")
    ordered = sorted(samples_ms)
    return {
        "median_ms": median(ordered),
        "p95_ms": ordered[math.ceil(0.95 * len(ordered)) - 1],
    }
