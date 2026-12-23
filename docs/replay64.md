# 64단계 실행과 검산

## 저장 결과 확인 · 모델 설치 불필요

압축을 풀고 Mac 터미널에서 아래 두 줄을 실행한다. Python 3.10 이상이면 된다. Windows에서는 CHECK-64.cmd로 검산할 수 있다. 아래 명령은 네트워크와 GPU를 쓰지 않는다.

```bash
cd ~/Downloads/credit64
python3 -B -S check64.py
```

첫 줄은 ‘64단계 저장 기록 검산 통과’다. 원본의 legacy와 fusion 복원 28·32, 다쪽 5·2, 표시 없는 오류 0·6이 나온다. 교체 기준은 원본과 JPEG 모두 False가 정상이다. 파일 지문과 쌍의 정답, 원본 반복 일치, 별도 프로세스의 예측 일치, 검수 목록과 집계를 대조한다. 이 명령은 새 예측을 만들지 않는다.

```bash
python3 -B -S -m stage64.review --group original > queue64.csv
```

이 목록에는 검수가 필요한 22곳만 있다. 먼저 1번 묶음에서 7→8쪽의 제안이 0이고 최종 결정이 비었는지 확인한다. 놓친 곳은 records/64/boundaries.csv에서 group이 original, review가 0, truth와 fusion이 다른 행으로 찾는다. 1번 묶음 1→2쪽, 8→9쪽은 검수 목록에 없다.

## 1건 실제 추론 · Linux CPU

비공개 ZIP에는 이번 공개 서식으로 훈련한 결합 모델과 보정값이 local/models64에 있다. 공개 원본, 고객 정보, 과거 모델은 넣지 않았다. Git 체크아웃에는 가중치가 없으므로 아래 전체 재학습 절차가 필요하다. Python 3.12 Linux 기준이며 Tesseract 실행 파일과 kor·eng 언어팩이 필요하다. macOS와 Windows의 모델 실행은 미검증이다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
tesseract --list-langs
python -c "from audit64 import spec,Path;from stage59.data import packet;s=spec();Path('local/new.pdf').write_bytes(packet(s,s['packets'][0],Path('local/64')))"
python -m stage64.infer local/new.pdf > local/decision.json
```

첫 PDF 생성 명령은 군포시 공개 자료를 내려받아 지문을 확인한 뒤 지정된 쪽을 묶는다. 원문 주소가 바뀌면 중단된다. 모델은 이 PDF의 영상과 글자만 읽는다. 결과의 pages는 9, pairs는 8개다. review가 true이면 decision은 null이다. split은 1이 분리, 0이 연결을 뜻한다. automatic_registration은 항상 false다. 임의의 승인된 공개 PDF로 시험할 때는 마지막 명령의 local/new.pdf만 바꾼다. 암호 없는 1~20쪽, 25MiB 이하만 지원한다. 개인 정보가 있는 서류는 사용하지 않는다.

## 실제 CPU 재현

Linux, AMD EPYC 9V74, Python 3.12.14, PyTorch 2.11 CPU, PyMuPDF 1.26.6, Tesseract 5.5.0을 사용했다. 실행 환경에 Tesseract와 curl이 필요하다. 이전 공개 자료 캐시를 사용해 검증했다. 새 환경은 과거 단계부터 공개 자료를 받아야 하며, 발행처가 파일을 바꾸거나 내려받기를 막으면 지문 검사가 중단될 수 있다. 해당 경로에 임의 문서로 대체하지 않는다. Windows와 Mac에서 전체 학습은 검증하지 않았다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,56,57,571,58,59,60,61,62,62b,63,64,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests -q
python -m stage64.screen local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55 local/56 local/57 local/571 local/58 local/59 local/60 local/61 local/62 local/62b local/63 local/64
python -m stage58.train local local/models58
cmp local/models58/m58.json records/58/m58.json
```

위 명령은 전체 재현용 새 압축 해제 폴더에서 실행한다. 58 모델이 이미 있다면 해당 학습 명령을 생략하고 기록을 비교한다. 저장된 학습 특징이 없는 경로에서 시작한다.

```bash
python -m stage64.splits > local/splits.csv
cmp local/splits.csv records/64/splits.csv
python -m stage64.data local
python -m stage64.train local local/refit64
cmp local/refit64/training.json records/64/training.json
cmp local/refit64/pairs.jsonl records/64/pairs.jsonl
mkdir -p local/models64
cp local/refit64/*.pt local/refit64/training.json local/models64/
for engine in legacy fusion variants; do python -m stage64.bench local local/out64 "$engine" || break; done
python audit64.py local/out64 --write
for f in comparison.csv documents.csv boundaries.csv calibration.csv slices.csv review.csv; do cmp "local/out64/$f" "records/64/$f"; done
```

재학습 결과 비교가 다르면 복사를 진행하지 말고 환경과 원천 자료를 확인한다. 새 벤치마크에는 비어 있는 출력 폴더를 사용한다. 같은 입력으로 원본, 반복, 순서 변경, JPEG를 측정한다. 시간과 RSS는 실행마다 달라질 수 있다. 공개 PDF는 기존 로컬 캐시에서 확인했고 전체 URL의 재다운로드는 보장하지 않는다.

## 기록 읽는 법

- plan.json과 protocol.md는 평가 전 확정한 명세다. splits.csv는 출처 명세와 split 내 0부터 시작하는 쪽 위치를 연결한다. pairs.jsonl의 left와 right는 train의 0 기반 위치다. hard는 가중치가 붙은 연결 쌍이다.
- training.json은 손실·보정식·지문을 담는다. legacy.jsonl, fusion.jsonl, variants.jsonl은 각각 43회 추론 기록이다. 11번 단일 설명서에는 순서 변경이 없다. 반복과 변환본을 독립 표본으로 세지 않는다.
- comparison.csv는 조건별, slices.csv는 기관 및 제목 기준의 사후 분석이다. documents.csv에서 1은 범위 일치다. boundaries.csv의 right는 병합본의 1 기반 쪽 번호다. review.csv의 decision은 비워 뒀다. timing.csv의 시간 단위는 ms, summary.json의 RSS 단위는 KiB다.
- 64단계에는 자동화된 학습·평가 기록을 담았다. 과거 사용자가 직접 검산한 기록과 구분한다. 이 버전에서 개인 검산을 수행했다는 주장은 포함하지 않는다.
