# 국내 금융 서식에서 무엇이 달라졌나

[설계와 채점 기준](domestic-protocol.md) · [서식 정답](../records/25/forms.json) · [재무표 정답](../records/25/statements.json) · [개발](../records/25/dev.json) · [평가](../records/25/eval.json) · [순서 재검사](../records/25/order.json)

**금융 PDF에 문자층이 있을 때, 항목과 당기 열을 먼저 찾아 금액을 읽는 방식이 기존 CNN 경로보다 우리금융 30칸 중 5칸을 더 맞혔다.** 두 방법 모두 오기입은 없었다. 이미지 OCR과의 일치 조건만으로 추가 이득이 생기지는 않았다. 빈 은행 서식에서 기존 경계 모델은 18곳을 모두 놓쳤다. 두 문제는 서로 다른 자료와 방법으로 평가했다.

정답과 지표는 로컬 커밋 `1d04559`, 구현과 개발 결과는 `f6e4043`에서 고정했다. 평가 후 두 파일 [판독](../serving/domestic.py)과 [채점](../tools/domestic_trial.py)은 그대로다. 25단계는 Codex가 설계, 정답 기록, 구현, 실행, 분석했다. 사용자 GPU 측정은 별도 24단계다.

## 1. 어디서 문서가 끊겼나

카카오뱅크 공식 서식 목록의 빈 서식 36부 중 12부는 개발에 썼다. 나머지 **24부 54쪽**을 4부씩 6묶음으로 재조합했다. 원본 PDF 한 개를 논리 문서 한 부로 정의했다. 묶음 안에는 신청서, 동의서, 위임·확인·조정 등 기타 서식이 섞여 있다. 실제 고객의 접수 순서와 필기, 도장, 스캔 품질은 재현하지 않았다.

| 판독 | 경계 정답 / 과분할 / 누락 | F1 | 완전 분할 / 6 | 정확한 구간 / 24 | 시작 면 종류 정답·오답·보류 | 구간과 종류 모두 정답 / 24 |
|---|---|---:|---:|---:|---|---:|
| 매 쪽 분리 | 18 / 30 / 0 | .5455 | 0 | 6 | 미지원 | — |
| 기존 INT8 | 0 / 0 / 18 | 0 | 0 | 0 | 미지원 | — |
| 상단 이미지 OCR | 14 / 0 / 4 | .8750 | 2 | 16 | 19·1·4 | 15 |
| PDF 문자층 | 18 / 0 / 0 | 1.0000 | 6 | 24 | 23·0·1 | 23 |
| 문자층과 OCR 대조 | 17 / 0 / 1 | .9714 | 5 | 22 | 23·0·1 | 22 |

기존 INT8은 336×470으로 맞춘 페이지와 하단 쪽 번호를 사용하며 6묶음 모두 검수로 보냈다. 새 규칙은 상단 20%에서 제목 단서를 찾는다. 문자층과 이미지가 서로 다른 종류를 가리키면 보류한다. 두 면을 합칠 위험이 있으므로 구간은 제안만 한다. 이 비교는 해상도와 입력 정보까지 달라진 경로 비교다. 기존 모델의 재학습 성과로 해석할 수 없다.

- **f260**은 문자층만으로 제목을 찾지 못했다. 평가 순서에서는 묶음의 첫 면이라 종류만 보류했다. OCR은 동의서로 읽었다.
- **f219**는 신용보증 신청용 조회 동의서다. 4번째 묶음 7쪽에서 이미지 판독은 신청서, 문자층은 동의서로 판단했다. 결합 방식에서 경계가 빠지면서 앞뒤 두 문서의 구간이 모두 틀렸다.
- 개발 중 f150 본문의 증명서 체크리스트가 제목으로 잡혀 체크박스로 시작하는 목록을 제외했다. 평가 후에는 규칙을 바꾸지 않았다.

### 첫 면을 바꾼 사후 점검

같은 네 부를 한 부씩 앞으로 순환해 원래 순서를 포함한 네 가지 순서로 다시 추론했다. 순서별 완전 분할 묶음 수는 문자층 **6·5·5·5**, OCR **2·3·2·5**, 결합 **5·5·5·6**이다. 페이지별 예측이 같은지 매번 대조했다. 문자층과 결합은 각각 21/24회였다. 같은 6묶음의 반복으로, 새로운 평가 24건으로 세지 않는다. 묶음의 첫 면은 경계 판정이 없어도 시작이므로 순서에 따라 실패가 가려진다.

## 2. 같은 열에서 숫자까지 맞혔나

기존 23단계의 b1·b5는 개발용으로만 재사용했다. 두 표의 순영업수익을 2,949와 2,001로 잘못 읽는 현상을 재현했다. PDF 글자 위치로 당기 셀을 잡고 원본을 5배율로 다시 읽자 두 방식 모두 각각 2,549와 2,551을 반환했다. 단위는 십억원이다.

별도 자료는 당기 열과 항목이 교차하는 한 칸을 채점한다. 금액은 공개 실적표에 기재된 숫자이며 대출 신청 금액이 아니다. 그룹과 은행의 대상 항목이 달라 서로 따로 집계한다.

| 원본과 경로 | 오기입 | 3칸 모두 정답 | 정답 | 보류 |
|---|---:|---:|---:|---:|
| 우리금융 · 기존 tuned CNN과 OCR | 0 | 7/10 | 23/30 | 7 |
| 우리금융 · 문자층 | 0 | 8/10 | 28/30 | 2 |
| 우리금융 · 같은 위치의 이미지 OCR | 0 | 8/10 | 28/30 | 2 |
| 우리금융 · 두 값 일치 | 0 | 8/10 | 28/30 | 2 |
| 카카오뱅크 · 문자층 | 0 | 8/8 | 24/24 | 0 |
| 카카오뱅크 · 같은 위치의 이미지 OCR | 0 | 8/8 | 24/24 | 0 |
| 카카오뱅크 · 두 값 일치 | 0 | 8/8 | 24/24 | 0 |

- 우리금융 w0에서 비이자이익 1칸, w8·w9에서 이자이익과 비이자이익 각 2칸을 추가로 맞혔다. **w8·w9의 순영업수익**은 상단 표와 하단에 같은 항목명이 두 번 나와 보류했다. 다음 과제는 제목과 표의 범위를 먼저 분리하는 것이다.
- 카카오뱅크는 다른 항목 세 개를 지정한 신규 과제다. 개발에 같은 발행처의 앞선 두 분기를 썼다. 8개 기간의 성적을 새 은행의 성능으로 확대하지 않는다.
- 숫자 OCR도 문자층으로 찾은 위치를 쓴다. 텍스트 없는 스캔에서 표 위치를 찾는 기능은 검증하지 않았다. 대상 페이지·법인·단위는 사람이 고른다. 첫 기간이 지정한 기간과 다르거나 항목이 중복되거나 다른 숫자가 나오면 보류한다. 음수 등 지원하지 않는 표기는 채우지 않는다. 전산 등록은 항상 비활성이다.

## 재현 · Linux CPU

저장소 루트에서 Python 3.12, Tesseract 5.5.0을 사용했다. [시스템 준비](review-app.md) 후 아래를 실행한다. 23단계 캐시와 파일명이 겹치므로 반드시 새 폴더를 쓴다. 원문은 각 게시처에서 직접 받는다. 변경되면 해시 검사에서 중단된다. 다운로드가 막히면 JSON의 URL에서 직접 받은 PDF를 `$work/pdf`에 확장자 없이 key로 저장한다. 개발 b1·b5의 주소는 [이전 목록](../records/23/sheets.json)에 있다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
export OMP_THREAD_LIMIT=1
work=$(mktemp -d)
echo "$work"
mkdir -p "$work/tessdata"
for lang in kor eng; do
  curl -fLsS "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$work/tessdata/$lang.traineddata"
done
export TESSDATA_PREFIX="$work/tessdata"
(cd "$TESSDATA_PREFIX" && sha256sum *.traineddata)
python -m pytest tests/test_domestic.py -q
if test -f offline/packet11-int8.onnx; then
  cp offline/packet11-int8.onnx "$work/"
else
  python -m tools.recheck_quant "$work"
fi
python -m tools.domestic_trial "$work/pdf" "$work" "$work/dev.json" --split dev --download
python -m tools.domestic_trial "$work/pdf" "$work" "$work/eval.json" --split eval --download
python -m tools.domestic_order "$work/pdf" "$work/eval.json" "$work/order.json"
python -m tools.read_domestic forms "$work/pdf/f260"
python -m tools.read_domestic statement "$work/pdf/b1" 7 group 1Q24
```

마지막 두 명령은 저장된 추론을 불러오지 않는다. 원본 PDF에서 f260 첫 면의 `ocr`, b1의 `순영업수익` 아래 `box`와 `confirmed`를 확인한다. 좌표는 PDF 포인트다. 전체 결과는 임시 폴더에 남는다. 배포 ZIP에는 기존 INT8 경계 그래프를 추가했다. Git에서는 재생성 경로를 쓴다.

| 파일 | SHA-256 |
|---|---|
| eng.traineddata | 7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2 |
| kor.traineddata | 6b85e11d9bbf07863b97b3523b1b112844c43e713df8b66418a081fd1060b3b2 |
| packet11-int8.onnx | 481075ee8c888b044bcee9de10737f2d77c3d728b79c41367ab4ba21f6a7dea3 |
