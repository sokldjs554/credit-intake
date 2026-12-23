# 검산과 재현

## 1. 설치 없이 저장 결과 확인

ZIP을 풀고 credit69 안에서 다음 명령을 실행한다. Windows에서는 CHECK-69.cmd를 사용할 수 있다. 검산은 Python 3.10 이상 표준 라이브러리만 사용한다.

```bash
cd ~/Downloads/credit69
python3 -BS check69.py
```

repeat가 true이고 doc_change는 0, equal_error_change는 -1, replace와 automatic_registration은 false다. 입력 지문과 기존 점수에서 제안 및 검수 표시를 다시 계산하고 CSV와 비교한다. 실제 PDF 추론은 아래와 같이 별도로 실행한다.

## 2. 공개 서식 직접 판독

Linux CPU, Python 3.12.14, PyMuPDF 1.26.6, PyTorch 2.11.0+cpu, NumPy 2.5.5, Pillow 13.0.0, Tesseract 5.5.0에서 확인했다. 전체 실행에는 kor와 eng 언어팩이 필요하다. Mac과 Windows에서의 실제 모델 실행은 확인하지 않았다. ZIP에 local/models65와 local/models67이 포함된다. Git에서 시작할 때는 docs/replay65.md와 docs/replay67.md에 따라 기존 가중치를 먼저 준비한다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
tesseract --list-langs
python -B -m stage69.manual 8 original
```

local/packet69-8-original.pdf의 3쪽과 4쪽을 읽고 새 문서가 시작하는지, 검수가 필요한지 먼저 적는다. 같은 파일을 반복 생성하면 PDF 끝의 자동 생성 ID 차이만 허용한다. 다른 내용이면 기존 파일을 유지하고 중단한다. 아래로 실제 추론 후 local/result69.json의 right가 4인 항목을 확인한다.

```bash
python -B -m stage69.engine local/packet69-8-original.pdf > local/result69.json
python -B -m stage69.manual 12 jpeg
python -B -m stage69.engine local/packet69-12-jpeg.pdf > local/jpeg69.json
```

previous는 67, candidate는 68B, layout은 69다. split 1은 분할 제안, 0은 연결 제안이며 decision이 null이면 검수 대기다. 첫 예제의 4쪽은 사업계획서 안쪽이라 연결이 맞다. 두 방식이 모두 잘못 분할하되 검수 표시가 있다. 21건 제한을 별도 적용한 결과는 boundaries.csv의 candidate_equal과 layout_equal에서 확인한다. 두 번째 예제는 9쪽이 근로계약서의 시작이다. JPEG의 OCR 버전과 언어팩 차이로 판정이 달라질 수 있다.

## 3. 15개 기관 전체 추론과 대조

```bash
set -e
trial=$(mktemp -d local/trial.XXXXXX)
python -Bu -m stage69.bench local "$trial/output.jsonl"
python -BS audit69.py "$trial/output.jsonl" "$trial"
diff records/69/comparison.csv "$trial/comparison.csv"
diff records/69/budgets.csv "$trial/budgets.csv"
python -Bu -m stage69.shared local "$trial/shared.jsonl"
python -BS -m stage69.timing "$trial/shared.jsonl"
python -B -m pytest tests/test_stage69.py -q
```

shared는 저장된 추론과 새 경로의 특징·점수·판정을 대조한다. 원본은 준비 실행 후 두 경로의 순서를 바꿔 두 번씩 측정한다. 변환본은 새 경로의 판정 일치만 검사한다. PDF를 불러오는 네트워크와 묶음 생성, 모형 초기화는 시간에서 제외했다. 동일한 CPU에서도 시간의 수치 일치는 요구하지 않는다.

## 4. 다시 학습하기

```bash
work=$(mktemp -d local/train.XXXXXX)
python -Bu -m stage69.extract local "$work/fit.jsonl"
python -B -m stage69.train "$work/fit.jsonl" "$work/model.json"
cmp records/69/model.json "$work/model.json"
```

학습에는 67과 68A만 쓴다. 68B는 개발 사례 확인용으로만 추출한다. CPU와 라이브러리가 다르면 수치가 다를 수 있다. 전체 중복 검사를 재현하려면 docs/replay65.md에 있는 stage65.screen 명령을 stage69.screen으로 바꾸고 마지막에 local/66 local/66b local/67 local/68 local/68b local/69를 추가한다. 이번에는 이전 누적 서명에 68B와 69를 이어 검사했다. 과거 모든 자료를 처음부터 다시 받은 것은 아니다.

출처별 링크와 SHA-256은 records/69/plan.json에 있다. 공개 첨부 파일이 변경되면 검증이 중단된다. PDF와 고객 자료는 배포본에 포함하지 않았다.
