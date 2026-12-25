# 재현과 직접 검산

압축을 풀고 credit80 폴더에서 실행한다. 파일 이름이 겹치면 다른 이름을 사용한다. 저장 결과 검사에는 Python 3.11 이상만 필요하다.

```bash
python3 -BS check80.py
python3 -BS check80b.py
python3 -BS -m stage80.budget skew
```

Windows에서는 python3 대신 설치된 python을 쓴다. check80은 결과 파일 지문, 기록에서 재계산한 모델 판정, 경계, 검수 순위, 시간과 GPU 기록을 점검한다. check80b는 추가 실험과 채택 결정을 검산한다. 원본 PDF 추론은 아래에서 별도로 실행한다.

## CPU로 직접 확인하기

Linux x86-64, Python 3.12, PyTorch CPU, Tesseract 5.5 및 kor와 eng 언어 자료를 사용했다. tesseract 명령과 libtesseract 5를 설치한다. 환경변수 TESSDATA_PREFIX는 두 언어 자료가 있는 디렉터리다. 라이브러리가 없으면 명령행 경로가 사용돼 시간이 달라진다. 아래 패키지 버전은 리눅스 기준이다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6 opencv-python-headless==5.1.0.95
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -B -m stage80.manual 2 jpeg
```

local/packet80-2-jpeg.pdf를 열고 각 문서가 몇 쪽인지 먼저 적는다. 다음 명령의 1 1 2는 문법 예시다. 본인의 판단으로 바꾼 후 실행한다.

```bash
python -BS -m stage72.blind local/packet80-2-jpeg.pdf counts.json --lengths 1 1 2
python -B -m stage80.inspect_pdf local/packet80-2-jpeg.pdf > answer.json 2> warning.log
python -BS -m stage72.blind local/packet80-2-jpeg.pdf counts.json --result answer.json
```

answer.json의 guard와 new에서 split, review, flags를 비교한다. relation은 제목 관계다. differences는 직접 적은 경계와의 차이다. 표시된 경계는 정답이어도 검수 대기다. 기존 manual 파일이 같으면 재사용하고 다르면 쓰기를 차단한다. 원본은 동봉하지 않았다. 네트워크 또는 공개 PDF가 바뀌어 지문이 일치하지 않으면 재실행이 중단된다.

## 전체 재실행

```bash
python -Bu -m stage80.regression local local/regression.jsonl
python -Bu -m stage80.bench local local/run80.jsonl
python -BS audit80.py local/run80.jsonl local/report80
python -B -m stage80b.train local/refit.json
python -Bu -m stage80b.bench local local/run80b.jsonl
python -BS audit80b.py local/run80b.jsonl local/report80b
python -B -m pytest -p no:cacheprovider tests/test_stage80.py -q
```

새 출력 경로를 지정한다. bench는 고정된 가중치를 사용한다. refit은 저장한 개발 자료로 검수 모델만 다시 학습한다. audit80의 개발 대조표는 동봉한 regression.jsonl에 기반한다. 새 regression 결과는 records/80/regression.jsonl과 대조한다. 실행 환경과 언어 자료에 따라 결과가 다를 수 있다. models65와 models67은 ZIP의 local 아래에 있다. Git에서 시작하면 docs/replay65.md와 docs/replay67.md를 먼저 따른다.

- records/80/comparison.csv에는 79b, 처리 최적화만 적용한 speed, 순위만 추가한 rank, 최종 80이 있다. timing.csv에서 p95는 올림 순위 기준이다.
- records/80b/errors.csv는 검수 전 실제 오류의 순위 이동을 보여 준다. gate.csv가 False이므로 80b를 기본 경로로 쓰지 않는다.
- records/80/gpu79-result.json은 제출된 GPU 결과이며 이 단계에는 추가 GPU 작업이 필요하지 않다.
