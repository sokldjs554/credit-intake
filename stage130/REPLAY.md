# 기업여신 검수 실험 재현
브라우저에서 직접 실행한 CNN과 CPU Qwen을 비교합니다. 원본 PDF는 포함하지 않습니다. 먼저 records/130/protocol.md 및 frozen.json에서 기관과 정답을 확인하세요. 아래 명령은 Linux와 Python 3.12 기준입니다. credit-local.zip을 이 폴더의 kit/ 하위에 풀면 kit/ui/review.html이 있어야 합니다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r stage130/requirements.txt numpy onnx onnxruntime playwright
python -m playwright install chromium
mkdir -p work
python -m stage130.packet work
python -m stage130.runner --out work work/fresh.pdf work/related.pdf
python -m stage130.score kit/ui work
```

기관 다운로드가 차단되면 frozen.json의 4개 URL에서 받은 원본을 work 폴더에 각 키 이름으로 저장하세요. 예를 들어 1_9.pdf로 저장합니다. 지문이 다르면 대체하지 마세요. 첫 실행에 MobileNetV3와 Qwen 가중치를 받습니다. Qwen 약 7.1 GiB, CPU에서는 여러 분이 걸립니다. 라이선스와 모델 정보는 START.md를 참고하세요. 계산 결과가 records/130/scores.json을 대체하므로 제공본은 별도로 보관하세요. 기존 Qwen 판정 재검산만 하려면 runner 명령을 생략하고 records/130/*.vlm.json 두 개를 work로 복사하세요. Chromium 버전과 기기에 따라 래스터, 처리 시간, 수치가 달라질 수 있습니다.

브라우저 확인은 kit/ui를 로컬 키트 방식으로 엽니다. fresh.pdf를 선택한 후 '분할안 선택'에서 fresh.vlm.json을 연결합니다. 사용자가 확인하면 CNN 분할안과 규칙을 번갈아 적용할 수 있습니다. VLM 보류는 적용 시 기존 선택을 유지합니다. 검수 경고는 최초 규칙과 모델 판정 기준입니다. 재무제표 자산총계는 정답 범위를 지정한 별도 추출 평가입니다.

배포용 노트북 및 PC 키트 생성기는 stage130/package.py입니다. 실험용 ZIP에는 원 프로젝트에서 사용한 115~121단계의 함수만 발췌해 담았습니다. 전체 연구 저장소 또는 원본 학습 데이터가 필요하지 않습니다.
