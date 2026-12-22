# 실행과 검산

## 55단계에서 이미 만든 PDF 이어 보기

기존 credit55에 작은 수정 ZIP의 manual55.py만 복사한다. local 폴더는 그대로 둔다. 이미 만든 PDF가 정상적으로 열리면 prepare를 건너뛰어도 된다. 맥에서 다음을 실행한다.

```bash
cd ~/Downloads/credit55
open local/manual/packet-3.pdf
python3 manual55.py compare 3
```

1쪽을 뺀 새 문서 시작 쪽을 오름차순으로 공백으로 구분해 입력한다. 답이 없으면 Enter를 누른다. 첫 답은 local/manual/answer-3.json에 남고 재실행하면 그 답을 재사용한다. 55단계 저장 결과와 비교하는 기능이다.

수정본에서 python3 manual55.py prepare 3은 기존 파일이 16쪽이고 각 쪽을 읽을 수 있는지 구조를 확인한 뒤 재사용한다. 기존 PDF가 원본과 같은 파일인지는 보장하지 않는다. 손상되었거나 직접 바꾼 파일이면 별도 이름으로 옮기고 prepare를 다시 실행한다. 준비에만 PyMuPDF가 필요하다. 기존에 설치한 가상환경이 있으면 먼저 활성화한다. 새로 만드는 경우 공개 원문 지문을 대조한다. 기존 파일을 지우지 않는다.

## 56단계 저장된 판정 검산

credit56을 풀고 그 안에서 Python 3.10 이상으로 실행한다. 외부 패키지와 GPU가 필요 없다.

```bash
python3 check56.py
```

Windows에서는 CHECK-56.cmd를 실행한다. records/56/boundaries.csv를 조건 original로 걸러 87행에서 정답 D열과 결합 H열을 비교한다. 값이 다른 7곳에서 J열이 모두 1인지 확인한다. 첫 쪽과 분할점부터 다음 분할점 직전까지를 한 문서로 센다. 주석은 plan.json, 비교 조건은 protocol.md, 예측은 test.jsonl, 재학습 후 결과는 repeat.jsonl, 시간은 times.jsonl에 있다.

## CPU에서 학습 및 실제 추론

Linux Python 3.12와 시스템 Tesseract 5.5.0을 사용했다. 일부 참조 자료와 기존 가중치는 로컬 캐시를 이용했다. 빈 캐시에서 외부 원문 주소나 지문이 바뀌면 중단될 수 있다. 공개 원문 이용 조건을 준수한다. 맥과 Windows에서 전체 재학습은 미검증이다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,56,out56,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests -q
python -m stage56.screen local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55 local/56
for mode in test repeat; do
  python -m stage56.run local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/56 local/out56 "$mode"
done
python -m stage56.cross local/52 local/53 local/54 local/55 local/out56/cross.jsonl
python audit56.py local/out56 >local/out56/summary.json
cmp local/out56/summary.json records/56/summary.json
python -m stage56.predict local/out56 local/56/A35
```

새 실행마다 비어 있는 별도 출력 폴더를 사용한다. cmp가 종료 코드 0이면 집계가 같다. 마지막 명령은 로컬에서 생성한 모델을 불러 공개 서식 한 부를 단독 판독한다. 결합 평가는 stage56.run에서 한다. 과거 참조 PDF G8의 문법 경고가 있었으나 렌더링 지문 비교는 통과했다.
