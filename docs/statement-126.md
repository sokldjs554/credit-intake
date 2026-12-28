# 기업여신 데모의 재무제표와 거래내역

본인 전용 사이트의 [재무제표](https://credit-packet.ykh13571.chatgpt.site/#financial)와 [거래내역](https://credit-packet.ykh13571.chatgpt.site/#account)은 합성 PDF H02에서 시작한다. 전체 서류에서도 해당 쪽을 선택할 수 있다. 표의 당기 또는 전기 숫자를 선택하면 원문이 해당 위치로 이동하고 하단 식이 선택한 회계연도를 따른다. 금액은 재무제표에서 천원, 계좌에서 원 단위다.

## 서식을 정한 근거

- [포스코 별도재무제표](https://posco.co.kr/docs/kor7/jsp/resources/file/ir/POSCO_separate_FY24.pdf)와 [한겨레신문 재무제표](https://img.hani.co.kr/section-image/24/notice/hankyoreh_financial_statements.pdf)의 본표에서 기간 제목, 비교 열, 금액 단위와 소계의 시각적 위계를 확인했다. 재무상태표에는 기준일을, 손익계산서와 현금흐름표에는 회계기간을 썼다. 지출과 현금 감소는 괄호로 표시했다.
- [삼익THK 별도 감사보고서](https://samickthk.co.kr/fileview/320/%EC%A0%9C61%EA%B8%B0+%EA%B0%90%EC%82%AC%EB%B3%B4%EA%B3%A0%EC%84%9C%28%EB%B3%84%EB%8F%84%29.pdf)의 PDF 텍스트에서 본표 구성과 항목을 추가로 확인했다. 제조업 여신 예제에 필요한 매출채권, 재고자산, 유형자산과 차입 내역을 남겼다. 회사명과 수치는 합성했다. 주석과 자본변동표를 포함하는 감사보고서 원본과는 범위가 다르다.
- [거래내역서 안내](https://accountinglab.kr/bank-transaction-history-statement)를 참고해 기간, 거래일, 적요, 출금, 입금, 거래 후 잔액을 묶었다. 30건을 10건씩 나누고 이월액과 다음 쪽 잔액을 연결했다. 대조 화면의 순번은 행 위치다.
- [추가 결산자료](http://www.kahpe.or.kr/bbs/file/download/4837b9c9-4c94-4fc1-88ae-772352f22386)와 [남동구 공고 첨부](https://www.namdong.go.kr/support/bbs/bbsMsgFileDown.do?bcd=namdong_pub&msg_seq=672&fileno=2)는 접속에 실패해 참고 근거에서 제외했다.

## 검증 범위

tools/statement_data.py에서 두 회계연도의 거래와 금액을 만든다. tests/test_statement_tables.py에서 자산과 부채·자본, 당기순이익과 이익잉여금 변동, 감가상각과 유형자산, 기말현금과 재무상태표 현금, 거래별 잔액 및 자금 사용 계획 합계를 검산한다.

serving/statement_reader.py는 PDF 해시를 확인한 뒤 분류된 문서의 고정 칸을 잘라 Tesseract로 판독한다. 열 안에서 누락된 값이 뒷행을 밀지 않도록 단어의 세로 위치를 사용한다. 괄호 음수와 천 단위 구분을 검사하고 모호한 값은 보류한다. 거래가 없는 칸의 대시는 획의 크기로 구분한다. 계정과목은 서식 순서로 지정한다. 원장 정답은 테스트에서만 대조한다. 표를 읽은 결과는 자동 등록 조건에 포함하지 않는다.

- records/ui-126/에 새 PDF 7묶음, 93쪽의 판독 기록과 분류기 학습 로그를 보관한다. 훈련용 합성 6묶음 30문서는 별도다. 6개 검수 예제에서 재무제표 528개, 계좌 금액 360개, 대시 180개가 일치했다. H06은 쪽 번호 문제로 표 추출 전에 보류했다. 같은 서식을 반복한 합성 검산이므로 실제 고객 자료나 새로운 양식에서의 인식률로 해석할 수 없다.
- 사이트와 오프라인 HTML은 저장된 결과를 사용한다. 로컬 서버에서 동일한 합성 PDF를 분석할 때만 이 서식용 표 판독을 수행한다.
- Sites 배포 소스 421381b, 합성 PDF H02 SHA-256 f23a5da61d42782e8216ff09bf1eb5a62235db3e6f0a9115e9aa2fcb73971579.

## 실행

기존 프로젝트의 모델 캐시와 언어 데이터 경로를 CACHE와 LANG_DIR에 지정한다. 기존 기록을 그대로 확인하려면 아래 순서로 실행한다. PDF를 생성하는 디렉터리는 새 경로여야 한다. Chromium과 Python Playwright가 필요하다.

```bash
python -m pytest -q tests/test_review_app.py tests/test_review41.py tests/test_review44.py tests/test_packet_view.py tests/test_print_edition.py tests/test_statement_tables.py
python -m tools.refresh_print "$CACHE" "$LANG_DIR" local/packets126 --pdf-only
python -m tools.package_view local/packets126 local/126.html
python -m tools.check_print_view local/packets126 local/126.html
python -m tools.check_statement_view local/126.html
```

실제 분류기 학습과 OCR을 재실행할 때는 별도 출력 경로를 사용한다.

```bash
OMP_THREAD_LIMIT=1 python -m tools.refresh_print "$CACHE" "$LANG_DIR" local/replay126 --out local/records126
```
