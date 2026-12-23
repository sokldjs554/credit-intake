# 검산과 재현

## 설치 없이 기록 확인

전달 ZIP의 credit68 폴더에서 Python 3.10 이상으로 실행한다. 아래 과정에서는 PDF를 읽거나 모델을 호출하지 않는다. 표준 라이브러리로 기록 지문, 두 단계의 저장 로짓에서 복원한 67·68 판정, 검수 결정, 원본 2회 일치, 문서 범위, 기관별 재표집과 표를 대조한다. 66B는 저장 판정을 다시 채점한다.

```bash
cd ~/Downloads/credit68
python3 -B -S check68.py
```

Windows에서는 CHECK-68.cmd를 실행한다. 검산 일치와 교체 기준 통과 여부는 별개다. 68b original candidate에서 미표시 3, 정답→오답 0, 오답→정답 8, 검수 33, 복원 58이 나온다.

## 공개 서식 한 건을 직접 판독하려면

CPU에서 실행한다. Linux와 Python 3.12.14, PyMuPDF 1.26.6, PyTorch 2.11.0, Tesseract 5.5.0의 kor+eng 조합으로 확인했다. Mac과 Windows의 전체 모델 실행은 검증하지 않았다. GPU 측정용 gpu67.ipynb와는 독립적이다. 전달 ZIP에는 재학습 없이 실행할 가중치가 있다. Git만 사용하는 경우 docs/replay65.md와 docs/replay67.md에 따라 모델을 먼저 준비한다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
tesseract --list-langs
python -B -c "from stage68b.plan import spec,Path;from stage59.data import packet;s=spec();Path('local/example.pdf').write_bytes(packet(s,s['packets'][15],Path('local/68b')))"
python -B -m stage68b.engine local/example.pdf > local/result68.json
```

공개 원본은 처음에만 받는다. URL 또는 파일이 변경되면 중단할 수 있다. 개인 서식이나 고객 자료를 올릴 필요가 없다. local/example.pdf에서 2쪽과 3쪽을 대조하고 local/result68.json의 각 pairs에서 right가 3인 행을 찾는다. split 1은 새 문서, 0은 연결이다. previous는 67, initial은 68A, candidate는 68B, legacy는 66B다. 67은 분할, 68B는 연결을 제안한다. 두 경우 모두 decision이 null이면 검수 대기다.

## 전체 자료로 실제 추론 재실행

공개 원본 다운로드와 한국어·영어 Tesseract 언어팩이 필요하다. 파일 생성은 기존 결과를 덮어쓰지 않도록 새 경로만 허용한다. 원본의 공개 여부와 재배포 허용은 다를 수 있어 원본은 제공하지 않는다.

```bash
set -e
trial=$(mktemp -d local/trial.XXXXXX)
mkdir "$trial/a" "$trial/b"
python -Bu -m stage68.bench local "$trial/a/output.jsonl"
python -Bu -m stage68b.bench local "$trial/b/output.jsonl"
python -BS audit68.py "$trial/a" --write
python -BS audit68b.py "$trial/b" --write
diff records/68/comparison.csv "$trial/a/comparison.csv"
diff records/68b/comparison.csv "$trial/b/comparison.csv"
python -B -m pytest tests/test_stage68.py -q
```

전체 평가는 두 번의 별도 실험이다. 68B 회귀표는 저장된 67·68A 점수와 구조 단서로 만든다. 구조 단서까지 다시 만들려면 같은 환경에서 아래를 실행한다.

```bash
python -B -m stage68b.regress local > "$trial/context.jsonl"
python -BS -c "import sys,json;from pathlib import Path;from audit68b import regression;assert regression(Path(sys.argv[1]))==regression()" "$trial/context.jsonl"
```

과거 전체 서식의 중복 검사는 docs/replay67.md의 stage67.screen 대신 stage68b.screen을 사용하고 마지막에 local/68 local/68b를 추가한다. 이번 실행은 이전 단계의 누적 서명과 공개 원본 캐시를 사용했다. 이전 모든 원천 URL을 새로 내려받는 과정은 검증하지 않았다. 언어팩·PDF 엔진·CPU에 따라 인식과 시간이 달라질 수 있다.

## 파일 안내

- records/68과 records/68b 각각의 protocol.md와 plan.json에 평가 조건, 최초 수집 경로, SHA-256, 페이지 범위와 픽셀 지문이 있다. ranges.txt는 사람이 읽을 수 있는 범위표다.
- output.jsonl은 실제 모델 출력과 구조 단서, comparison.csv는 조건별 집계다. boundaries.csv는 경계별, documents.csv는 문서별 대조표다. review.csv에는 정답을 제외했다. regressions.csv는 개발 자료로 되돌린 경계의 반복 검사다.
- matched는 67과 동일한 수만 검수한다고 가정한 사후 분석이다. 이 행은 실제 대기열에 쓰지 않는다. raw는 후처리 전, prior는 67, candidate는 해당 단계다. lost는 정답→오답, fixed는 오답→정답이다. unmarked는 틀린 채 검수에서 빠진 수다.
- stage68b/engine.py와 policy.py가 최종 실험 경로다. 기존 자동 접수·등록 경로에 연결하지 않았다.

## Tesla T4 기록 검산

전달 ZIP을 푼 폴더에서 다음 명령으로 제출 기록의 지문, 가중치, 여섯 조건, 600개 지연시간의 중앙값과 p95, 집계표를 확인한다. Python 표준 라이브러리만 사용한다.

```bash
python3 -BS check_gpu67.py --models local/models67
```

새로 실행한 JSON을 비교할 때는 원본을 덮어쓰지 않고 같은 명령 뒤에 `--replay 새파일.json`을 붙인다. 이때 같은 프로토콜과 가중치를 검사하며 실행 시간이 이전과 일치할 필요는 없다. 가중치가 없는 Git 작업 트리에서는 `python3 -BS check_gpu67.py`로 저장 기록을 검산할 수 있다. GPU 실행은 지원자가 담당했고 Codex는 제출 파일과 노트북, 가중치, 집계표를 대조했다.
