# 70단계 검산과 재현

## 설치 없는 검산

ZIP을 풀고 credit70 폴더에서 실행한다. Python 3.10 이상이면 되고 GPU는 필요 없다. Windows에서는 CHECK-70.cmd도 제공한다.

```bash
cd ~/Downloads/credit70
python3 -BS check70.py
python3 -BS -m stage70.queue jpeg 32 > review70.csv
```

repeat, regression, eligible이 true이고 automatic_registration은 false다. 저장된 점수와 검수 기준으로 재채점하는 명령이다. review70.csv의 review_now 32건과 waiting 36건 모두 decision이 비어 있어야 한다.

## 실제 추론

CPU Linux, Python 3.12.14, PyTorch 2.11.0+cpu, PyMuPDF 1.26.6, Tesseract 5.5.0 kor 및 eng로 실행했다. Mac·Windows의 모델 실행은 별도 검증하지 않았다. 실행 ZIP에는 기존 가중치와 네 모델이 들어 있다. Git에서 시작하면 docs/replay65.md와 docs/replay67.md에 따라 이전 모델을 먼저 준비한다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -B -m stage70.manual 1 original
python -B -m stage70.manual 16 jpeg
```

먼저 local/packet70-1-original.pdf에서 2~3쪽이 서로 다른 문서인지 확인한다. 그다음 같은 파일로 실제 판단을 비교한다.

```bash
python -B -m stage70.engine local/packet70-1-original.pdf > local/first70.json
python -B -m stage70.engine local/packet70-16-jpeg.pdf > local/jpeg70.json
```

candidate는 68B, layout은 69, guard는 70이다. 첫 묶음에서 right가 3인 경계의 split은 69에서 0, 70에서 1이다. decision이 null이면 검수 대기다. 광주 북구 JPEG에서는 right 2의 분할 제안이 틀리고 검수 표시가 남는지 확인한다. 파일 생성 시 기존 검산 문서를 무단으로 덮어쓰지 않는다. 지문이 달라지면 새 폴더를 지정한다.

## 23개 기관 재추론과 모델 재학습

```bash
set -e
trial=$(mktemp -d local/run70.XXXXXX)
python -Bu -m stage70.bench local "$trial/output.jsonl"
python -BS audit70.py "$trial/output.jsonl" "$trial"
diff records/70/comparison.csv "$trial/comparison.csv"
diff records/70/budgets.csv "$trial/budgets.csv"
mkdir "$trial/models"
python -B -m stage70.train records/70/visual.jsonl "$trial/models"
for model in scan native scan_plain native_plain
do
  cmp "records/70/$model.pt" "$trial/models/$model.pt"
done
python -B -m pytest tests/test_stage70.py -q
```

훈련은 67·68A·68B의 고정된 출력과 축소 영상 통계를 사용한다. 69 행은 학습에서 제외한다. 영상 통계를 다시 만들 때는 아래 명령을 사용한다.

```bash
python -Bu -m stage70.extract local "$trial/visual.jsonl"
cmp records/70/visual.jsonl "$trial/visual.jsonl"
```

네트워크가 필요한 절차는 공개 PDF를 처음 확보할 때다. 파일 변경, 언어팩, CPU 및 라이브러리 차이로 중단되거나 수치가 달라질 수 있다. 이전 전체 중복 검사 명령은 docs/replay65.md의 stage65.screen을 stage70.screen으로 바꾸고 local/66 local/66b local/67 local/68 local/68b local/69 local/70을 뒤에 추가한다. 이번에는 누적 서명을 사용했고 모든 이전 URL을 새로 다운로드하지 않았다.

## 근거 위치

records/70/plan.json에 원본 URL과 지문, ranges.txt에 독립 판독한 문서 범위가 있다. protocol.md는 사전 기준, output.jsonl은 경계별 입력 특징과 점수, comparison.csv는 기본 정책, budgets.csv는 같은 수만큼 검수한 가정이다. 예산 layout은 69 표시 수, prior는 67 표시 수다. rerank는 69 제안에 70 순위를 적용하고 resplit은 반대로 적용한다. regression.csv와 development.csv는 개발 사례다. 원본 PDF, 개인정보와 인증키는 ZIP에 포함하지 않았다.
