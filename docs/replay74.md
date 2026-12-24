# 74단계 재현

## 저장 결과를 인터넷 없이 검산하기

ZIP 압축 해제 뒤 Python 3.10 이상을 쓴다. Windows에서는 CHECK-74.cmd를 실행해도 된다.

```bash
cd ~/Downloads/credit74
python3 -BS check74.py
python3 -BS -m stage74.budget skew > waiting74.json
```

repeat와 regression은 true, scan_gain과 eligible, automatic_registration은 false가 정상이다. 결과표에서 guard는 73, new는 74, reread_only는 재판독만 바꾼 결과다. comparison의 unmarked는 표시가 없는 오답이고 budgets의 p20 행에서 unmarked는 7건 밖의 오답이다. queue의 waiting은 검수 대기다.

## GPU 없이 실제 추론

실측 환경은 Linux x86-64, Python 3.12, PyTorch CPU, Tesseract 5.5.0과 kor+eng다. 맥과 Windows 추론은 따로 측정하지 않았다. Git 사본에서는 docs/replay65.md와 docs/replay67.md의 가중치를 먼저 준비한다. ZIP에는 가중치가 있다. 원본은 첫 실행에 발행처 또는 공개 사본 URL에서 내려받는다. 해시가 달라지면 중단한다. OCR 언어 데이터가 다르면 결과도 달라질 수 있다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6 opencv-python-headless==5.1.0.95
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -B -m stage74.replay
python -B -m stage74.history
```

replay는 기존 오답 5개 PDF 조건에서 73과 74를 모두 실행하고 7개 변경 경계를 비교한다. history는 거창·청주·사하·달서 회귀를 확인한다. 0은 앞장에 연결, 1은 새 문서 시작이다.

## 융자 서식 한 묶음 직접 확인

```bash
python -B -m stage74.manual 6 skew
```

local/packet74-6-skew.pdf를 열고 앞에서부터 각 문서가 몇 쪽인지 적는다. 아래 첫 명령의 예시 숫자는 본인 판단으로 바꾼다. 기존 기록이 있으면 다른 파일명을 사용한다.

```bash
python -BS -m stage72.blind local/packet74-6-skew.pdf counts74.json --lengths 1 1 2
python -B -m stage73.engine local/packet74-6-skew.pdf > before74.json
python -B -m stage74.engine local/packet74-6-skew.pdf > after74.json
python -BS -m stage72.blind local/packet74-6-skew.pdf counts74.json --result before74.json
python -BS -m stage72.blind local/packet74-6-skew.pdf counts74.json --result after74.json
```

new.pairs는 최종 제안이고 routes와 calls는 추가 OCR 사유와 횟수다. differences가 비어도 검수 대기는 남을 수 있다.

## 신규 6곳 전체 재현

```bash
python -B -m stage74.bench local local/run74.jsonl
python -BS audit74.py local/run74.jsonl local/report74
python -B -m stage74.diagnose local > local/probe74.csv
python -B -m pytest tests/test_stage74.py -q
```

새 실행에는 새 경로를 지정한다. 비교 원본은 records/74/output.jsonl이고 dev.jsonl은 개발용이다. diagnose는 저장된 오답을 재판독하는 사후 진단이다. probe.csv의 0은 해당 방식으로 번호를 확인하지 못했다는 뜻이다. 이전 전체 영상 중복 검사는 docs/replay73.md의 stage73.screen을 stage74.screen으로 바꾸고 마지막에 local/74를 추가한다.
