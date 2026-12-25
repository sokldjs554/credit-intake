# 78단계 검산과 실제 실행

## 저장 자료 검산

ZIP을 푼 후 Python 3.10 이상에서 실행한다. Windows는 CHECK-78.cmd도 가능하다.

```bash
cd ~/Downloads/credit78
python3 -BS check78.py
python3 -BS -m stage78.budget skew > waiting78.json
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
python -Bu -m stage78.replay
python -B -m pytest -p no:cacheprovider tests/test_stage78.py -q
```

최초 실행에서 공개 PDF를 내려받는다. 파일이나 렌더링 지문이 달라지면 중단한다. replay는 기존 부산·천안 회귀 5건과 77단계 JPEG 13묶음을 다시 판독한다. 마지막에 6번 묶음 5쪽 12위, 9번 묶음 2쪽 11위와 한도 13이 출력되는지 확인한다. 두 건 모두 분할 오류가 남아 검수 대상이다.

## 직접 쪽수 대조

```bash
python -B -m stage78.manual 4 original
```

local/packet78-4-original.pdf를 열어 먼저 각 문서의 길이를 적는다. 아래 1 1 1 2는 형식 예시이므로 본인의 쪽수로 바꾼다. 문서와 검산 기록의 지문을 대조한다. 기존 기록이 있으면 새 이름을 쓴다.

```bash
python -BS -m stage72.blind local/packet78-4-original.pdf counts78.json --lengths 1 1 1 2
python -B -m stage78.engine local/packet78-4-original.pdf > answer78.json 2> warnings78.log
python -BS -m stage72.blind local/packet78-4-original.pdf counts78.json --result answer78.json
```

answer78.json의 old와 guard는 77단계 결과다. new는 78 제안이다. 두 경로는 OCR과 기존 분할 결과를 공유한다. differences가 비어 있어도 marked의 경계는 사람의 검수가 필요하다.

## 새 기관 전체 평가

~~~bash
python -Bu -m stage78.bench local local/run78.jsonl
python -BS audit78.py local/run78.jsonl local/report78
python -B -m stage78.probe local > local/probe78.csv
~~~

출력은 매번 새 경로로 지정한다. 10개 묶음에 6개 조건을 적용해 60행을 남긴다. 77 경로를 마친 시점과 추가 모델 적용을 마친 시점을 한 번의 PDF 처리 안에서 기록한다. audit78은 훈련이나 원문 없이 두 모델을 다시 계산한다. probe는 배포 자료의 outside.csv로 사후 진단하므로 실제 추론 결과와 구분한다.

## 두 모델을 다시 학습할 때

~~~bash
python -Bu -m stage78.train local/refit78
~~~

records/78/ink.jsonl의 제목 영역 통계와 이전 기록으로 CPU에서 학습한다. 두 모델의 가중치는 local/refit78/model.json, 손실과 기준 선택 기록은 training.json에 저장한다. 파일을 교체할 필요가 없다. 원문부터 특징을 다시 만들려면 아래 명령을 따로 실행한다.

~~~bash
python -Bu -m stage78.data local local/ink78.jsonl
python -B -c "from pathlib import Path as P; print(P('local/ink78.jsonl').read_bytes()==P('records/78/ink.jsonl').read_bytes())"
~~~

과거 공개 서식 다운로드가 필요하다. 발행기관이 파일을 변경하면 중단된다. 과거 영상 중복 검사 방법은 docs/replay73.md 마지막 절의 stage73.screen을 stage78.screen으로 바꾸고 local/74 local/75 local/76 local/77 local/78을 차례로 덧붙인다.

## 자료 읽는 법

- records/78/plan.json과 protocol.md에서 발행처, 원본 URL, 지문, 판단 근거와 범위를 확인한다. candidates.txt에는 제외한 철원군도 포함한다.
- comparison.csv의 guard는 77, new는 78이다. unmarked는 검수 표시가 없는 오류다. dev76과 dev77은 각각 개발용이다.
- priority.csv에서 outside는 대기 오류와 표시 없는 오류의 합이다. inside는 검수자가 확인할 수 있는 오류 수다. 실제로 수정한 수와 구별한다.
- budgets.csv의 p20에서 unmarked는 우선 검수 밖 오류다. risk_only와 title_only는 기존 순위에 오류 점수 또는 제목 불일치만 더한다. rank_only는 두 항을 더하고 제안과 표시를 유지한다. alerts_rank는 표시 변경까지, split_only는 기존 점수에 검수 표시와 분할 변경만 적용한다.
- titles.csv의 unnumbered=1은 수작업으로 구분한 번호 없는 쪽이다. 제목 단독 분류는 점수 0.5, 실제 분할 변경에는 0.98과 추가 보호 조건을 쓴다.
- boundaries.csv에서 baseline_rank, rank_only, new_rank는 기존·순위만 변경·최종 검수 순번이다. 빈 순위는 표시가 없다는 뜻이다. probe.csv의 match는 정답 제목이 강제 판독 문자열 앞부분에 포함됐는지 표시한다.
