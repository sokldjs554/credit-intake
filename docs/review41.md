# 기업번호 검수와 숫자 인식 실험

## 어떤 주장이 가능한가

한글 OCR이 네 곳의 기업번호를 같은 오답으로 읽어도 서류 간 일치 검사는 통과할 수 있다. 그래서 기존 숫자 재판독에 **추가 거부권**만 갖는 ONNX 판독기를 붙였다. 문서의 원본 해시와 라벨을 확인하는 기존 경로를 유지한다. 확인창에서 원문, 기존 결과, 새 후보와 사유를 대조한다. 충돌, 불안정, 빈 입력, 여섯 자리 위반 및 기존 보류는 값을 지우고 등록을 막는다. 격리 후에는 남은 문서의 보류 사유를 다시 검사한다. 통과해도 명시적인 확인이 있어야 로컬 모의 전산에만 보낼 수 있다.

- 학습된 금융 OCR의 실제 대상은 미리 위치가 지정된 2~8자리 숫자다. 여기서는 그 범위 안에 드는 합성 기업번호 6자리만 연결한다. 통화 단위와 자릿수가 섞인 신청액에는 기존 규칙을 유지한다.
- 31·32의 사용자 분할·보류 정책 구현은 experiments/step31, step32, 33단계 입력 코드는 experiments/replay33에 있다. 35~40의 해시 고정 스크립트는 experiments/credit40에 있다. 실제 40단계 분할은 run38.fold를 사용한다. 31단계의 작성자·거래 분리 기능과 구분한다.
- 40단계의 practice/my_vit.py는 지원자 제출본이다. 실습 뼈대와 평가 도구, 41단계 분석·통합·테스트는 Codex가 작성했다. Kaggle의 Triton과 vLLM은 별도 합성 실험이다.

## 사전 고정한 진단

[계획](../records/41/protocol.md)과 판독 코드를 dced539에서 고정했다. 합성 초기 모델과 300개 숫자열을 사용했다. 같은 숫자의 4조건을 독립 표본으로 더하지 않는다. 32픽셀 높이로 축소할 때 위아래 여백이 커지면 실제 숫자에 배정되는 픽셀이 줄어든다. Otsu로 찾은 잉크가 높이의 60% 미만이고 가장자리에 닿지 않을 때만 주변 여백을 잉크 높이의 12%로 정리했다.

| 조건별 300개 중 전체 정답 | StripViT 전 → 후 | CNN 전 → 후 |
|---|---:|---:|
| 보통 |300 → 300|300 → 300|
| 여백 확대 |59 → 300|134 → 300|
| 여백 확대와 흐림 |31 → 300|116 → 300|
| 여백 확대와 가로선 |57 → 57|107 → 107|

가로선이 외곽까지 닿으면 개입하지 않는다. 단순한 글꼴과 배경에서 특정 원인을 분리한 실험이다. 위 결과를 실제 금융 문서의 개선으로 환산할 수 없다. 이 실험용 전처리는 최종 FP32에 적용하지 않았다. 데모의 위치가 고정된 합성 번호는 별도로 밝기 128 미만의 전체 범위를 사용한다. [시드별 원시 집계](../records/41/synthetic.json)에 없는 카운트는 0이다.

## 실행

저장소 루트에서 Python 3.12와 [앱 준비 절차](review-app.md)의 환경을 사용한다. 추가로 opencv-python-headless, rapidfuzz, DejaVu 글꼴이 필요하다. 스크립트는 GPU를 사용하지 않는다.

```bash
python -m pytest tests -q
python -m experiments.margins > /tmp/margins.json
diff -u records/41/synthetic.json /tmp/margins.json
python experiments/credit40/evidence/user-kaggle/verify.py
# review-app.md의 work와 samples 준비 후
python -m tools.review41 "$work" "$work" samples
python -m webapp.server "$work" "$work" samples --port 8851 --synthetic-ocr
# 별도 터미널에서 Playwright와 /usr/bin/chromium 설치 후
python tools/browser41.py
```

로컬 서버에서 H07을 열고 예제 직접 분석을 누른다. 기업번호의 합성 CNN 후보를 확인한다. H02에서는 다른 기업 신청서 4~5쪽을 격리한다. H06과 N05는 등록할 수 없어야 한다. 저장된 예제에는 새 추론 결과를 덧붙이지 않는다. [실행 1](../records/41/pipeline-1.json)과 [실행 2](../records/41/pipeline-2.json)의 ms는 입력부터 서버 분석까지이고 화면 표시 및 등록 시간은 제외한다. [브라우저 기록](../records/41/browser.json)은 데스크톱 Chromium의 두 화면 크기다.

승인된 로컬 환경에서만 서버의 --synthetic-ocr를 --ocr40 "/절대경로/ocr-fp32.onnx"로 바꾼다. tools.review41에도 같은 --ocr40 인수를 줄 수 있다. 지정한 지문과 다르면 로드를 거부한다. 옵션을 생략하면 서버는 원래 판독 방식이다. 합성 ONNX를 사용한 통합 4건은 최종 금융 가중치의 통합 성능을 입증하지 않는다.

