# 73단계 실행 안내

## 저장된 결과 검산

ZIP을 풀고 credit73 폴더에서 실행한다. Python 3.10 이상이면 된다. Windows에서는 CHECK-73.cmd를 열어도 된다. 이 검산에는 GPU와 OCR 설치가 필요 없다.

```bash
cd ~/Downloads/credit73
python3 -BS check73.py
python3 -BS -m stage73.budget skew > waiting.json
```

check73은 입력 해시와 재판독 선택, 경계 판정, 표를 다시 확인한다. waiting.json에는 먼저 검수할 경계와 나머지 대기 목록이 있다. 검수 한도는 묶음 수가 아니라 인접 쪽 65쌍 중 13쌍이다. 실제 검수가 끝났다고 가정하지 않는다.

## 실제 PDF 재추론

검증한 환경은 Linux x86-64, Python 3.12, PyTorch CPU, Tesseract 5.5 계열, kor+eng다. Windows와 Mac은 이번에 실측하지 않았다. ZIP에는 기존 모델 가중치를 넣었다. Git 사본에서는 docs/replay65.md와 docs/replay67.md에 따라 준비한다. Tesseract 실행 파일과 한국어·영어 데이터가 필요하다. 처음 한 번은 공개 양식 사본을 내려받으므로 네트워크가 필요하며 파일 해시가 바뀌면 중단한다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6 opencv-python-headless==5.1.0.95
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -B -m stage73.replay
```

마지막 명령은 거창군 4조건, 청주시 기울임, 사하구 원본, 달서구 기울임을 공개 PDF부터 다시 처리한다. 0은 앞쪽에 연결, 1은 새 문서의 시작이다. 거창군의 4번째 경계가 1에서 0으로 바뀌는지 확인한다.

## 직접 한 묶음 검산하기

```bash
python -B -m stage73.manual 1 skew
```

local/packet73-1-skew.pdf를 열고 각 문서가 몇 쪽인지 적는다. 비용 항목이 내부 표인지 확인한다. 아래 숫자는 입력법 예시로, 본인이 적은 묶음 길이로 바꾼다. 입력 기록은 덮어쓰지 않는다.

```bash
python -BS -m stage72.blind local/packet73-1-skew.pdf counts.json --lengths 2 2 2
python -B -m stage73.engine local/packet73-1-skew.pdf > answer.json
python -BS -m stage72.blind local/packet73-1-skew.pdf counts.json --result answer.json
python -B -m stage72b.engine local/packet73-1-skew.pdf > before.json
```

두 JSON의 new.pairs가 각 방식의 최종 제안이다. answer.json에서 selected는 선별 판독 후 새 판정 규칙 적용 전이며 guard는 70단계다. routes와 calls는 72단계부터 추가된 제목 재판독의 사유와 호출 수를 나타낸다. 공통 경로의 기본 OCR과 이전 재시도는 여기에 포함하지 않는다. 원본과 결과에 고객 정보가 있으면 외부에 올리지 않는다.

## 전체 실행과 산출물

```bash
python -B -m stage73.bench local local/run73.jsonl
python -BS audit73.py local/run73.jsonl local/results73
python -B -m pytest tests/test_stage73.py -q
```

결과 파일은 새 이름을 사용한다. 실측 시간은 환경마다 달라진다. 모든 표의 guard는 72B, new는 73이다. comparison.csv의 unmarked는 실제 검수 미표시 오류다. budgets.csv의 p20에서 unmarked는 검수 한도 밖 오류다. rerank는 72B 판정에 새 순위만 적용하고 resplit은 새 판정에 기존 순위를 적용한다. selected_only는 선별 재판독만 바꾸고 rules_full은 전체 재판독에 새 판정과 순위를 적용한다. changes.csv와 outside.csv에서 반복을 제외한 변경 및 잔여 오류를 확인한다. dev 접두어는 개발용이다.

원본 URL·해시·정답은 records/73/plan.json, 입력 순서는 ranges.txt, 고정 기준은 protocol.md에 있다. 과거 중복 검사 전체를 재현하려면 docs/replay65.md의 stage65.screen을 stage73.screen으로 변경하고 local/66 local/66b local/67 local/68 local/68b local/69 local/70 local/71 local/71b local/71c local/72 local/72b local/73을 차례로 추가한다. 이번에는 과거 영상 서명 캐시도 이용했다.
