# 81단계 재현

ZIP을 풀고 credit81 폴더로 이동한다. Windows는 python3 대신 python을 사용할 수 있다. 저장 기록 검산에는 Python 3.11 이상만 필요하다.

```bash
python3 -BS check81.py
python3 -BS -m stage81.review 81b skew
```

첫 명령은 지문과 원본 반복 일치 여부를 검사하고 세 평가표를 다시 만든다. 두 번째 명령은 기울임 조건의 검수 11개와 대기 목록을 출력한다. 실제 추론은 다음 절에서 실행한다.
## CPU로 직접 확인하기

Linux x86-64, Python 3.12, PyTorch CPU, Tesseract 5.5 및 kor와 eng 언어 자료를 사용했다. tesseract 명령과 libtesseract 5를 설치한다. 환경변수 TESSDATA_PREFIX는 두 언어 자료가 있는 디렉터리다. 라이브러리가 없으면 명령행 경로가 사용돼 시간이 달라진다. 아래 패키지 버전은 리눅스 기준이다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6 opencv-python-headless==5.1.0.95
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2
tesseract --list-langs
python -B -m stage81.manual 80b 3 original
```

공개 출처에서 PDF를 받아 지문을 대조한다. local/forms-80b-3-original.pdf를 열고 각 문서의 쪽수를 먼저 적는다. 아래 1 1 1 1은 네 문서가 각 한 쪽인 경우의 입력이다. 본인이 판단한 길이로 바꾼다. 같은 이름의 결과 파일이 있으면 새 이름을 사용한다.

```bash
python -BS -m stage72.blind local/forms-80b-3-original.pdf my81.json --lengths 1 1 1 1
python -B -m stage81.engine local/forms-80b-3-original.pdf --notice local/forms-80b-3-original.notice.pdf > answer.json 2> warnings.log
python -BS -m stage72.blind local/forms-80b-3-original.pdf my81.json --result answer.json
python -B -m stage81.engine local/forms-80b-3-original.pdf > bare.json
```

answer.json과 bare.json의 new.pairs에서 right가 3인 항목을 비교한다. 각각 split 1과 0이며 두 경우 모두 검수한다. guard는 80의 제안이다. 공고는 해당 서식과 한 묶음인 경우에만 직접 지정한다.

```bash
python -B -m stage81.manual 81b 3 skew
python -B -m stage81b.engine local/forms-81b-3-skew.pdf --notice local/forms-81b-3-skew.notice.pdf > trial.json
python -B -m stage81.manual 81b 2 original
python -B -m stage81c.engine local/forms-81b-2-original.pdf --notice local/forms-81b-2-original.notice.pdf > warn.json
```

trial.json에서 두 번째 쪽의 활동계획서 분리 제안, warn.json에서 네 번째 쪽의 after_summary 검수 표시를 확인한다. 후자는 분할 복구가 아니다.

## 세 시험 전체 실행

아래는 공개 자료 다운로드를 포함한다. 원본 PDF는 압축 파일에 포함하지 않았다. 출처가 바뀌거나 지문이 다르면 해당 자료를 교체해 채점하지 않는다. 출력 디렉터리와 파일은 새 이름을 사용한다. 개발 회귀는 기본적으로 저장된 기록을 사용한다. 개발도 다시 추론하려면 같은 bench 명령에 별도 출력 파일과 --dev 옵션을 주고 audit 명령 마지막에 그 파일을 추가한다.

```bash
python -Bu -m stage81.bench local local/run81.jsonl
python -BS audit81.py local/run81.jsonl local/result81
python -Bu -m stage81b.bench local local/run81b.jsonl
python -BS audit81b.py local/run81b.jsonl local/result81b
python -Bu -m stage81c.bench local local/run81c.jsonl
python -BS audit81c.py local/run81c.jsonl local/result81c
python -B -m pytest tests -q
```

운영체제, 글꼴, 렌더러 및 OCR 버전에 따라 판정과 시간이 달라질 수 있다. records 아래의 같은 단계 total.csv와 비교한다. 실험 코드에서 고객 문서나 인증키를 요구하지 않는다.
