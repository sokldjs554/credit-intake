# 61단계 검산과 재현

## 저장된 판정 검산

압축을 풀어 check61.py가 보이는 폴더에서 Python 3.10 이상으로 실행한다. Windows에서는 CHECK-61.cmd를 열어도 된다.

```bash
python3 -B -S check61.py
```

네트워크와 GPU 사용 없이 기록의 SHA-256, 이전 판정, 고정 규칙 재적용, 반복 일치, 판정별 집계와 CSV를 대조한다. 원본 PDF의 OCR을 다시 수행하는 절차는 아래에 따로 적었다.

- records/61/plan.json에 원천 URL과 해시, 쪽 범위, 정답이 있다. 금액·고객 정보와 원본 PDF를 넣지 않았다.
- predictions.jsonl은 판정과 입력 특징, timing.jsonl은 실제 처리 시간이다. boundaries.csv의 right는 오른쪽 쪽 번호(첫 쪽 1), truth는 문서 시작 여부, review_after는 검수 표시, level은 검수 우선순위다. documents.csv의 1은 문서 범위 일치다. full은 61단계 규칙에 넓은 영역 OCR을 전부 적용한 비교다.
- variant는 dev(60단계 원본), dev_jpeg(60단계 이미지 일부), original(신규), repeat(반복), reordered(첫 문서 뒤로), jpeg(이미지 변환), jpeg_repeat(이미지 반복 일부)로 나뉜다. risk.csv의 silent는 검수 표시 없는 누락, silent_fp는 검수 표시 없는 과분할이다.

## 실제 CPU 재현

Linux, AMD EPYC 9V74, Python 3.12.14, PyTorch 2.11 CPU, PyMuPDF 1.26.6, Tesseract 5.5.0을 사용했다. 실행 환경에 Tesseract와 curl이 필요하다. 이전 공개 자료 캐시를 사용해 검증했다. 새 환경은 과거 단계부터 공개 자료를 받아야 하며, 발행처가 파일을 바꾸거나 내려받기를 막으면 지문 검사가 중단될 수 있다. 해당 경로에 임의 문서로 대체하지 않는다. Windows와 Mac에서 전체 학습은 검증하지 않았다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,56,57,571,58,59,60,61,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests -q
python -m stage61.screen local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55 local/56 local/57 local/571 local/58 local/59 local/60 local/61
python -m stage58.train local local/models58
cmp local/models58/m58.json records/58/m58.json
python -m stage61.bench local/ref22 local/ref25 local/weights local/past local/models58 local/60 local/61 local/out61
python audit61.py local/out61 --write
for file in boundaries.csv documents.csv risk.csv; do cmp "local/out61/$file" "records/61/$file"; done
```

기존 58단계 가중치가 있으면 학습 단계만 생략한다. 측정 시간은 장비와 실행마다 다르므로 timing.csv와 summary.json은 그대로 일치하지 않는다. 새 폴더를 지정해야 한다. 60단계 판정과 반복 결과가 달라지면 감사 코드가 중단된다. 이번 실행은 캐시한 과거 자료와 기존 재학습 모델을 사용했다. ZIP에는 실행에 관련된 코드와 검증 기록이 들어 있고 과거 학습 가중치나 고객 문서는 들어 있지 않다.

## 검수할 쪽만 출력

```bash
python3 -B -S -m stage60.review --input records/61/predictions.jsonl --variant original --level 3
python3 -B -S -m stage60.review --input records/61/predictions.jsonl --variant jpeg --level 3
```

60단계의 검수 목록 도구를 그대로 사용한다. 입력은 61단계 결과이며 정답표 없이 검수할 쪽 쌍을 표시한다. 직접 추론했다면 입력 파일을 local/out61/predictions.jsonl로 바꾼다.

## 직접 검산할 수 있는 세 곳

1. 개발 자료 dev 2번 묶음 13~14쪽은 별도 제공요구서가 시작한다. 분리 제안으로 바뀌었는지 확인한다.
2. dev 3번 묶음 1~2쪽은 청구서와 필수 동의서다. 분리를 취소하고 검수 대상으로 남겼는지 확인한다.
3. 새 원본 original 3번 묶음 10~11쪽은 별개의 청구서다. 기존 분리를 잘못 취소한 사실과 검수 표시가 모두 남아 있어야 한다.

원본은 records/61/plan.json 또는 records/60/plan.json의 sources에서 출처를 확인한다. 문서에 개인정보를 채우거나 외부로 보낼 필요가 없다.

## 한 묶음만 실제 추론

위의 환경 준비와 캐시 검증, 모델 준비를 마친 뒤 아래 명령을 쓴다. 처음 두 명령은 공개 보험 서류 3부로 13쪽 PDF와 이미지 변환본을 만든다. 마지막 두 명령은 OCR을 실제로 실행한다. 검수자용 쪽 번호와 분할 제안, 검수 등급, 이유를 출력하며 정답을 조회하지 않는다.

```bash
python -c "from stage59.data import packet;from audit61 import spec,Path;s=spec();Path('local/claims.pdf').write_bytes(packet(s,s['packets'][0],Path('local/61')))"
python -c "from stage53.marks import degraded;from pathlib import Path;Path('local/image.pdf').write_bytes(degraded(Path('local/claims.pdf').read_bytes(),6001)[0])"
python -m stage61.infer local/image.pdf --mode selective > local/selective.json
python -m stage61.infer local/image.pdf --mode full > local/full.json
```

첫 묶음 이미지의 선택 모드는 1쪽, 전체 모드는 13쪽에서 넓은 영역을 다시 읽는다. 결과의 right=2에서 split이 각각 1과 0인지 확인한다. 이 지점의 정답은 0이다. 모델을 매번 초기화하므로 이 두 명령의 전체 실행 시간은 보고서의 처리 시간과 다르다.
