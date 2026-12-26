# 재현과 검산

압축을 푼 credit88 디렉터리에서 실행한다. 경량 검산에는 Python 3.11 이상만 필요하다. check88.py는 ZIP 내부 파일 지문과 저장된 원시 판정, 순위, 반복 실행, 집계표를 대조한다. desk는 저장된 판정으로 대기열을 출력한다.

```bash
python3 -BS check88.py
python3 -BS -m stage86c.desk skew
```

## Linux CPU에서 직접 판독

검증 환경은 Linux x86-64, Python 3.12, PyTorch 2.11 CPU, ONNX Runtime 1.23.2다. Tesseract 5의 한국어와 영어 언어 파일 및 libtesseract가 필요하다. TESSDATA_PREFIX는 해당 언어 파일 디렉터리다. 다른 OS, OCR 엔진과 글꼴 버전은 결과에 영향을 줄 수 있다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6 opencv-python-headless==5.1.0.95 requests
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -B -m stage86c.manual 86c 2 jpeg
```

local/forms-86c-2-jpeg.pdf를 먼저 열어 6쪽을 몇 쪽씩 묶을지 판단한다. 아래 첫 줄의 숫자는 예시다. 직접 적은 길이로 바꿔 실행한다. my88.json과 평가 출력 경로는 새 이름을 사용한다. 공개 원본이 변경되거나 제공이 중단되면 해시를 무시하지 않는다.

```bash
python -BS -m stage72.blind local/forms-86c-2-jpeg.pdf my88.json --lengths 2 2 2
python -B -m stage86c.engine local/forms-86c-2-jpeg.pdf --notice local/forms-86c-2-jpeg.notice.pdf > answer88.json
python -BS -m stage72.blind local/forms-86c-2-jpeg.pdf my88.json --result answer88.json
```

differences는 입력한 경계와 모델의 차이다. remaining이나 needs_review가 남으면 보류한다. guard는 82b, new는 86c 제안이다. notice가 없는 자료는 해당 인자를 생략한다.

## 최종 2기관 전체와 모의 접수

```bash
python -Bu -m stage86c.bench local local/run88.jsonl 86c
python -BS -m stage88.score local/run88.jsonl local/score88
python -B -m stage88.exercise > simulated88.json
python -B -m pytest tests -p no:cacheprovider -q
```

첫 명령이 공개 원본을 다운로드한 뒤 지문을 대조한다. 점수는 local/score88/total.csv에서 확인한다. 모의 접수는 임시 데이터베이스와 127.0.0.1만 쓴다. 외부 전산에 연결하는 옵션이 없다. simulated88.json의 raw와 proposals, raw_flags와 review_pages, faults의 rows를 비교한다. 실제 문서를 보내지 않는다.

## 학습, 내보내기, 단계별 비교

```bash
python -B -m stage84.train local/train88
python -B -m stage87.bench local/export88
python -B -m stage87.external > external88.json
python -B -m stage87.memory > memory88.json
```

학습은 저장된 특징을 사용한다. local/train88/network.json을 records/84/network.json과 대조한다. 내보내기는 동결 가중치를 사용한다. external은 배포물에 든 ONNX 두 모델을 원시 특징으로 다시 평가한다. memory는 Linux 전용이다.

```bash
mkdir -p local/reruns
python -Bu -m stage86c.bench local local/reruns/82b.jsonl 82b
python -Bu -m stage86c.bench local local/reruns/86.jsonl 86
python -Bu -m stage86c.bench local local/reruns/86b.jsonl 86b
python -BS -m stage88.replay local/reruns local/regression88
```

회귀 집계는 원래 82b의 원시 신호와 일치해야 한다. 이때 86c 독립 표본은 저장 결과를 사용한다. 독립 표본의 재실행은 앞의 stage88.score 명령으로 분리했다. 원본 PDF는 포함하지 않았다. 각 records 하위 단계의 plan.json에서 공개 출처, 쪽 번호, 파일 지문을 확인한다.

## Kaggle T4

records/87/gpu87.ipynb를 Import Notebook으로 가져와 GPU T4, Internet On, Run All을 선택한다. 별도 데이터셋은 필요하지 않다. 개발용 특징 485개와 ONNX FP32가 들어 있다. 모델 단독 PyTorch CUDA와 TensorRT FP16 허용 엔진을 측정한다. 모든 평가 경계에 대한 예측과 속도 측정용 배치 반복을 구분한다. TensorRT 설치나 빌드가 실패하면 trt_error를 확인한다. 지원자가 실행한 결과가 records/87/gpu87-result.json에 있다. 첫 명령으로 기록을 검산하고 두 번째 명령으로 지연시간 표를 다시 만든다. 새로 실행한 결과를 비교할 때는 첫 명령의 파일 경로를 교체한다.

```bash
python3 -BS check88.py records/87/gpu87-result.json
python3 -BS -m stage87.audit
```
