# 119단계 검산과 실제 재실행

압축을 푼 credit119 폴더에서 실행한다. GitHub 배포나 GPU 설정은 필요하지 않다.

## 저장 기록 대조

Python 3.11 이상에서 패키지 설치 없이 실행할 수 있다. 아래 명령은 저장된 점수와 원문 범위로 표를 재계산하고 VLM 응답의 판정도 대조한다. 모델을 다시 실행하는 명령은 아래에 따로 있다.

```bash
python3 -BS -m stage119.verify
```

## Linux CPU 환경

Python 3.12와 한국어·영어 데이터가 있는 Tesseract 5 및 libtesseract를 사용했다. 언어 파일 위치는 환경에 맞춰 TESSDATA_PREFIX로 지정한다. setup은 새 환경에서 한 번만 실행한다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6 opencv-python-headless==5.1.0.95 requests
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
tesseract --list-langs
python -B -m stage119.verify --deep
python -B -m pytest tests -p no:cacheprovider -q
```

deep은 저장 특징에서 기존 모델과 회귀 보정 계수를 다시 계산한다. 픽셀 단위 재추론은 다음 명령으로 한다. 예제는 고정한 공개 PDF와 PyTorch 공식 MobileNetV3 Small 체크포인트를 처음 실행할 때 받아 SHA256을 확인한다. 발급처 URL이 바뀌면 다른 버전으로 대체하지 않는다. 출력 경로는 실행마다 새로 지정한다.

```bash
python -Bu -m stage119.inspect_pdf --example 10 --output local/wonju.json
python -Bu -m stage119.inspect_pdf --example 1 --output local/application.json
python -Bu -m stage119.inspect_pdf --pdf my.pdf --output local/my-check.json
```

원주시는 2쪽을 원문 근거로, 5·7쪽을 영상 모델과 종결 단서로 바꾼다. 세 건 모두 검수 대상이다. 아동권리보장원은 6쪽을 나누지 못한 사례다. old와 split은 각각 기존 제안과 후보의 경계다. 1은 시작, 0은 연결이다. before_flag와 flag는 검수 표시, priority는 개별 PDF의 20% 이내 순번, overflow는 후순위 대기다. 공고문이 포함된 실험 예제는 앞쪽의 안내문을 별도로 제공하며 임의 입력에는 제공하지 않는다.

## 50개 PDF 전체 실행

```bash
python -Bu -m stage119.run 119 local/cache/119 local local/repeat119 local/mobile.pt
python -BS -m stage119.audit 119 local/repeat119 --write
cmp local/repeat119/boundaries.csv records/119/final/boundaries.csv
cmp local/repeat119/documents.csv records/119/final/documents.csv
```

본문·영상 특징은 브라우저 화면을 재생하지 않고 PDF에서 다시 계산한다. OCR, 렌더링 및 런타임 차이로 값이 달라질 수 있다. 시간은 CSV 일치 검사에 포함하지 않는다.

## 학습과 보정

아래 학습은 여러 단계의 공개 PDF를 요청한다. 원본을 배포하지 않는다. 재사용 시 각 출처의 이용 조건을 확인한다. 학습 전용 경로와 배포 가중치를 분리했다. 두 번째 명령은 원래 체크포인트에서 만든 개발 신호로 보정 계수를 재계산한다.

```bash
python -Bu -m stage119.train local/cache local/mobile.pt local/fit119
python -B -c "from stage119.calibrate import fit; print(fit()['weights'])"
```

## VLM 실측

Transformers 4.57.6과 로컬 Qwen2.5-VL-3B-Instruct가 필요하다. MODEL은 승인받은 로컬 가중치 폴더를 가리킨다. 위 전체 실행으로 받은 공개 PDF를 쓴다.

```bash
export OMP_THREAD_LIMIT=4 OMP_NUM_THREADS=3 MKL_NUM_THREADS=3
python -Bu -m stage119.vision 119 "$MODEL" local/cache/119 local/pairs119.jsonl
python -BS -m stage119.vlm_score 119 local/pairs119.jsonl > local/vlm119.json
cmp local/vlm119.json records/119/vlm.json
```

VLM 원시 파일의 evidence 안에 방향별 A와 B의 점수, 첫 토큰, 입력 지문, 소요 시간이 있다. first, second, consensus, balanced는 원시 점수의 부호와 영점 기준을 시험한 진단용 값이다. 동점일 때 실제 최상위 토큰과 부호 기준은 다를 수 있다. 채점은 vlm_score가 실제 top과 보정 기준으로 다시 수행한다.
