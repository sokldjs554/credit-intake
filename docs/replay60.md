# 60단계 검산과 재현

## 저장된 판정 검산

압축을 풀어 check60.py가 보이는 폴더에서 Python 3.10 이상으로 실행한다. Windows에서는 CHECK-60.cmd를 열어도 된다.

```bash
python3 -B -S check60.py
```

네트워크와 GPU 사용 없이 기록의 SHA-256, 이전 판정, 고정 규칙 재적용, 반복 일치, 판정별 집계와 CSV를 대조한다. 원본 PDF의 OCR을 다시 수행하는 절차는 아래에 따로 적었다.

- records/60/plan.json에 원천 URL과 해시, 쪽 범위, 정답이 있다. 금액·고객 정보와 원본 PDF를 넣지 않았다.
- predictions.jsonl은 판정과 입력 특징, timing.jsonl은 실제 처리 시간이다. boundaries.csv의 right는 오른쪽 쪽 번호(첫 쪽 1), truth는 문서 시작 여부, review_after는 검수 표시, level은 검수 우선순위다. documents.csv의 1은 문서 범위 일치다. no_read는 60단계의 넓은 영역 OCR만 끈 비교다.
- variant는 reg(58단계), dev(59단계), original(신규), repeat(반복), reordered(첫 문서 뒤로), jpeg(이미지 변환)로 나뉜다. risk.csv의 silent는 검수 표시 없는 누락, silent_fp는 검수 표시 없는 과분할이다.

## 실제 CPU 재현

Linux, AMD EPYC 9V74, Python 3.12.14, PyTorch 2.11 CPU, PyMuPDF 1.26.6, Tesseract 5.5.0을 사용했다. 실행 환경에 Tesseract와 curl이 필요하다. 이전 공개 자료 캐시를 사용해 검증했다. 새 환경은 과거 단계부터 공개 자료를 받아야 하며, 발행처가 파일을 바꾸거나 내려받기를 막으면 지문 검사가 중단될 수 있다. 해당 경로에 임의 문서로 대체하지 않는다. Windows와 Mac에서 전체 학습은 검증하지 않았다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,56,57,571,58,59,60,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests -q
python -m stage60.screen local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55 local/56 local/57 local/571 local/58 local/59 local/60
python -m stage58.train local local/models58
cmp local/models58/m58.json records/58/m58.json
python -m stage60.bench local/ref22 local/ref25 local/weights local/past local/models58 local/58 local/59 local/60 local/out60
python audit60.py local/out60 --write
for file in boundaries.csv documents.csv risk.csv; do cmp "local/out60/$file" "records/60/$file"; done
```

기존 58단계 가중치가 있으면 학습 단계만 생략한다. 측정 시간은 장비와 실행마다 다르므로 timing.csv와 summary.json은 그대로 일치하지 않는다. 새 폴더를 지정해야 한다. 59단계 판정과 반복 결과가 달라지면 감사 코드가 중단된다. 이번 실행은 캐시한 과거 자료와 기존 재학습 모델을 사용했다. ZIP에는 실행에 관련된 코드와 검증 기록이 들어 있고 과거 학습 가중치나 고객 문서는 들어 있지 않다.

## 검수할 쪽만 출력

```bash
python3 -B -S -m stage60.review --variant original --level 3
python3 -B -S -m stage60.review --variant original --level 2
```

저장 판정에서 검수 후보를 우선순위 순으로 출력한다. 정답은 읽지 않는다. 두 번째 명령은 첫 번째 목록에 2번 묶음 13~14쪽을 추가한다. 직접 추론한 결과를 확인하려면 `--input local/out60/predictions.jsonl`을 덧붙인다. 묶음 번호와 쪽 번호는 각각 1부터 시작한다.
