# 71 · 71B · 71C 검산과 실행

## 저장 기록 검산

압축을 풀고 credit71 폴더에서 Python 3.10 이상을 사용한다. Windows에서는 CHECK-71.cmd도 가능하다. 별도 설치와 GPU가 필요 없다.

```bash
cd ~/Downloads/credit71
python3 -BS check71.py
python3 -BS check71b.py
python3 -BS check71c.py
python3 -BS -m stage71c.queue jpeg 19 > review71.csv
```

세 검사에서 repeat와 regression은 true, eligible과 automatic_registration은 false다. 저장된 출력을 재채점한다. 71C의 improved_scan_budget은 스캔 한 조건 이상에서 개선됐다는 뜻이다. 모든 조건이 통과했는지는 gates.csv로 확인한다. review71.csv의 review_now 19건, waiting 43건 모두 decision은 공란이다.

## 실제 CPU 추론과 직접 검산

검증 환경은 Linux x86-64, Python 3.12, PyTorch CPU, Tesseract kor+eng다. Windows·Mac의 재추론은 확인하지 않았다. Tesseract와 한국어·영어 데이터를 먼저 설치하고 두 언어를 확인한다. ZIP에는 local/models65와 local/models67 등 기존 가중치가 있다. Git에서 시작하면 docs/replay65.md, replay67.md 절차로 모델을 준비한다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -B -m stage71c.manual 1 original
```

먼저 local/packet71c-1-original.pdf의 네 쪽을 읽는다. 신청서와 동의서가 한 부인지 판단하고 문서별 쪽 수를 순서대로 적는다. 아래 첫 명령은 입력 방법의 예다. 본인이 판단한 묶음 길이를 넣는다. 기록 파일은 덮어쓰지 않는다.

```bash
python -BS -m stage71c.blind local/packet71c-1-original.pdf local/my-counts.json --lengths 1 1 1 1
python -B -m stage71c.engine local/packet71c-1-original.pdf > local/run71.json
python -BS -m stage71c.blind local/packet71c-1-original.pdf local/my-counts.json --result local/run71.json
python -BS -m stage71.review local/packet71c-1-original.pdf local/run71.json > local/task.json
```

differences는 사용자 판단과 제안이 다른 곳이다. marked는 모델이 검수를 요청한 곳이며 needs_review는 두 목록의 합집합이다. 이 절차에 사람이 기록한 쪽 수는 모델의 정답률에 넣지 않는다. 비교 후 records/71c/ranges.txt 첫 줄을 열어 확인한다.

local/task.json을 local/choices.json으로 복사한 뒤 choices 안의 각 오른쪽 쪽 번호에 이어짐은 0, 새 시작은 1을 입력한다. null은 미결이다. 다음 명령은 입력 PDF와 추론 결과가 일치해야 동작한다. 모든 검수 대상이 해소돼도 초안만 생성한다.

```bash
python -BS -m stage71.review local/packet71c-1-original.pdf local/run71.json local/choices.json
python -B -m stage71c.manual 11 jpeg
python -B -m stage71c.engine local/packet71c-11-jpeg.pdf > local/run11.json
```

추론 결과의 guard는 70, first71은 첫 수정, second71은 71B, new는 71C다. 제안 split과 검수 review를 구별한다. decision이 null이면 미결이다.

## 전체 재실행

```bash
set -e
for v in 71 71b 71c
do
  trial=$(mktemp -d local/run.XXXXXX)
  python -Bu -m stage${v}.bench local "$trial/output.jsonl"
  python -BS audit${v}.py "$trial/output.jsonl" "$trial"
  diff records/$v/comparison.csv "$trial/comparison.csv"
  diff records/$v/budgets.csv "$trial/budgets.csv"
done
python -B -m pytest tests/test_stage71*.py -q
```

첫 다운로드는 네트워크를 사용한다. 원본 변경 시 지문 검사가 중단되며 OCR 버전·언어팩과 연산 환경 차이로 결과가 달라질 수 있다. 입력 분석 시 서버 전송은 없다. 71 모델 재적합은 tests/test_stage71c.py와 함께 실행되는 test_stage71.py의 test_freeze가 기존 69·70에서 다시 적합해 계수를 비교한다. 별도 복사본에서는 python -B -m stage71.train으로 학습할 수 있다. 이 명령은 기존 model.json, oof.json을 교체한다.

상세 추적은 records/71c/output.jsonl, boundaries.csv, documents.csv, paired.csv, timing.csv를 본다. budgets.csv의 unmarked는 가정한 한도 밖 오류, comparison.csv의 unmarked는 실제 미표시 오류다. 같은 자료의 변형과 반복을 독립 표본으로 합산하지 않는다. 이전 전체 중복 검사는 docs/replay65.md의 stage65.screen을 stage71c.screen으로 바꾸고 local/66 local/66b local/67 local/68 local/68b local/69 local/70 local/71 local/71b local/71c를 차례로 추가한다. 이번 실행에는 이전 영상 서명 캐시를 사용했다.
