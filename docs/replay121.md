# 121단계 실행 방법

압축을 풀고 credit121 폴더에서 실행한다. 경계 모델과 검수 정책은 CPU로 검증했다. 이번에 Kaggle에서 별도로 실행할 작업은 없다. 원본 PDF, 고객 자료, 외부의 대형 가중치와 인증 정보는 포함하지 않았다.

## 1. 설치 없이 기록 검산

Python 3.11 이상에서 실행한다. Windows에서는 python3 대신 python을 사용할 수 있다.

```bash
python3 -X utf8 -BS -m stage121.verify
```

저장 신호로 분할 모델과 검수 순번을 재계산하고 응답별 VLM 판정, CSV 두 개, 결과 JSON, 예제 7의 각 경계를 대조한다. 원본을 다시 처리하는 명령은 아래에 있다. 전체 관측 229곳에서 errors 53→41, silent 19→10, alerts 90→99와 마지막 줄 VLM and example replay verified를 확인한다.

## 2. 실제 PDF 처리

[Linux CPU 환경 구성](replay119.md)을 먼저 따른다. Python 3.12, PyTorch, Tesseract 5 한국어·영어, libtesseract가 필요하다. 언어 파일 폴더를 TESSDATA_PREFIX로 설정한다. 최초 실행 시 공식 체크포인트와 선택한 예제 PDF를 받아 지문을 확인한다. 출처 주소가 변경됐으면 임의로 다른 자료로 대체하지 않는다.

```bash
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -Bu -m stage121.inspect_pdf --example 7 --output local/check7.json
python -Bu -m stage121.inspect_pdf --example 3 --output local/check3.json
```

예제 7의 출력은 [저장 기록](../records/121/example7.json)과 대조한다. right 7에서 융자제외업종이 시작하며 alert121이 참이다. 예제 3에서는 right 9가 개인정보 동의서의 첫 쪽이다. decision121이 0이고 alert121까지 꺼진 오류를 확인한다. proposal이 기존 제안이고 decision121은 실험 제안이다. 0은 연결, 1은 시작이다. urgent121은 우선 검수, waiting121은 대기다. 재실행할 때는 새 파일명을 쓴다. 예제와 별개로 로컬 입력은 --example 7 대신 --pdf my.pdf를 쓴다. 공개 묶음의 부속 안내문과 평가용 조합은 임의 입력에 제공되지 않는다.

## 3. 분류기 재학습과 실제 재평가

동봉한 117~120의 이전 판독 신호를 재사용한다. 아래는 새 작업 폴더에서 공개 PDF를 다시 받아 기하 특징과 표지 정보를 재수집하고 121의 OCR·CNN·ViT를 실행한다. 파일을 덮어쓰지 않는다.

```bash
python -m pip install scikit-learn==1.8.0
mkdir -p local/run121
python -Bu -m stage121.layout local/cache local/run121
python -Bu -m stage121.notice local/cache local/run121
python -Bu -m stage121.train local/run121
cp records/121/threshold.json local/run121/
python -Bu -m stage121.collect local/cache/121 local local/run121/test local/mobile.pt local/deit.pt
python -BS -m stage121.audit local/run121 --write
diff -u records/121/test/result.json local/run121/test/result.json
```

원본 다운로드 없이 새 분류기만 학습하려면 layout과 notice 명령 대신 아래를 사용한다. 학습 뒤 forest.json을 대조한다. 환경이 다르면 부동소수점 차이로 파일이 달라질 수 있다.

```bash
cp records/121/layout*.jsonl records/121/notice*.jsonl local/run121/
```

## 4. 선택 사항인 Qwen 재추론

[120의 Qwen 환경](replay120.md)과 Transformers 4.57.6을 사용한다. MODEL에는 Qwen2.5-VL-3B-Instruct의 원본 체크포인트와 프로세서를 둔 로컬 폴더를 지정한다. 원본 가중치는 약 7.1GiB이고 실행 중 추가 메모리가 필요하다. 캐시에는 모델 중간값이 담기므로 공유하지 않는다.

```bash
mkdir -p local/run121
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OMP_THREAD_LIMIT=3
python -Bu -m stage121.capture "$MODEL" local/cache local/hidden121 0
python -Bu -m stage121.capture "$MODEL" local/cache local/hidden121 1
python -Bu -m stage121.vlm local/hidden121 "$MODEL" local/run121
```

local/run121/vlm.json에서 scores.fresh와 scores.all을 비교한다. 시간은 환경에 따라 달라진다. 두 번의 capture는 각각 짝수·홀수 쪽 시작 후보에 대해 선택지 양방향을 모두 실행한다. 모델 재학습 명령은 [120단계 기록](replay120.md)에 있다.
