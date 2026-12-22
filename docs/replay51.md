# 51단계 실행 방법

## 기록 검산

ZIP을 풀고 credit51 폴더에서 아래 한 줄을 실행한다. Python 표준 라이브러리만 필요하다. 설치된 Python 명령이 python3 또는 py -3.12이면 그 명령을 쓴다.

```bash
python audit51.py
```

정답 문서 길이로부터 경계를 다시 만들고 원시 예측으로 점수를 계산한다. 실제 모델을 실행하려면 아래 절차를 따른다. ZIP은 이번 실험에 필요한 코드와 기록만 담은 검토본이다.

- records/51/plan.json에 원본 출처, 각 PDF·쪽의 지문, 원본 쪽수와 묶음 순서가 있다. protocol.md가 사전 평가 기준이다.
- records/51/page-dev.txt와 pair-dev.txt는 기존 자료의 개발 표본 결과다. method 0은 시각 특징, 1은 쪽 배치 특징 추가다. pair-dev 첫 열은 시각 특징 배율이다.
- records/51/results.jsonl은 원래 순서, JPEG 품질 35, 첫 서류를 뒤로 보낸 순서의 쪽별 경계 판정이다. votes 배열의 첫 항목은 병합본 2쪽 앞의 경계다. 1은 새 문서다. scores는 확률 보정을 거치지 않은 모델 점수다. review는 우선 확인할 쪽이다.
- records/51/summary.json에서 original이 주 결과다. matched는 신청서 양끝 일치 수, ranges는 전체 서류 양끝 일치 수, exact는 묶음 전체 일치 수다. flagged_errors는 각 방식의 오답 중 공통 검수 목록에 포함된 수다. failures에서 과분할(extra)과 누락(missed)의 문서·쪽을 확인한다.
- records/51/repeat.jsonl은 원본 PDF를 직접 병합한 뒤 검수 함수를 다시 실행한 결과다. 한 묶음의 동일 순서 반복은 추가 표본으로 세지 않는다.

## CPU에서 다시 학습하고 평가하기

검증 환경은 Linux, Python 3.12, Torch CPU, Tesseract 5.5.0이다. GPU는 필요 없다. Tesseract 5 실행 파일과 영문·한국어 언어팩이 필요하다. Windows는 WSL 등 리눅스 환경을 고려할 수 있다. Windows와 Mac의 새 환경 설치는 이 단계에서 검증하지 않았다. 작업 폴더는 신뢰할 수 있는 로컬 경로를 사용한다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,model,pdfs,out,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest -q tests/test_domestic51.py
python -m stage51.run local/ref22 local/ref25 local/model local/pdfs local/out/results.jsonl
python audit51.py local/out/results.jsonl
python -m stage51.replay local/ref22 local/ref25 local/model local/pdfs local/out/repeat.jsonl
```

첫 실행은 기존 참조 PDF, 공개 데이터 일부, ResNet-18 가중치와 두 기관의 PDF를 사용한다. 캐시에 없으면 내려받으며 파일 지문이 바뀌면 중단한다. 이번 재검증에서는 기존 참조 자료와 가중치는 캐시를 사용했다. 원본·가중치와 고객 데이터는 동봉하지 않는다. 출처가 개정되거나 내려가면 이 표본과 동일한 재실행이 불가능할 수 있다. 출력 파일은 새 이름을 사용한다.

개발용 36부에서 임계값 후보를 다시 비교하려면 위 캐시를 준비한 뒤 다음을 실행한다.

```bash
python -m stage51.dev local/ref22 local/ref25 local/model local/pdfs
python -m stage51.tune local/ref22 local/ref25 local/model local/pdfs
```

## 정답을 보지 않고 한 묶음 대조하기

첫 명령은 공개 서식 PDF를 합친다. 만들어진 example.pdf에서 각 신청서의 첫 쪽과 끝 쪽을 먼저 적고 두 번째 명령을 실행한다. 검수 명령은 평가 정답과 기관 목록을 읽지 않는다. 실행할 때마다 이전 자료로 모델을 재구성한다.

```bash
python -c "from stage51.replay import merge,plan,Path; s=plan(); Path('local/example.pdf').write_bytes(merge(s['packets'][0],s['docs'],Path('local/pdfs')))"
python -m stage51.review local/ref22 local/ref25 local/model local/pdfs local/example.pdf local/out/review.json
```

before는 기존 구간, proposed_ranges는 학습한 모델의 제안이다. 쪽 번호는 1부터 시작하고 양 끝을 포함한다. check_pages에는 두 방식이 다르거나 새 모델 점수가 0.35~0.65인 쪽이 들어간다. 검수 목록이 비어도 자동 승인하지 않는다. 입력 한도는 1~20쪽, 25 MiB다. 신뢰할 수 있는 공개 PDF로만 확인한다. 원문과 개인 정보를 외부로 보내지 않는다.

전체 저장소에서 pytest 219개와 하위 검사 6개가 통과했다. anyio의 pytest API 변경 예고 경고 한 건이 있었다. 전달 ZIP에는 51단계 관련 테스트 9개가 들어 있다. 기존 자료는 로컬 참조용이다. RVL-CDIP-N MP의 원 저자 및 재구성자 jordyvl, CC BY-NC 4.0 등 원 자료별 이용 범위를 확인한다. 공개 서식은 재배포하지 않는다.
