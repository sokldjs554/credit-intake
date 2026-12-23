# 65단계 재현 방법

## 저장 기록 검산

Mac의 다운로드 폴더에 압축을 풀었다면 다음 두 줄을 실행한다. Python 3.10 이상이 필요하다. Windows에서는 CHECK-65.cmd를 실행한다. GPU나 모델 설치 없이 저장 기록을 대조한다.

```bash
cd ~/Downloads/credit65
python3 -B -S check65.py
```

검산 통과와 함께 원본 정확 복원 39→52부, 다쪽 7→16부, 다쪽 신청서 2→7부, 미표시 오류 6→5곳을 확인한다. 교체 기준 3개가 모두 False, 비용 2개가 True인 것이 현재 기록이다. 같은 명령으로 원본과 반복 실행의 일치, 독립 추론의 로짓, 제안과 집계, 지문을 대조한다.

```bash
python3 -B -S -m stage65.review --group original > queue65.csv
python3 -B -S -m stage65.paired > intervals65.csv
```

첫 파일은 정답이 없는 원본 검수 목록 7건이다. 1번 묶음 5→6쪽은 번호와 모델이 충돌해 decision이 비어 있다. 검수 목록 밖 오류는 records/65/boundaries.csv의 group=original, review=0, guarded와 truth가 다른 행이다. 묶음 3의 오른쪽 2·4·6·7쪽과 묶음 14의 4쪽을 확인한다. 둘째 파일은 기관별 대응 재표집의 사후 진단이다.

## 한 건 실제 추론

비공개 ZIP에 공개 서식으로 학습한 가중치를 포함했다. Git 브랜치만 사용하는 경우 아래 재학습이 먼저 필요하다. 원본 PDF는 넣지 않았다. Linux Python 3.12와 CPU에서 확인했다. Mac과 Windows의 실제 모델 실행은 미확인이다. 터미널은 압축 해제한 credit65 폴더에서 시작한다. Tesseract의 kor·eng 언어팩은 이미지 PDF에 필요하다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
python -c "from stage65.plan import spec,Path;from stage59.data import packet;s=spec();Path('local/demo.pdf').write_bytes(packet(s,s['packets'][3],Path('local/65')))"
python -m stage65.infer local/demo.pdf > local/decision.json
```

공개 PDF를 지문으로 확인한 뒤 전북대학교 창업지원단의 3쪽을 묶는다. 추론 전 PDF를 열어 신청서 범위와 동의서 시작을 먼저 적고, 결과의 pairs와 대조한다. 1→2쪽은 split 0(연결), 2→3쪽은 split 1(분리)이다. decision이 null이면 검수 대기다. p는 규칙 전 새 문서 확률이다. 모델 명령은 정답 파일을 입력받지 않는다. 암호가 없는 1~20쪽 PDF, 최대 25MiB까지 지원한다. 원본·인증키를 공유할 필요가 없다.

## 같은 입력으로 전체 비교

저장 모델이 있는 Linux ZIP에서 실행한다. Tesseract 5.5.0과 kor·eng tessdata_fast가 필요하다. 입력 경로에 파일이 없으면 공개 자료를 자동으로 내려받는다. 원천이 바뀌면 지문 검사에서 중단한다. 측정마다 새 출력 폴더를 사용한다.

```bash
set -e
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
tesseract --list-langs
for mode in fusion sequence controls; do python -Bu -m stage65.bench local local/out65 "$mode"; done
python -BS audit65.py local/out65 --write > local/summary65.json
for file in boundaries.csv documents.csv comparison.csv slices.csv calibration.csv review.csv; do cmp "local/out65/$file" "records/65/$file"; done
```

실행 시간과 메모리는 환경에 따라 변한다. 각 .jsonl은 원본 16건, 반복 16건, 순서 변경 15건, JPEG 16건이다. 16번 장문은 순서 변경에서 제외했다. 합산 문서 수로 해석하지 않는다. 기준 모델은 fusion, 신규 주 후보는 guarded, 규칙 적용 전 모델은 sequence다. controls는 별도 추론으로 순서 모델을 재검증하고 대조 모델을 측정한다.

## 원천부터 재학습

아래는 별도 폴더에서 과거 자료까지 준비하는 절차다. 전체 URL을 빈 캐시에서 다시 내려받는 과정은 검증하지 않았다. 이번에는 종전 원본과 특징 캐시를 재사용했고 과거 영상 서명 1,963쪽에서 출발해 새 범위까지 2,074쪽을 확인했다. 64단계 재학습이 필요한 경우에만 아래의 refit64 명령을 포함한다.

Linux, AMD EPYC 9V74, Python 3.12.14, PyTorch 2.11 CPU, PyMuPDF 1.26.6, Tesseract 5.5.0을 사용했다. 실행 환경에 Tesseract와 curl이 필요하다. 이전 공개 자료 캐시를 사용해 검증했다. 새 환경은 과거 단계부터 공개 자료를 받아야 하며, 발행처가 파일을 바꾸거나 내려받기를 막으면 지문 검사가 중단될 수 있다. 해당 경로에 임의 문서로 대체하지 않는다. Windows와 Mac에서 전체 학습은 검증하지 않았다.

```bash
set -e
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,56,57,571,58,59,60,61,62,62b,63,64,65,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests -q
python -m stage65.screen local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55 local/56 local/57 local/571 local/58 local/59 local/60 local/61 local/62 local/62b local/63 local/64 local/65
python -m stage64.data local
python -m stage64.train local local/refit64
cmp local/refit64/training.json records/64/training.json
mkdir -p local/models64
cp local/refit64/*.pt local/refit64/training.json local/models64/
python -m stage65.data local
python -m stage65.train local local/refit65
cmp local/refit65/training.json records/65/training.json
mkdir -p local/models65
cp local/refit65/*.pt local/refit65/training.json local/models65/
```

비교가 일치해야 새 가중치로 전체 비교를 진행한다. 동일 환경과 난수 초기값에서 두 번 학습한 결과를 확인했다. 이전 단계의 개인 검산과 별개로 이번 실험은 자동화 실행 기록이다.
