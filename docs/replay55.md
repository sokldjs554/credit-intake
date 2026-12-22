# 직접 검산

## 먼저 원문을 보고 판단하기

원문을 먼저 보려면 결과표와 CSV를 열기 전에 다음 순서로 진행한다. ZIP을 모두 풀고 credit55 폴더에서 실행한다. 공식 기관의 공개 PDF만 내려받아 파일 지문을 확인하고 원문 페이지를 이미지로 병합한다. 입력 파일을 업로드할 필요가 없다. 기관의 이용 조건을 따르고 생성한 문서를 재배포하지 않는다.

Windows PowerShell에서 Python 3.10 이상을 사용한다.

```powershell
py -3 -m pip install PyMuPDF==1.26.6
py -3 -X utf8 manual55.py prepare 3
```

맥에서는 다음과 같이 가상환경에서 실행한다.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install PyMuPDF==1.26.6
python manual55.py prepare 3
```

local/manual/packet-3.pdf를 열고 한 접수 단위가 끝나는 지점을 찾는다. 기관이 한 부로 배포한 서식의 안내·별지·보관용 사본은 포함하고, 따로 배포한 서류는 분리한다. 1쪽을 제외하고 새 서류가 시작하는 쪽 번호만 오름차순으로 적는다. 정답은 아직 열지 않는다.

Windows에서는 `py -3 -X utf8 manual55.py compare 3`, 맥 가상환경에서는 `python manual55.py compare 3`을 실행한다. 번호를 공백으로 구분해 한 번 입력한다. 첫 답을 local/manual/answer-3.json에 저장한 뒤 정답과 세 방식의 저장 판정을 공개한다. 파일을 덮어쓰지 않는다. 다른 묶음은 두 명령 모두 3을 2나 4로 바꾼다. 2번과 3번은 원본을 직접 다운로드하고 각각 11쪽, 16쪽으로 병합됨을 확인했다. 기관 사이트가 바뀌면 중단할 수 있다. PDF 생성은 눈으로 판단하기 위한 별도 과정이며 그 파일로 모델 정확도를 계산하지 않는다.

## 저장 기록 재채점

추가 패키지와 인터넷이 필요 없다. Windows는 CHECK-55.cmd를 더블클릭하거나 아래를 실행한다.

```powershell
py -3 -X utf8 check55.py
```

맥은 아래를 실행한다.

```bash
python3 check55.py
```

원시 판정과 문서 쪽수를 이용해 54·55 양쪽을 다시 채점하고 CSV·요약·재실행 기록·검수 가정 결과를 대조한다. 마지막 줄이 ‘검산 일치’인지 확인한다. 첫 시험부터 보려면 check54.py도 실행한다. False는 해당 비교에서 연구 목표에 미달했다는 뜻이다.

엑셀에서 records/55/boundaries.csv를 열고 구분은 ‘주 평가’, 조건은 original로 필터링한다. 40행이 남는다. E열 정답과 H열 55를 대조한다. 0→1은 과분할, 1→0은 누락이다. K열은 검수 표시, N열은 표시가 없던 오류다. 각 묶음에서 첫 쪽과 분리값 1인 쪽이 시작점이다. 다음 시작점 직전까지의 범위가 정답과 양끝이 일치해야 정답이다. 주 평가 밖의 첫 묶음이나 순서·화질 변형을 더하지 않는다.

## CPU 추론 재현

Linux CPU, Python 3.12, 시스템 Tesseract 5.5.0 기준이다. 사용한 환경에는 기존 참조 자료, 분류기용 가중치, 일부 공개 서식 캐시가 있었다. 외부 사이트 변경으로 빈 캐시에서 다운로드가 실패할 수 있다. 자료의 파일 지문이 다르면 실행이 멈춘다. Windows·macOS의 전체 추론 환경은 미검증이다. GPU나 AI Hub 자료는 필요 없다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,out54,out55,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests/test_stage54.py tests/test_stage55.py -q
python -m stage55.screen local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55
for mode in test repeat dev; do
  python -m stage54.run local/ref22 local/ref25 local/weights local/past local/53 local/54 "local/out54/$mode.jsonl" "$mode"
  python -m stage55.run local/ref22 local/ref25 local/weights local/past local/54 local/55 "local/out55/$mode.jsonl" "$mode"
done
python audit54.py local/out54 >local/out54/summary.json
python audit55.py local/out55 >local/out55/summary.json
cmp local/out54/summary.json records/54/summary.json
cmp local/out55/summary.json records/55/summary.json
cmp local/out55/test.jsonl records/55/test.jsonl
```

결과 파일은 새 폴더에서만 생성한다. 54의 dev는 53 두 평가군, 55의 dev는 54 첫 시험군이다. 55의 감사 코드는 원래 순서 재실행과 함께 54 기준 판정도 대조한다. cmp가 아무 내용 없이 종료 코드 0을 반환하면 파일이 같다. 참조 PDF 중 G8에서 MuPDF 문법 경고가 있었으나 렌더링 지문 일치와 중복 검사는 통과했다. 원본·가중치·고객 식별 정보는 ZIP에 넣지 않았다.
