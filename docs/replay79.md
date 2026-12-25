# 79단계 검산과 실제 실행

## 저장 자료 검산

ZIP을 푼 후 Python 3.10 이상에서 실행한다. Windows는 CHECK-79.cmd도 가능하다.

```bash
cd ~/Downloads/credit79
python3 -BS check79.py
python3 -BS -m stage79.budget skew > waiting79.json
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
python -Bu -m stage79.replay
python -B -m pytest -p no:cacheprovider tests/test_stage79.py -q
```

최초 실행에서 공개 PDF를 내려받는다. 파일이나 렌더링 지문이 달라지면 중단한다. replay는 78단계 자기소개서와 학업계획서의 원본을 받아 JPEG·축소·기울임 총 4건의 변경과 검수 표시를 대조한다.

## 직접 쪽수 대조

```bash
python -B -m stage79.manual 4 original
```

local/packet79-4-original.pdf를 열어 먼저 각 문서의 길이를 적는다. 아래 1 2 1 2는 형식 예시이므로 본인의 쪽수로 바꾼다. 문서와 검산 기록의 지문을 대조한다. 기존 기록이 있으면 새 이름을 쓴다.

```bash
python -BS -m stage72.blind local/packet79-4-original.pdf counts79.json --lengths 1 2 1 2
python -B -m stage79.engine local/packet79-4-original.pdf > answer79.json 2> warnings79.log
python -BS -m stage72.blind local/packet79-4-original.pdf counts79.json --result answer79.json
```

answer79.json의 old와 guard는 78단계 결과다. new는 79 제안이다. 두 경로는 OCR과 기존 분할 결과를 공유한다. differences가 비어 있어도 marked의 경계는 사람의 검수가 필요하다.

## 새 기관 전체 평가

~~~bash
python -Bu -m stage79.bench local local/run79.jsonl
python -BS audit79.py local/run79.jsonl local/report79
~~~

출력은 매번 새 경로로 지정한다. 14개 묶음에 6개 조건을 적용해 84행을 남긴다. 78 경로를 마친 시점과 추가 모델 적용을 마친 시점을 한 번의 PDF 처리 안에서 기록한다. audit79은 훈련이나 원문 없이 두 모델을 다시 계산한다.

## 두 모델을 다시 학습할 때

~~~bash
python -Bu -m stage79.train local/refit79
~~~

records/79/visual.jsonl의 제목 영역 통계와 이전 기록으로 CPU에서 학습한다. 두 모델의 가중치는 local/refit79/model.json, 손실과 기준 선택 기록은 training.json에 저장한다. 파일을 교체할 필요가 없다. 원문부터 특징을 다시 만들려면 아래 명령을 따로 실행한다.

~~~bash
python -Bu -m stage79.data local local/visual79.jsonl
python -B -c "from pathlib import Path as P; print(P('local/visual79.jsonl').read_bytes()==P('records/79/visual.jsonl').read_bytes())"
~~~

과거 공개 서식 다운로드가 필요하다. 발행기관이 파일을 변경하면 중단된다. 과거 영상 중복 검사 방법은 docs/replay73.md 마지막 절의 stage73.screen을 stage79.screen으로 바꾸고 local/74 local/75 local/76 local/77 local/78 local/79을 차례로 덧붙인다.

## Kaggle에서 직접 학습하고 측정하기

1. gpu79.ipynb 파일 하나만 받는다. Kaggle의 새 비공개 Notebook에서 File → Import Notebook으로 불러온다. 입력 파일과 인터넷은 필요 없다.
2. Settings → Accelerator에서 GPU T4를 선택하고 Run All을 실행한다. 단일 GPU만 사용한다. 기존 Python 환경을 바꾸지 않는다.
3. 학습 2,813건, 개발 825건, 시험 355건을 구분한다. 학습 전처리 통계는 학습 자료에서만 계산하고 70회 중 개발 손실이 가장 작은 시점을 사용한다. 시험 점수와 대조 값은 학습 종료 후 사용한다.
4. 오른쪽 Output에서 /kaggle/working/gpu79-result.json을 다운로드한다. device가 cuda인지 확인한다. single과 context의 best_epoch, max_abs_diff, decision_diff, timing, peak_allocated_mib를 확인한다. both_match가 false여도 그대로 보관한다. PyTorch 버전과 연산 장치에 따라 수치가 달라질 수 있다.
5. 공개 서식 숫자 특징을 내장했다. 분류 모델 두 개를 실학습하고 배치 1·71의 순전파와 시그모이드 시간을 GPU 동기화 후 측정한다. 특징 전송·PDF·OCR·검수 정책은 제외한다. FP64로 CPU를 대조하는 실험이다. GPU 메모리는 PyTorch 할당량 최고치다. 노트북 재생성은 프로젝트 루트에서 python -B -m stage79.notebook으로 한다.

## 자료 읽는 법

- records/79/plan.json은 발행처, 원문 URL, 문서 쪽 범위와 지문을 담는다. protocol.md는 평가 전에 정한 기준이다.
- comparison.csv의 guard는 78, new는 79다. unmarked는 표시 없는 오답이다. priority.csv의 outside는 대기와 미표시 오답의 합이다. budgets.csv에서 p20의 unmarked도 이 합을 뜻한다.
- rank_only는 기존 분할과 표시를 유지한 순위 변경, alerts_rank는 새 표시까지, raw는 각도 보정 제외, single은 단일 쪽 모델만 사용한다. single에서도 제목 연속 규칙은 유지한다.
- titles.csv는 시작 점수 0.5로 본 각 모델 단독 결과다. title과 restored는 같은 78 분류기의 보정 전후, window_raw와 context는 문맥 모델의 보정 전후다.
- dev76·77·78은 모두 개발용이다. regression.csv는 78의 한도 밖 오류다. training.json의 before·after는 한도 밖 오류, 분할 오류, 정답 손실, 검수 표시, 미표시 오답 순이다.

## 추가 분리한 7개 기관

~~~bash
python3 -BS check79b.py
python3 -BS -m stage79b.budget skew
python -B -m stage79b.manual 3 original
python -B -m stage79b.engine local/packet79b-3-original.pdf > answer79b.json 2> warnings79b.log
python -Bu -m stage79b.bench local local/run79b.jsonl
python -BS audit79b.py local/run79b.jsonl local/report79b
python -BS -m stage79b.select_weight
~~~

첫 두 명령은 저장 결과를 다시 집계한다. 실제 추론은 위와 같은 CPU 환경에서 실행한다. 비교 표는 records/79b/comparison.csv, 첫 14곳에 다시 적용한 개발 결과는 dev_comparison.csv다. 가중치 검산은 76~79 자료만 쓴다. 전체 대조용 영상 서명 재구성에는 stage79b.screen과 마지막 인자 local/79b를 추가한다.
