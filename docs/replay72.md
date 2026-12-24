# 검산과 재실행

압축을 풀고 credit72에서 실행한다. Python 3.10 이상이면 저장 기록을 검산할 수 있다. Windows는 CHECK-72.cmd도 가능하다.

```bash
cd ~/Downloads/credit72
python3 -BS check72.py
python3 -BS -m stage72b.budget skew > waiting.json
```

72와 72b 모두 repeat와 regression이 true여야 한다. waiting.json은 먼저 볼 경계 3개와 대기 10개를 분리한다. 자동 등록은 꺼져 있다. 실제 추론에는 다음 환경이 필요하다.

## CPU 재현

검증 환경은 Linux x86-64, Python 3.12, Tesseract 5.5 계열의 kor+eng다. 별도 설치한 Tesseract의 언어 목록을 확인한다. Mac과 Windows에서 재추론은 검증하지 않았다. 원본 파일은 처음 실행할 때 인터넷으로 받으며 해시가 바뀌면 중단한다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6 opencv-python-headless==5.1.0.95
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -B -m stage72b.manual 1 jpeg
python -B -m stage72b.engine local/packet72b-1-jpeg.pdf > result.json
python -BS -m stage71.review local/packet72b-1-jpeg.pdf result.json > review.json
```

result.json에서 a72와 new의 첫 경계를 비교한다. split 0은 앞장에 연결, 1은 새 문서다. 2쪽은 1에서 0으로 바뀌며 검수가 유지된다. 남는 5쪽 과분할도 확인한다. PDF를 먼저 읽고 독립 검산하려면 engine 실행 전 stage72.blind를 이용한다. 다음은 임의의 입력 예다. 본인이 읽은 각 문서 길이로 교체한다.

```bash
python -BS -m stage72.blind local/packet72b-1-jpeg.pdf local/my-counts.json --lengths 1 2 3
python -BS -m stage72.blind local/packet72b-1-jpeg.pdf local/my-counts.json --result result.json
```

## 사하구와 기존 실패 9건을 실제로 다시 읽기

```bash
python -B -m stage72b.replay
```

사하구 5조건, 달서 기울임, 청주 기울임, 부천 2조건에서 제목 신호와 세 단계 판정을 모두 비교한다. 사하구 원본은 [1, 1, 0]에서 [0, 1, 1]로 바뀐다. 외부 원본이나 OCR 환경이 달라지면 차이가 난 조건에서 멈춘다. 이 검사는 개발 사례 재현이다.

## 두 세트 전체 실행

```bash
python -B -m stage72.bench local local/run72.jsonl
python -BS audit72.py local/run72.jsonl local/results72
python -B -m stage72.ablation local local/run72.jsonl > local/numbers.csv
python -B -m stage72b.bench local local/run72b.jsonl
python -BS audit72b.py local/run72b.jsonl local/results72b
python -B -m pytest tests/test_stage72.py -q
```

새 이름을 사용한다. bench와 audit는 기존 결과를 덮어쓰지 않는다. ZIP에는 local/models65와 models67이 있다. Git 사본에서는 docs/replay65.md와 docs/replay67.md의 가중치 준비가 필요하다. 과거 영상 검사 전체를 재실행하려면 docs/replay65.md의 stage65.screen을 stage72b.screen으로 바꾸고 local/66 local/66b local/67 local/68 local/68b local/69 local/70 local/71 local/71b local/71c local/72 local/72b를 순서대로 추가한다. 이번에는 이전 서명 캐시를 활용했다.

## 표 읽기

records/72 표는 guard가 71C, new가 72다. records/72b 표는 guard가 72, new가 72B다. 추론 JSON의 guard는 이전 70이고 prev는 71C다. comparison.csv의 unmarked는 미표시 오류, budgets.csv의 p20 행에서 unmarked는 검수 한도 밖 오류다. rerank는 순위만, resplit은 분할만 교체했다. queue.csv의 waiting도 미확정이다. dev 접두어는 개발용이다. 전체 조건의 원시 출력은 output.jsonl에 있다.
