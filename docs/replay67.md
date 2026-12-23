# 67단계 검산과 재실행

## 저장 결과부터 확인

압축을 푼 후 Python 3.10 이상에서 실행한다. Windows는 CHECK-67.cmd를 실행한다. 네트워크와 GPU 없이 집계와 지문을 검산한다.

```bash
cd ~/Downloads/credit67
python3 -B -S check67.py
python3 -B -S -m stage67.review > queue67.csv
```

original candidate 복원 92, 다쪽 신청서 20, 미표시 10, 검수 28이 기준이다. queue67.csv에는 정답이 없는 검수 대상만 있다. 미표시 오류는 records/67/boundaries.csv에서 review=0이고 truth와 candidate가 다른 행이다. 단독 문서와 반복은 group으로 구분한다. 정답과 정책을 보고 새 문서 성능을 추정하지 않는다.

## 선택 사항 · Kaggle GPU 모델 시간

gpu67.ipynb를 Kaggle Notebook의 Import Notebook에서 불러오고 GPU T4를 선택해 Run All을 실행한다. 첫 번째 GPU만 사용한다. 데이터셋을 연결하거나 패키지를 설치하지 않는다. 가중치는 노트북 안에 들어 있고 로드 전에 지문을 검사한다.

완료 시 /kaggle/working/gpu67-result.json 파일이 생성된다. device=cuda, GPU 이름, rows 6개, 각 ms 100개, CPU와의 최대 출력 차이 0.01 이하를 확인한다. 전송할 경우 이 JSON 하나만 필요하다. 측정에는 3·8·14쪽 모양의 합성 입력을 쓰며, 모델 2개를 동시에 올려 둔 상태에서 하나와 둘의 순차 실행을 비교한다. PDF 처리 시간이나 실제 문서 정확도를 측정하지 않는다. 초기 CPU 동작 확인 후 지원자가 Tesla T4로 직접 실행했다.

## 실제 공개 PDF 한 건

아래는 Linux CPU, Python 3.12.14, PyTorch 2.11.0, PyMuPDF 1.26.6, ONNX Runtime 1.23.2 기준이다. 캐시가 없으면 최초 실행에서 공개 PDF를 받는다. 발행처가 원본을 변경하면 지문 검사에서 중단된다. Mac과 Windows의 모델 실행 환경은 확인하지 않았다. Git만 사용할 경우 65단계 모델과 67단계 재학습이 먼저 필요하다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -c "from stage67.plan import spec,Path;from stage59.data import packet;s=spec();Path('local/demo.pdf').write_bytes(packet(s,s['packets'][0],Path('local/67')))"
python -B -m stage67.infer local/demo.pdf > local/result67.json
```

PDF를 먼저 보고 문서별 시작 쪽을 기록한 후 결과의 prior와 candidate를 비교한다. split=1은 새 문서, 0은 연결 제안이다. decision=null은 검수 대기다. retry_pages는 상단 OCR을 추가 실행한 쪽 번호다. 단일 PDF는 최대 20쪽·25 MiB다. 실제 고객 문서를 전달하지 않는다.

## 전체 실험

이전 ZIP과 동일하게 Tesseract 5.5.0과 kor+eng 언어팩, curl이 필요하다. 과거 캐시를 사용했으며 모든 원천 URL의 신규 다운로드는 다시 검증하지 않았다. 데이터 수집 시간과 모델 설치는 아래 지연시간에 포함하지 않는다.

```bash
set -e
mkdir -p local/tess
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
trial=$(mktemp -d local/attempt.XXXXXX)
for m in prior new; do python -Bu -m stage67.bench local "$trial" "$m"; done
for m in focus fp32 int8; do python -B -m stage67.memory local/models67 "$m"; done > "$trial/memory.jsonl"
python -B -m stage67.controls local "$trial/controls.jsonl"
python -BS audit67.py "$trial" --write > "$trial/report.json"
echo "$trial"
```

baseline과 candidate의 PDF 원본·재실행·순서 변경·JPEG·저해상도·기울임 결과는 prior.jsonl, new.jsonl에 기록된다. controls.jsonl은 원본과 순서 변경 입력의 보조 실험이다. comparison.csv, models.csv, timing.csv, paired.csv와 summary.json을 비교한다. Linux 프로세스별 최고 RSS는 memory.jsonl에 KiB 단위로 기록된다.

## 학습부터 재현

docs/replay65.md의 과거 캐시 준비와 stage64.data, stage65.data 단계로 features64와 features65를 만든다. 과거 전체 페이지 중복 검사 명령은 같은 문서의 stage65.screen을 stage67.screen으로 바꾸고 뒤에 local/66 local/66b local/67을 붙인다. 이번에는 누적 서명 캐시를 사용해 1,875쪽 이후 자료를 재검사했다.

```bash
python -Bu -m stage67.data local
python -Bu -m stage67.train local "$trial/refit"
cmp "$trial/refit/training.json" records/67/training.json
python -B -m stage67.export "$trial/refit"
python -B -m stage67.dev local "$trial/dev.jsonl"
python -B -c "from stage67.calibrate import tune,R,json;from audit60 import rows;from pathlib import Path;import sys;assert tune(rows(Path(sys.argv[1])))==json.loads((R/'policy.json').read_bytes())" "$trial/dev.jsonl"
python -B -m pytest tests/test_stage67.py -q
```

재학습 비교는 모델 파라미터 지문과 epoch별 손실을 사용한다. 위 실제 추론과 dev 명령은 local/models67에 있는 모델을 사용한다. 새 가중치를 쓰려면 검산 후 별도 복사본에서 해당 폴더를 refit 결과로 교체한다. 67단계 검수 정책과 평가 범위의 고정 커밋은 2b20c9e다.

## Tesla T4 기록 검산

전달 ZIP을 푼 폴더에서 다음 명령으로 제출 기록의 지문, 가중치, 여섯 조건, 600개 지연시간의 중앙값과 p95, 집계표를 확인한다. Python 표준 라이브러리만 사용한다.

```bash
python3 -BS check_gpu67.py --models local/models67
```

새로 실행한 JSON을 비교할 때는 원본을 덮어쓰지 않고 같은 명령 뒤에 `--replay 새파일.json`을 붙인다. 이때 같은 프로토콜과 가중치를 검사하며 실행 시간이 이전과 일치할 필요는 없다. 가중치가 없는 Git 작업 트리에서는 `python3 -BS check_gpu67.py`로 저장 기록을 검산할 수 있다. GPU 실행은 지원자가 담당했고 Codex는 제출 파일과 노트북, 가중치, 집계표를 대조했다.
