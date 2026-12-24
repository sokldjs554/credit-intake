# 75단계 재현

## 설치 없이 저장 결과 검산

ZIP을 풀고 Python 3.10 이상으로 실행한다. Windows는 CHECK-75.cmd를 실행할 수 있다.

```bash
cd ~/Downloads/credit75
python3 -BS check75.py
python3 -BS -m stage75.budget skew > waiting75.json
```

repeat, regression, scan_gain은 true이고 scan_time_ratio는 1.25036, eligible과 automatic_registration은 false다. waiting75.json에서 우선 검수 10건, 대기 19건을 확인한다. 저장된 원시 판정과 입력 지문으로 표를 다시 만든다. OCR은 실행하지 않는다.

records/75에서 comparison.csv의 guard는 74, new는 75, risk_only는 검수 순위만, label_only는 번호 영역만 바꾼 결과다. comparison의 unmarked는 표시 없는 오답이다. budgets.csv의 p20에서 unmarked는 상위 10건 밖의 오답이다. numbers.csv의 empty는 읽은 번호가 없는 경우다. regions.csv의 box는 보정 영상 픽셀 기준 x, y, 폭, 높이다.

## 실제 추론과 훈련

실측은 Linux x86-64, Python 3.12, PyTorch 2.11 CPU, 시스템 Tesseract 5.5.0과 kor, eng 언어 파일을 사용했다. Tesseract는 별도 설치가 필요하다. ZIP은 실행 가중치를 포함한다. Git 사본에서는 docs/replay65.md, docs/replay67.md의 가중치도 준비한다. 원본은 최초 실행 시 발행처 또는 공개 사본에서 가져온다. 원본 지문 또는 렌더링이 달라지면 멈춘다. OCR 언어 파일과 환경에 따라 결과가 달라질 수 있다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6 opencv-python-headless==5.1.0.95
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -B -m stage75.train local/refit75
python -B -m stage75.replay
python -B -m pytest -p no:cacheprovider tests/test_stage75.py -q
```

재학습 결과는 local/refit75에 따로 생긴다. 추론은 records/75/model.json을 사용한다. replay는 개발용 예술경영지원센터 11쪽과 한국인터넷진흥원 5쪽을 기울임·축소 조건에서 실제로 다시 읽고 저장 판정과 대조한다. 0 → 1은 앞 문서에 붙였던 쪽을 독립 시작으로 제안했다는 뜻이다.

## 직접 검산할 때

```bash
python -B -m stage75.manual 1 skew
```

local/packet75-1-skew.pdf를 열어 본인이 판단한 문서별 쪽수를 순서대로 적는다. 아래 2 2 2는 입력 형식 예시이므로 직접 적은 값으로 바꾼다. 기존 기록을 보존하려면 새 경로를 쓴다.

```bash
python -BS -m stage72.blind local/packet75-1-skew.pdf counts75.json --lengths 2 2 2
python -B -m stage75.engine local/packet75-1-skew.pdf > answer75.json
python -BS -m stage72.blind local/packet75-1-skew.pdf counts75.json --result answer75.json
```

answer75.json의 old와 new는 74·75의 제안, risk는 검수 점수, regions는 추가 판독 위치와 번호다. differences가 비어도 검수 대상은 남을 수 있다.

## 신규 14곳 전체 실행

```bash
python -B -m stage75.bench local local/run75.jsonl
python -BS audit75.py local/run75.jsonl local/report75
python -B -m stage75.dev local > local/dev75.jsonl
```

각 실행에 새 경로를 지정한다. 두 경로를 번갈아 실행한 84행은 records/75/output.jsonl과 비교한다. 처리 시간은 다시 측정되므로 교체 적합 판정도 달라질 수 있다. 마지막 명령은 개발용 74의 번호 영역만 재판독한다. 과거 영상 중복 검사 전체는 docs/replay73.md 마지막 절에서 stage73.screen을 stage75.screen으로 바꾸고 local/74 local/75를 끝에 추가한다.
