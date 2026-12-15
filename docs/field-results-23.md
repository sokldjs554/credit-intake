# 23 · 공개 재무자료에서 항목과 금액을 함께 검증한 결과

**항목 분류는 개선됐고 숫자 오독은 남았다.** 기존 여신 접수의 고정 셀 방식은 외부 양식을 지원하지 않는다. 이번 비교의 기준은 별도로 만든 합성 사전학습 모델이다. 실험은 기존 웹과 분리했다. 지원자가 제출한 1~20단계 코드에 이어 이번 모델, 자료 정리, 실험 및 문서는 Codex가 작업했다.

## 무엇을 고정했나

- [설계와 정답 기준](financial-protocol.md) · [원본 URL, SHA-256, 좌표와 값](../records/23/sheets.json) · [공개 자료](https://www.woorifg.com/kor/investor/ir/earnings-announcement/list.do). PDF 원문·이미지와 전체 OCR 로그는 미포함. 공개 열람 자료를 국소 평가에 사용했으며 재배포나 상업적 학습 권한을 전제하지 않았다.
- 정답과 채점 기준은 677a22a, 모델 및 평가 코드는 348df56, 결과는 2e2d85c에 기록했다. 처음 두 커밋은 로컬에서 작성자 표기만 Codex로 정정하면서 ID가 바뀌었다. 정정 전후 파일 트리는 같다.
- 우리금융그룹 국문 실적 PDF 19개에서 분기별 그룹 연결손익계산서 한 쪽을 지정했다. 2024년 3분기~2026년 3분기 9개는 개발, 2022년 1분기~2024년 2분기 10개는 평가다. 동일 기관이고 누적 기간과 양식이 겹친다. 한 사람이 독립 검수한 정답은 아니며 Codex가 원문을 보고 기록했다. 전체 PDF에서 대상 표를 찾는 성능, 타 은행과 실제 고객 여신 서류 성능은 알 수 없다.
- [레이아웃·KIE CNN](../models/finance_cells.py)은 각각 Conv 3개와 선형 분류기로 구성했다. [판독](../serving/financial.py)은 가로 A4의 정해진 왼쪽 범위에서 잉크 투영으로 행과 첫 수치 영역을 제안한다. 레이아웃 모델은 제안 영역의 금액 셀 여부, KIE 모델은 행 이름의 4개 범주를 분류한다. 왼쪽 첫 열과 같은 행의 연결은 규칙이다. 전체 페이지 탐지와 OCR 엔진 학습은 포함하지 않는다. 부호·통화·결측치가 있는 일반 장부에는 쓰지 않는다.
- [학습](../tools/train_finance.py)은 모델당 합성 글자 512개로 5 epoch를 진행한 후 가중치를 불러와 합성 1,600개로 6 epoch 전층을 업데이트했다. Noto Sans CJK, 크기·굵기·농도·자간·저해상도·번짐과 헤더 예시 변경. AdamW, 배치 32, 교차 엔트로피, 학습률 0.003 → 0.0015, 시드 2301. 데이터 양과 학습 횟수도 달라 개별 보강의 인과 효과는 분리하지 않았다. [손실](../records/23/models/train.json) · [동일 환경에서 다시 학습한 파일과 평가 JSON의 해시](../records/23/repeat.json).
- 레이아웃 점수 0.60, 항목 점수 0.65 미만 또는 중복 행, 유효하지 않은 OCR 값은 보류한다. 값과 원문 위치를 모두 채점한다. 원시 box는 상단 60pt를 뺀 후 2.8배 픽셀이며 정답 중심은 1.4배다. [단건 실행](../tools/read_statement.py)은 PDF 원본 좌표도 반환한다. 제안 영역과 행 점수가 높아도 숫자를 잘못 읽을 수 있어 결과에 항상 eligible_for_registration=false를 둔다.

## 모델별 효과

[개발 원시 기록](../records/23/dev.json) · [평가 원시 기록](../records/23/evaluation.json) · [채점 코드](../tools/finance_trial.py). 키의 앞은 레이아웃, 뒤는 KIE다.

| 평가 10개 | 오기입 | 세 칸 모두 정답 | 정답 | 보류 | 위치 검출 | 위치와 항목 일치 |
|---|---:|---:|---:|---:|---:|---:|
| base-base | 2 | 0 | 10 | 18 | 29 | 12 |
| tuned-base | 2 | 0 | 10 | 18 | 29 | 12 |
| base-tuned | 2 | 3 | 23 | 5 | 29 | 25 |
| tuned-tuned | 2 | 3 | 23 | 5 | 29 | 25 |

- 개발 27칸 정답은 23 → 27, 헤더를 금액으로 분류한 문서는 5 → 0이다. 평가에서는 헤더 오인이 양쪽 모두 0으로 레이아웃 개선이 재현되지 않았다. 표제행을 아예 제안하지 않은 경우도 0으로 계산한다.
- b1과 b5에서 순영업수익 2,549 → 2,949와 2,551 → 2,001의 OCR 오류가 남았다. 단위는 십억원이다. b4는 611의 레이아웃 점수 0.295, b6~b9는 비이자이익의 항목 점수 0.514로 보류했다. 평가를 보고 재조정하지 않았다.
- [국내 병합 실험](../records/23/ir-boundaries.json)에서는 우리금융그룹·삼성전자·네이버 [원문 24개](../records/23/packets.json) 중 참고용 6개 외 18개 앞부분을 6묶음 72쪽으로 재구성했다. 336×470 여백 패딩과 래스터화를 거쳤다. [비교 방식](../tools/ir_boundaries.py)은 48×64 RGB 벡터의 평균을 빼고 단위 길이로 정규화해 표지·본문 예시와 내적한다. 기존 INT8은 경계 12곳 중 0, 과분할 0, 완전 분할 0묶음, 모두 검수행이다. 최근접 비교는 12곳 중 12, 과분할 18, 완전 분할 1묶음이다. 같은 발행처 3묶음에서 과분할 13, 서로 다른 발행처에서 5였다. 이 방식으로 자동 분할하지 않는다.

## 재현

[기존 CPU 환경](review-app.md)의 Python 3.12, Tesseract eng, Noto CJK와 패키지를 사용한다. PDF 렌더링에는 PyMuPDF 1.26.6을 별도로 설치한다. 아래 명령은 저장소 루트에서 실행한다. 외부 다운로드는 로컬 임시 폴더에서만 수행한다. 게시처가 파일을 바꾸면 해시 검사에서 중단된다.

```bash
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
work=$(mktemp -d)
unset OMP_THREAD_LIMIT
python -m tools.train_finance "$work/models"
export OMP_THREAD_LIMIT=1
python -m tools.finance_trial "$work/ir" dev "$work/dev.json" --weights "$work/models" --download
python -m tools.finance_trial "$work/ir" evaluation "$work/evaluation.json" --weights "$work/models" --download
python -m tools.read_statement "$work/ir/b1" 7 > "$work/single.json"
python -m tools.recheck_quant "$work"
python -m tools.ir_boundaries "$work/ir" "$work" "$work/boundaries.json" --download
python -m pytest tests -q
```

기존 체크포인트로만 검사할 때는 학습과 --weights 인자를 생략한다. 원본 사이트가 차단되면 목록 URL에서 받아 해시가 같은 파일만 해당 key 이름으로 저장한다. [추론 환경별 측정](serving-23.md)과 [프로젝트 범위](../README.md)도 별도로 정리했다.
