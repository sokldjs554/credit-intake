# 직접 검산하기

ZIP을 완전히 풀고 credit53 폴더를 연다. 검산에는 Python 3.10 이상만 있으면 된다. GPU, 모델, 원본 PDF, 인증키는 쓰지 않는다. Windows에서는 CHECK-53.cmd를 더블클릭하거나 PowerShell에서 다음을 실행한다.

```powershell
py -3 -X utf8 check53.py
```

맥에서는 터미널에서 다음을 실행한다.

```bash
python3 check53.py
```

이 명령은 문서별 쪽수와 각 경계의 원시 판정을 읽어 다시 채점하고 저장 요약과 CSV에 대조한다. 첫 시험 more_multi가 False이며 추가 시험의 다섯 비악화 조건은 모두 True다. 동률도 비악화에 포함한다. 마지막에 ‘검산 일치’가 나오는지 확인한다.

## 엑셀에서 손으로 세기

1. records/53/boundaries.csv를 열고 A열을 original로 한정한다. 전체 128행 중 64행이 남는다. reordered는 같은 문서 순서를 바꾼 것이므로 합산하지 않는다.
2. E열이 정답, F·G·H열은 52·53·53.1의 판단이다. 1은 다음 쪽부터 분리, 0은 이어 붙이기다. E=0에서 F=1인 행은 9개, H=1인 행은 4개다. E=1에서 F=0 또는 H=0인 행은 각각 한 개다.
3. B열 묶음 4를 고르면 D열 7에서 고객용이 이어지고 14에서 약관이 시작된다. 묶음 1의 15쪽에서는 H와 J가 모두 0이다. 검수 표시 없이 놓친 경계다.
4. 직접 문서 단위로 세려면 첫 쪽과 1이 찍힌 다음 쪽들을 시작점으로 잡는다. 다음 시작점 직전까지가 한 범위다. 정답 범위와 양끝이 모두 같을 때만 정답이다. 53.1은 묶음 순서대로 1/3, 3/4, 3/3, 2/2, 2/3부다. 누락 한 곳이 문서 두 부를 동시에 오답으로 만들 수 있다.

원문을 대조할 때는 records/53/hold.json의 docs에서 자료 주소를 확인한다. 추가 시험의 원시 판정은 revised-hold.jsonl의 before, initial, after 순서다. 배열 첫 원소는 2쪽 직전의 경계다. 첫 시험 test.jsonl의 after는 53이다. 실험 키별 집계와 오답 목록은 summary.json에 있다.

## 실제 모델 다시 실행하기

아래는 Linux CPU, Python 3.12, 시스템 Tesseract 5.5.0 기준이다. 기존 참조 자료와 가중치는 로컬 캐시를 사용했다. 새 설치, 외부 사이트의 지속적 다운로드 가능 여부, Windows·맥의 전체 추론 환경은 확인하지 않았다. 출처가 개정되거나 지문이 다르면 대체하지 않고 중단한다. 공개 PDF와 참조 자료는 해당 기관의 이용 조건을 따른다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,old52,source53,out,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests/test_stage53.py -q
python -m stage53.disjoint local/ref22 local/ref25 local/weights local/past local/old52 local/source53
python -m stage53.followup local/ref22 local/ref25 local/weights local/past local/source53 local/out/revised-hold.jsonl hold
cmp local/out/revised-hold.jsonl records/53/revised-hold.jsonl
```

cmp 출력이 없고 종료 코드가 0이면 원래 순서와 순서 변경을 포함한 추가 시험의 판정·검수 표시·이유가 저장 기록과 바이트 단위로 일치한다. 전체 검증을 원하는 경우 위 명령에 이어서 실행한다.

```bash
for mode in test repeat dev; do
  python -m stage53.run local/ref22 local/ref25 local/weights local/past local/old52 local/source53 "local/out/$mode.jsonl" "$mode"
done
python -m stage53.marks local/ref22 local/ref25 local/weights local/past local/source53 local/out/marks.jsonl
python -m stage53.followup local/ref22 local/ref25 local/weights local/past local/source53 local/out/revised-dev.jsonl dev
python audit53.py local/out >local/out/summary.json
cmp local/out/summary.json records/53/summary.json
```

결과 파일이 이미 있으면 덮어쓰지 않는다. 별도 출력 폴더로 변경한다. 국민은행 G8에서 MuPDF 사전 문법 경고가 있었으며 병합 렌더링 지문 검사는 통과했다.

## 승인 환경 전용 집계

직접 검산에는 필요 없다. 향후 별도 승인을 받은 환경에서만 사용한다. 캐시를 준비한 후 네트워크가 차단된 작업 환경에 001.pdf부터 순차적으로 PDF와 labels.json을 배치한다. 아래 예시는 한 묶음 안에 사본을 포함한 두 쪽 신청서와 별도 약관이 있는 경우다. 바깥 배열은 묶음, 안쪽 배열은 문서 순서다. terms에는 문서 내 첨부 약관 시작 쪽, copy에는 사본 시작 쪽과 대응 원본 쪽을 적는다. 입력은 묶음당 20쪽, 25 MiB 이하다.

```json
[[{"kind":"application","pages":2,"terms":[],"copy":{"2":1}},{"kind":"terms","pages":1,"terms":[],"copy":{}}]]
```

```bash
python -m stage53.local local/ref22 local/ref25 local/weights local/past local/approved local/out/counts.json
```

로컬 집계기는 Python의 일부 네트워크 호출을 차단하고 52와 53.1의 건수만 쓴다. 운영체제 차원의 격리를 보증하지 않는다. 실제 검증은 첫 시험 공개 PDF 1·2번 묶음으로만 수행했다. local-check.json과 개발 재실행의 첫 두 묶음을 비교한다. 실제 고객 정보, 원본, 모델, 키를 전송하지 않는다.
