# 실행과 직접 검산

압축을 푼 credit82 폴더에서 시작한다. Windows에서는 python3 대신 설치된 python을 사용한다. 저장된 판정과 원본 반복, 보고서 지문, 검수 순위 계산은 Python 3.11 이상만 필요하다.

```bash
python3 -BS check82.py
python3 -BS -m stage82b.desk reordered > queue.json
```

queue.json의 review_now는 지금 검수할 7개, waiting은 나머지 표시 15개다. 첫 항목의 packet 3, right 12, proposal 0은 세 번째 묶음의 11쪽과 12쪽을 연결하자는 제안이다. decision이 null이면 검수가 끝나지 않은 상태다. 위 두 명령은 원본을 다시 읽지 않는다.

## CPU에서 실제 PDF 다시 읽기

Linux x86-64, Python 3.12, PyTorch CPU, Tesseract 5.5 및 kor와 eng 언어 자료를 사용했다. tesseract 명령과 libtesseract 5를 설치한다. 환경변수 TESSDATA_PREFIX는 두 언어 자료가 있는 디렉터리다. 라이브러리가 없으면 명령행 경로가 사용돼 시간이 달라진다. 아래 패키지 버전은 리눅스 기준이다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6 opencv-python-headless==5.1.0.95 requests
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -B -m stage82.manual 82b 2 skew
```

공개 파일은 원문 출처에서 처음 한 번 다운로드하고 지문을 확인한다. 공개 출처가 파일을 바꾸거나 제공을 중단하면 다른 파일을 임의로 대체하지 않는다. 파일명이 같아도 기존 내용이 다르면 덮어쓰지 않는다. 실제 추론에는 ZIP에 든 기존 모델과 한국어 및 영어 Tesseract를 사용한다.

local/forms-82b-2-skew.pdf를 열어 몇 쪽씩 묶을지 먼저 적는다. 아래 길이는 17쪽을 나누는 입력 예시다. 본인 판단으로 바꿀 수 있다. 출력 파일은 새 이름을 사용한다.

```bash
python -BS -m stage72.blind local/forms-82b-2-skew.pdf my82.json --lengths 1 2 3 1 1 1 1 2 1 1 1 2
python -B -m stage82b.engine local/forms-82b-2-skew.pdf --notice local/forms-82b-2-skew.notice.pdf > answer.json 2> warnings.log
python -BS -m stage72.blind local/forms-82b-2-skew.pdf my82.json --result answer.json
```

answer.json의 guard는 82, new는 82b다. right 17에서 기존 split 1이 0으로 바뀌고 reread에 consent_subsection이 남는지 본다. 공고는 같은 자료의 앞쪽 원문이다. 무관한 공고를 연결하지 않는다.

## 실패 사례 다시 읽기

```bash
python -B -m stage82.manual 82b 3 reordered
python -B -m stage82b.engine local/forms-82b-3-reordered.pdf --notice local/forms-82b-3-reordered.notice.pdf > error.json
```

마지막 12쪽은 별도 제출 목록이므로 정답은 분리다. 제안은 연결이며 review가 켜져 있다. 앞에서 만든 queue.json과 비교한다.

## 전체 표와 원시 기록 재현

아래 명령은 네트워크와 CPU를 사용한다. 새 출력 경로가 필요하다. 실행 시간은 하드웨어와 OCR 환경에 따라 달라진다. 모델과 OCR을 다시 실행하므로 저장 출력 검산보다 오래 걸린다.

```bash
python -Bu -m stage82.bench local local/run82.jsonl 82
python -BS audit82.py 82 local/run82.jsonl local/result82
python -Bu -m stage82.bench local local/run82b.jsonl 82b
python -BS audit82b.py local/run82b.jsonl local/result82b
python -BS -m stage82b.desk skew --input local/run82b.jsonl > live-queue.json
python -B -m pytest tests -q
```

개발 회귀는 기존 8기관의 저장된 82 신호와 새로 읽은 PDF 상단을 조합한다. 이 결과를 독립 시험과 분리한다.

```bash
python -Bu -m stage82b.dev local local/crops.jsonl
python -BS audit82b.py local/crops.jsonl local/crops-report --dev
```

기존 81b, 81c 회귀는 stage82.bench의 마지막 인자와 audit82.py의 첫 인자를 각각 81b, 81c로 교체하고 새 파일명을 지정한다. 검증 환경에서 일부 PDF의 내부 문법 경고가 있었으며 채점 대상의 원본 지문과 렌더링 픽셀 일치를 확인했다.
