# 45~47.1 재현 방법

## 1. 저장 기록부터 검산하기

ZIP을 풀고 `audit_transfer.py`가 있는 폴더에서 실행한다. Windows는 `python` 대신 `py -3.12`를 사용해도 된다.

```sh
python audit_transfer.py
```

Python 표준 라이브러리만 쓴다. 정답과 판독 출력에서 수치를 다시 집계한다. 모델 실행은 아래를 따른다. 결과를 공유할 때 원본 문서나 인증 정보는 필요 없다. 이 ZIP에는 프로젝트의 관련 코드·테스트·고정 기록만 담았다.

## 2. CPU 환경 준비

실험 환경은 Linux x86-64, Python 3.12, torch 2.11.0+cpu, torchvision 0.26.0+cpu, PyMuPDF 1.26.6, Pillow 13.0.0, numpy 2.5.5, ONNX Runtime 1.23.2다. 아래 명령은 POSIX 셸 기준이다. 실험은 기존 캐시를 사용했다. 처음부터 패키지와 공개 원문을 내려받는 과정은 다른 PC에서 재검증하지 않았다. 버전과 원문이 달라지면 지문 오류에서 멈추며 다른 표본을 대신 쓰지 않는다.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
python -m pytest -q tests/test_transfer45.py
mkdir -p local/out local/tess
export PYTHONPATH="$PWD"
export PYTHONDONTWRITEBYTECODE=1
export TESSDATA_PREFIX="$PWD/local/tess"
curl -fL https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/kor.traineddata -o local/tess/kor.traineddata
curl -fL https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/eng.traineddata -o local/tess/eng.traineddata
tesseract --list-langs
```

시스템에 Tesseract 5가 있어야 한다. eng와 kor가 둘 다 표시되는지 확인한다. 원본 폴더를 Git에 추가하지 않는다. 새 실행에서는 출력 이름을 바꾼다. 기록 함수는 기존 파일 덮어쓰기를 거부한다.

## 3. 45단계 VLM 실제 추론

Qwen/Qwen2.5-VL-3B-Instruct의 지정 버전을 사용한다. 모델만 약 7.1 GiB이며 이 실험은 16 GiB 메모리에서 진행했다. 공개 실적 PDF를 내려받는 명령과 추론을 분리했다. 다운로드 전 각 배포처의 약관을 확인한다. 모델 사용 조건은 해당 버전의 모델 카드를 따른다. 다른 실행 환경에서 속도와 출력이 달라질 수 있다.

```sh
python -m pip install transformers==5.20.2
python -m stage45.download local
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-VL-3B-Instruct',revision='66285546d2b821cf421d4f5eb2576359d3770cd3',local_dir='local/qwen')"
unset OMP_THREAD_LIMIT
export OMP_NUM_THREADS=3 MKL_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
python -m stage45.reader --model local/qwen --group local/23 --bank local/25 --output local/out/vlm.jsonl
python -m stage45.evidence --model local/qwen --folder local/25 --output local/out/evidence.jsonl
python -m stage45.verify_replay --vlm local/out/vlm.jsonl
```

첫 실행은 42회, 후속은 14회 생성한다. 결과가 전부 느낌표나 빈 값이면 정상 완료로 해석하지 않는다. `OMP_THREAD_LIMIT=1`을 VLM 프로세스 전체에 설정한 실패 기록은 `records/45/thread-limit.jsonl`이다. OCR 하위 프로세스만 제한하는 정상 실행과 분리했다.

## 4. 46단계 이미지 경계 추론

기존 11단계 ONNX와 ResNet-18이 이미 있으면 해당 디렉터리를 아래 local/model 대신 사용한다. 최초 재구성은 기존 실험 입력이 담긴 10단계 노트북과 기록을 읽는다. 공개 참조 문서와 평가 원본은 없을 때만 내려받으며 파일 지문을 확인한다. 캐시와 실행 도중 임시 파일 공간을 확보해야 한다.

```sh
python -m tools.recheck_quant local/model
python -m stage46.diagnose local/22 local/25
python -m stage46.evaluate --c22 local/22 --c25 local/25 --model local/model --folder local/46 --output local/out/results.jsonl
python -m stage45.verify_replay --packets local/out/results.jsonl
```

`diagnose`는 22단계 과거 문서의 원인 분석으로, 출력은 `records/46/diagnostic.json`이다. `evaluate`는 별도 72부의 원순서와 순환, JPEG 35를 총 72묶음 실행한다. `verify_replay`는 저장 기록의 판정과 차이가 나는 수를 표시한다. 레이턴시는 비교하지 않는다.

## 5. 47단계와 추가 표본

```sh
python -m stage47.run --c22 local/22 --c25 local/25 --model local/model --folder local/47 --output local/out/manuals.jsonl
python -m stage47.revision local/47 local/out/extra.jsonl
```

첫 실험은 이미지와 문자층을 비교한다. 후속은 문자층만 사용한다. 원본 지문과 문서 순서는 각각 `records/47/manifest.json`, `records/47/extra.json`이다. 새 결과 파일에 대해 아래 명령을 실행하면 배포 기록을 변경하지 않고 재집계한다.

```sh
python -m stage45.recount local/out
```

## 6. 정답표가 없는 PDF 한 건

신뢰하는 공개 문서로 만든 20쪽 이하의 병합 PDF만 사용한다. 첫 명령은 이미지, 두 번째는 약관·상품설명서 문자층 전용이다. 파일은 직접 지정한다. 두 방법 모두 검수용이고 어떤 경우에도 전산에 등록하지 않는다.

```sh
python -m stage46.review example.pdf --model local/model --c22 local/22 --c25 local/25
python -m stage47.review example.pdf
```

`proposed_ranges`는 첫 쪽을 1로 세고 끝 쪽을 포함한다. `registration`은 항상 false다. 47.1의 `insufficient_text`는 임의로 페이지를 합치지 않고 문서 전체를 검수 대상으로 남겼다는 뜻이다. 이미지 경로의 참조 문서는 최초 실행 때 인터넷이 필요하며, 준비된 뒤에는 로컬에서 읽는다.
