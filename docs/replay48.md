# 재현과 파일 안내

ZIP을 풀고 audit48.py가 있는 credit48-50 폴더에서 시작한다. 사용자에게 필수 추가 작업은 없다. Linux CPU에서 실행했다. 원본 PDF, 고객 정보, 인증키, 가중치, 전체 OCR 문장은 배포하지 않는다. 정답과 후보는 공개 통계 숫자다.

## 1. 저장된 결과 검산

Python 3.12 표준 라이브러리만 필요하다. Windows의 py -3.12 또는 Mac의 python3도 쓸 수 있다. 이 명령은 재추론하지 않는다.

```sh
python audit48.py
```

- records/48/plan.json, protocol.md에 출처, SHA256, 문서 범위용 쪽수, 정답, 근거 좌표와 채점 방식을 고정했다. 추가 표본은 records/49/extra.json 및 extra.md에 있다. 표본 ID는 세트마다 다시 시작한다.
- records/48/ocr.jsonl 및 records/49/vlm.jsonl에서 masked가 false인 행이 기본 실험이다. records/49/stress.jsonl은 별도 연도의 저해상도 실험이다. packet은 1부터 시작한다. 좌표는 화면 방향으로 회전한 쪽의 왼쪽 위가 원점인 PDF 포인트다. start, end, page는 병합본 기준 1부터 시작한다.
- fields의 name, box, native, ocr, vlm, value, reason은 각각 행, 근거 위치, 문자층 후보, OCR, VLM 파싱값, 검수 후보, 판단 사유다. VLM 키가 없으면 호출하지 않았다. null은 숫자로 쓸 수 없는 응답이다. 가림 시험의 mask 집계는 대상 수·최종 기입·VLM 숫자 출력 순이다. 원시 생성 전문은 저장하지 않는다.
- records/48/controls.json은 기존 47.1과 이미지 삽입 사후 대조다. records/50/service.json은 36개 개별 시간과 복구 시험, stress-memory.json은 추가 실험의 프로세스 메모리다. audit48.py의 pdf_ms와 http_ms는 [중앙값, 최근접 순위 p95]다. summary.json은 기록을 다시 센 결과다.

## 2. 실제 PDF 재실행

아래는 Linux 셸 예시다. 실행 환경은 Python 3.12, PyMuPDF 1.26.6, Pillow 13.0.0, psutil 7.2.2, Tesseract 5.5.0이다. Tesseract 5 실행 파일과 eng 언어팩이 필요하다. 원 실험 eng.traineddata SHA256은 7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2다. 다른 버전에서는 OCR 출력이 달라질 수 있다. 새 PC에서 환경을 처음 설치하는 과정은 확인하지 않았다.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install PyMuPDF==1.26.6 Pillow==13.0.0 psutil==7.2.2 requests pytest
tesseract --list-langs
python -m pytest -q tests/test_intake48.py
mkdir -p local/pdfs local/run/{48,49,50}
python -m stage48.trial local/pdfs local/run/48/ocr.jsonl
python -m stage48.controls local/pdfs local/run/48/controls.json
python -m stage48.load local/pdfs local/run/50/service.json
python -m stage48.load local/pdfs local/run/50/repeat.json
```

최초에 미국 연준 공개 사이트에서 PDF를 내려받고 SHA256이 다르면 중단한다. 같은 파일이 캐시에 있으면 다시 내려받지 않는다. 서비스 실험은 127.0.0.1의 임시 포트와 일회성 SQLite 데이터베이스만 사용한다. 기존 출력 파일을 덮어쓰지 않으므로 재실행 때는 새 경로를 정한다. Git에 local 폴더를 넣지 않는다.

## 3. VLM 실제 실행

약 7.5GB의 가중치와 충분한 메모리가 필요하다. 별도 GPU는 사용하지 않았다. 네트워크가 필요한 작업은 모델과 공개 PDF를 받는 단계다. 모델은 로컬에서만 로드하며 두 가중치 파일의 지문을 검사한다. 원본 실험은 기존 환경과 로컬 모델을 썼다.

```sh
python -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install transformers==5.20.2
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-VL-3B-Instruct',revision='66285546d2b821cf421d4f5eb2576359d3770cd3',local_dir='local/qwen')"
unset OMP_THREAD_LIMIT
export OMP_NUM_THREADS=3 MKL_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1
python -m stage48.trial local/pdfs local/run/49/vlm.jsonl --model local/qwen
python -m stage48.stress local/pdfs local/run/49/stress.jsonl local/qwen
python audit48.py local/run
```

## 4. 답안 없이 한 묶음 직접 검수하기

첫 묶음을 만들고, 원문에서 시작 쪽과 세 금액을 먼저 적은 뒤 두 번째 명령을 실행한다. 검수 명령은 정답표를 읽지 않는다. 양식은 H.4.1, G.19만 지원한다. 원문 표의 단위와 기간을 먼저 확인한다. 결과의 page와 box가 실제 원문 위치와 맞는지도 대조한다.

```sh
python -c "from pathlib import Path; from stage48.packets import packets; Path('local/example.pdf').write_bytes(next(packets(Path('local/pdfs')))[1])"
python -m stage48.review local/example.pdf local/review.json
```

기본은 OCR이다. 다른 출력 경로를 지정하고 --mode select --model local/qwen을 붙이면 조건부 경로를 사용한다. CLI와 로컬 서비스에는 본문 문자층 누락을 사전 감지하는 추가 보류가 있다. 고정 표본의 기본 실험과 추가 실험은 이 사후 검사를 제외한 시간이다. 검수 후보는 자동 등록되지 않는다.
