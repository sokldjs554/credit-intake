# 76단계 검산과 실제 실행

## 저장 자료 검산

ZIP을 푼 후 Python 3.10 이상에서 실행한다. Windows는 CHECK-76.cmd도 가능하다.

```bash
cd ~/Downloads/credit76
python3 -BS check76.py
python3 -BS -m stage76.budget skew > waiting76.json
```

기록의 지문을 확인한 다음 판정과 통계를 재계산한다. 인터넷과 GPU는 필요 없다. OCR이나 모델은 실행하지 않는다. 검수 우선순위는 review_now, 대기는 waiting이다. 자동 등록은 꺼져 있다.

## 실제 PDF 추론

측정 환경은 Linux x86-64, Python 3.12, PyTorch 2.11 CPU, PyMuPDF 1.26.6, OpenCV 5.1, Tesseract 5.5.0이다. tesseract 실행 파일과 libtesseract 5, kor·eng 언어 데이터를 준비한다. 리눅스에서 언어 자료가 사용자 경로에 있으면 TESSDATA_PREFIX에 두 traineddata 파일이 들어 있는 폴더를 지정한다. 시스템 라이브러리를 찾지 못하면 기존 명령행 방식으로 동작하므로 속도 비교 시 backend를 확인한다. 다른 언어 모델에서는 판독이 달라질 수 있다. ZIP에는 분할 가중치가 있다. Git에서 재현할 때는 docs/replay65.md와 docs/replay67.md를 먼저 확인한다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6 opencv-python-headless==5.1.0.95
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -Bu -m stage76.replay
python -B -m pytest -p no:cacheprovider tests/test_stage76.py -q
```

최초 실행에서 공개 PDF를 내려받는다. 파일이나 렌더링 지문이 달라지면 중단한다. replay는 두 기존 오류와 남양주시 포기서 세 조건을 실제 판독한다. 0 → 1 review는 앞 문서에 붙인 쪽을 새 문서 시작으로 제안하고 확인을 요청한다는 의미다.

## 직접 쪽수 대조

```bash
python -B -m stage76.manual 4 original
```

local/packet76-4-original.pdf를 열어 먼저 각 문서의 길이를 적는다. 아래 1 2 2는 형식 예시이므로 본인의 쪽수로 바꾼다. 문서와 검산 기록의 지문을 대조한다. 기존 기록이 있으면 새 이름을 쓴다.

```bash
python -BS -m stage72.blind local/packet76-4-original.pdf counts76.json --lengths 1 2 2
python -B -m stage76.engine local/packet76-4-original.pdf > answer76.json 2> warnings76.log
python -BS -m stage72.blind local/packet76-4-original.pdf counts76.json --result answer76.json
```

answer76.json의 old와 guard는 이번 판독값에 75 규칙을 적용한 결과다. new는 76 제안이다. 실제 세 경로를 독립적으로 실행하는 명령은 아래에 있다. differences가 비어 있어도 marked의 경계는 사람의 검수가 필요하다.

## 전체 평가와 사후 진단

```bash
python -Bu -m stage76.bench local local/run76.jsonl
python -BS audit76.py local/run76.jsonl local/report76
python -B -m stage76.dev local > local/dev76.jsonl
python -B -m stage76.probe local > local/probe76.csv
```

새 실행에는 새 경로를 쓴다. bench는 11묶음 × 6조건 × 3경로를 실제 실행해 조건·묶음별 66행을 남긴다. 실행 시간과 지문은 환경에 따라 달라질 수 있다. audit76.py의 입력은 새 평가 실행 파일이며 개발 자료는 저장된 상태로 대조한다. dev는 과거 75의 개발 표본에서 번호 영역만 다시 읽는다. probe는 배포된 records/76/outside.csv에 기록된 우선 검수 밖 오답만 강제 판독한다. 진단값은 본평가에 반영하지 않는다. 전체 과거 영상 중복 검사에는 docs/replay73.md 마지막 절의 stage73.screen을 stage76.screen으로 변경하고 local/74 local/75 local/76을 끝에 추가한다.

### 표 읽는 법

- records/76/plan.json에 원본 URL·지문·쪽 범위가 있다. candidates.txt에는 제외 전 후보도 포함한다.
- comparison.csv에서 74는 이전 참조 경로, guard는 75, pool_only는 새 판독기와 75 규칙의 조합, new는 76이다. unmarked는 검수 표시 없는 오류다.
- budgets.csv의 p20에서 unmarked는 우선 확인할 12건 밖의 오답이다. 미표시 오류와 대기 중인 오류를 모두 포함한다. outside.csv와 silent.csv에서 해당 쪽을 확인할 수 있다.
- timing.csv에서 total_ms는 묶음별 처리 시간 합계, region_ms는 그중 번호 영역 처리 시간, model_p50_ms는 기존 분할 모델의 중앙값이다. region_calls는 영역 판독 횟수이며 프로세스 생성 횟수와 다르다.
