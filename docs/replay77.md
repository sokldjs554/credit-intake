# 77단계 검산과 실제 실행

## 저장 자료 검산

ZIP을 푼 후 Python 3.10 이상에서 실행한다. Windows는 CHECK-77.cmd도 가능하다.

```bash
cd ~/Downloads/credit77
python3 -BS check77.py
python3 -BS -m stage77.budget skew > waiting77.json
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
python -Bu -m stage77.replay
python -B -m pytest -p no:cacheprovider tests/test_stage77.py -q
```

최초 실행에서 공개 PDF를 내려받는다. 파일이나 렌더링 지문이 달라지면 중단한다. replay는 부산디자인진흥원 JPEG에서 0 → 1, 천안시 원본·재배열·JPEG·축소에서 1 → 0을 확인한다. 1은 새 문서 시작이다. 결과에 review가 표시돼야 한다.

## 직접 쪽수 대조

```bash
python -B -m stage77.manual 4 original
```

local/packet77-4-original.pdf를 열어 먼저 각 문서의 길이를 적는다. 아래 4 5 4는 형식 예시이므로 본인의 쪽수로 바꾼다. 문서와 검산 기록의 지문을 대조한다. 기존 기록이 있으면 새 이름을 쓴다.

```bash
python -BS -m stage72.blind local/packet77-4-original.pdf counts77.json --lengths 4 5 4
python -B -m stage77.engine local/packet77-4-original.pdf > answer77.json 2> warnings77.log
python -BS -m stage72.blind local/packet77-4-original.pdf counts77.json --result answer77.json
```

answer77.json의 old와 guard는 76단계 결과다. new는 77 제안이다. 실제 두 경로를 독립적으로 실행하는 명령은 아래에 있다. differences가 비어 있어도 marked의 경계는 사람의 검수가 필요하다.

## 전체 평가와 사후 진단

```bash
python -Bu -m stage77.bench local local/run77.jsonl
python -BS audit77.py local/run77.jsonl local/report77
python -B -m stage77.dev local > local/dev77.jsonl
```

새 실행에는 새 경로를 쓴다. bench는 13묶음 × 6조건 × 2경로를 독립 실행해 78행을 남긴다. 기존 검산 파일과 실행 시간은 달라진다. audit77은 새 추론 결과와 저장된 개발 사례를 함께 채점한다. dev는 76단계 결과에 추가 판독만 실행한다. 중복 확인은 docs/replay73.md 마지막 절의 stage73.screen을 stage77.screen으로 변경하고 local/74 local/75 local/76 local/77을 차례로 추가한다.

### 표 읽는 법

- records/77/plan.json에 발행처별 출처 URL·지문·쪽 구간이 있다. 지문이 달라지면 파일을 대체하지 않는다.
- comparison.csv에서 guard는 76, new는 77이다. unmarked는 검수 표시가 없는 오답이다. dev_ 접두어는 이전 11곳의 개발 자료다.
- budgets.csv의 p20에서 unmarked는 우선 검수 13건 밖의 오답이다. 표시 없는 오류와 대기 중인 오류를 포함한다. rank_only는 분할과 표시를 고정하고 순위만 조정한다. alerts_rank는 분할만 고정한다. split_only는 기존 점수에 새 제안과 검수 표시를 쓴다. rerank는 76 예측을 77의 최종 검수 목록으로 평가하는 별도 진단이다.
- boundaries.csv에서 baseline_rank, rank_only, new_rank는 각각 기존, 순위만 조정, 최종 검수 순번이다. 비어 있으면 표시가 없다. routes.csv에서 재판독 여부·근거를, outside.csv에서 한도 밖 오류를 확인한다.
- timing.csv의 total_ms는 묶음 처리 시간의 합계다. model_p50_ms는 분할 모델 중앙값, context_ms는 추가 판독과 순위 처리 시간, context_calls는 추가 OCR 횟수다.
- priority.csv의 inside는 검수 한도 안에 있는 오류 수, waiting은 검수 대기 오류 수다. unflagged는 미표시 오류다. last_error_rank는 표시된 마지막 오류의 순번으로, 미표시가 하나라도 있으면 빈칸이다.
- `python -B -m stage77.probe local > local/probe77.csv`는 저장된 outside.csv의 오류에만 두 영역의 OCR을 강제 실행한다. 원문이나 개인정보는 저장하지 않는다. line_title과 block_title은 제목 표현식 일치 여부이며 실제 분할 정확도가 아니다. 진단에는 오답 위치를 사용하므로 본평가와 분리한다.
