# 기업 여신 서류 접수와 원문 검수

한 PDF에 묶인 신청서와 증빙 서류를 나누고, 추출한 기업 정보와 금액을 원문에서 확인하는 개인 프로젝트입니다. **두 모델이 같은 답을 내도 잘못된 문서에 값을 붙일 수 있습니다.** 그래서 서류의 경계와 필드의 근거를 따로 검수합니다.

[**데모 ZIP 다운로드 · 134단계**](https://raw.githubusercontent.com/sokldjs554/credit-intake/demo-134/credit-review-134.zip) · [실행 안내](stage134/START.md) · [모바일 화면](records/134/credit-review-390.jpg) · [검증 기록](records/134/README.md)

**134단계** · 원본 개발 커밋 `797dab8` · [Sites 버전 11](records/134/deployment.json) · [이전 실험 목록](EXPERIMENTS-through-129.md)

![가상 여신신청서 4쪽에서 기업번호 원문과 두 후보를 함께 확인하는 검수 화면](records/134/credit-review-1360.jpg)

## 검수자가 확인하는 두 가지

1. **이 값은 어디에서 나왔나?** 가상 신청서 4쪽의 기업번호 후보는 `720303`과 `120303`입니다. 저장 예제는 값을 비워 둡니다. 원문과 대조해 고르거나 직접 입력하고, 판단하기 어려우면 보류합니다. 값의 형식이 맞아도 실제 번호인지는 별도 확인이 필요합니다.
2. **이 쪽은 어느 회사의 서류인가?** **서류 구성 → 3·4쪽 대조**를 엽니다. 신청금액은 같지만 상호가 바뀌고 쪽 번호가 다시 시작합니다. 두 쪽을 분리하거나 이어 붙이고, 결정하기 어려운 경계는 보류합니다. 직접 결정하거나 보류한 경계는 모델 일괄 적용에서 제외합니다.

## 내 PDF로 실행하기

[실행 파일 `credit-review-134.zip`](https://raw.githubusercontent.com/sokldjs554/credit-intake/demo-134/credit-review-134.zip)을 모두 풉니다. main 브랜치만 복제한 경우 OCR 언어 파일, 추론 엔진 등 배포 자산이 빠져 있습니다. 실행 ZIP의 SHA-256은 [배포 기록](records/134/deployment.json)에 있습니다.

```sh
unzip credit-review-134.zip
cd credit-review
python3 start.py
```

Windows에서는 압축 해제 후 `START.cmd` 또는 `python start.py`를 사용합니다. Python 3.9 이상과 최신 Chrome 또는 Edge를 권장합니다. 기본 실행에 GPU나 추가 Python 패키지는 필요 없습니다. [실행 안내](stage134/START.md)

**PDF 열기 → 예제 직접 분석 / 내 PDF 선택**으로 실제 판독을 시작합니다. 암호 없는 PDF 한 개, 최대 20쪽·25 MiB까지 지원합니다. 기본 판독은 브라우저에서 처리합니다. 새 파일을 열기 전에 수정 결과를 저장하세요. JSON에는 원문과 편집 내용이 들어가므로 개인정보가 포함된 파일은 공유하지 마세요.

| 처리 단계 | 실행 방식 | 코드 |
|---|---|---|
| 페이지 읽기 | PDF.js 텍스트 추출, 필요할 때 한글 Tesseract OCR | [reader.js](webapp/reader.js) |
| 분할·분류·추출 | 문자 규칙으로 첫 결과 생성. 여신신청서, 사업자등록증, 재무제표, 납세증명서, 거래내역서 대상 | [서식과 검증](docs/credit-forms-128.md) |
| 다쪽 문서 확인 | PyTorch MobileNetV3를 ONNX로 변환해 브라우저에서 인접 쪽을 비교 | [변환](stage130/export.py) · [모델 연결](webapp/models.js) |
| 추가 판독 | 별도 PC 또는 Kaggle에서 Qwen을 실행한 뒤 대응하는 결과를 연결. 웹에서 VLM 가중치를 실행하지 않음 | [PC 실행](stage130/START.md) |
| 검수·저장 | 원문 강조, 수정·보류, 경계 복구, 결과 JSON과 이미지 기반 분할 PDF 저장 | [검수 화면](webapp/workspace.js) |

금융기관 전산에는 전송하지 않습니다. [모의 전산과 중복 등록 시험](stage88/exercise.py)은 별도 실험입니다.

## 경계를 한 곳 놓쳤을 때 생긴 일

기존 실험 기록에서 새로 확인한 국내 3기관의 공개 서류 11쪽을 합치고 인접한 10곳을 채점했습니다. 보류를 포함한 전체가 분모입니다. [사전 기준](records/130/protocol.md) · [자료 및 정답](records/130/frozen.json) · [판정별 결과](records/130/report.md) · [재현](stage130/REPLAY.md)

| 방법 | 정답 | 과분할 | 누락 | 보류 |
|---|---:|---:|---:|---:|
| 문자 규칙 | 6 | 2 | 2 | 0 |
| CNN | 9 | 0 | 1 | 0 |
| Qwen + 보조 판정 | 6 | 1 | 1 | 2 |

위임장 다음의 재무제표에서 CNN 분할 점수는 0.4858로 기준 0.5에 미달했습니다. Qwen도 연결을 골랐습니다. 규칙이 맞힌 이 경계를 CNN 판단으로 바꾸자 재무제표 두 건 중 한 건의 자산총계가 빠졌습니다. 규칙과 CNN이 다른 5곳을 검수하면 규칙 오류 4건을 모두 확인할 수 있었습니다. 텍스트가 있는 소규모 PDF 시험으로, 미학습 기관 전체나 스캔 서류의 정확도를 추정하기에는 부족합니다.

## 별도 실험에서 확인한 효과와 비용

- **검수 부담** · [121단계 원본 49곳](records/121/test/result.json)에서 후보 방식은 오류를 9건에서 7건으로 줄였지만 검수 표시가 17곳에서 18곳으로 늘었습니다. 기본 경로로 채택하지 않았습니다.
- **재무표 KIE** · [한 기관의 지정 표 30칸](records/23/evaluation.json)에서 행의 항목 분류를 추가 학습하자 정답이 10→23칸, 보류가 18→5칸으로 바뀌었습니다. 오기입은 두 조건 모두 2칸입니다.
- **GPU 경계 모델** · [Tesla T4 배치 1, 500회](records/87/gpu87.csv)의 모델 호출 중앙값은 PyTorch FP32 170.06μs, TensorRT FP16 허용 103.74μs였습니다. PDF 전체 처리 시간과 구분합니다.

### 숫자 OCR · Linux CPU 합성 시험

같은 합성 숫자열 72칸으로 모델 파일 크기와 모델 호출 시간을 비교했습니다. [실험 기록](docs/review43.md) · [1차 결과](records/43/synthetic1.json) · [2차 결과](records/43/synthetic2.json)

| 엔진 | 정답 / 72칸 | 모델 크기(B) | 호출 중앙값 1차 / 2차(ms) | 1차 최고 메모리(MiB) |
|---|---:|---:|---:|---:|
| PyTorch | 58 | 500,061 | 2.219 / 2.209 | 241.13 |
| ONNX FP32 | 58 | 494,892 | 0.459 / 0.457 | 49.32 |
| 혼합 INT8 | 59 | 143,352 | 0.491 / 0.483 | 49.63 |

혼합 INT8의 파일은 ONNX FP32보다 약 71% 작았지만 두 번 모두 호출 시간이 더 길었습니다. 합성 숫자 칸을 평가한 결과이므로 실제 신청서 전체 처리 성능으로 해석할 수 없습니다.

## 검증과 한계

저장소 루트에서 실행 ZIP을 지정합니다. 브라우저 시험에는 Python Playwright, PyMuPDF와 Chromium이 필요합니다. [회귀 테스트와 상세 환경](records/134/README.md)

```sh
python -m stage134.check credit-review-134.zip
python -m stage134.marks credit-review-134.zip
python -m pytest -q tests/test_packet_view.py tests/test_review_app.py tests/test_packet_review.py tests/test_export_packet.py
```

- [합성 15쪽](records/134/sample134b.log)에서 OCR 15쪽, CNN 14곳, 분리된 서류 6건을 확인했습니다. [화면 너비 5종](records/134/marks134.log)에서 다섯 필드의 원문 강조 영역이 모두 보였습니다. 모바일은 Chromium 터치 에뮬레이션입니다.
- [혼합 PDF·손상·암호·취소·초기화](records/134/reader134b.json)와 [회귀 테스트 14건](records/134/unit134.log)을 확인했습니다. 배포 성공과 로컬 실행을 구분합니다. 로그인 후 실사이트 조작, 실제 고객 신청서와 금융기관 내부 운영은 미검증입니다.
- 실제 고객 문서, AI Hub 원본·인증키 및 개인 학습 가중치는 배포 자료에 포함하지 않습니다. 데이터별 사용 조건과 승인 범위를 확인하세요.


## 공개 범위

이 저장소는 134단계까지의 개발 기록을 공개용으로 정리한 버전입니다. 개인 이메일을 가리고 지원 서류, 비공개 평가 보고서와 승인 환경의 원본·라벨·개인 가중치를 제외했습니다. 본문에 기록한 짧은 커밋 번호는 원본 개발 이력 기준이며 공개본에서는 달라질 수 있습니다. [배포 사이트](https://credit-packet.ykh13571.chatgpt.site)는 소유자 전용입니다. 로그인 없이 실행하려면 위의 데모 ZIP을 사용하세요.
