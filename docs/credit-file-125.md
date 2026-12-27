# 기업여신 서류 검수 데모

## 검수자의 첫 판단

가상 누리의 신청서 2건이 포함된 15쪽 합성 접수 건을 연다. 4쪽 신청서 B의 상호 ‘가상 바다’에 먼저 초점을 둔다. 대조표의 ‘가상 누리’를 누르면 6쪽 사업자등록증이 열리고, 다시 ‘가상 바다’를 누르면 4쪽으로 돌아온다. 대표자는 두 문서에서 같으므로 상호를 따로 확인해야 한다.

- ‘판독 보류’는 4쪽 기업번호를 서로 다른 배율에서 720303과 120303으로 읽은 결과다. 문서의 인쇄 숫자와 판독한 값을 구별한다.
- 신청서 A를 선택하면 1쪽과 6쪽의 세 항목이 모두 일치한다. A를 분리하면 B가 남아 보류된다. B를 분리하면 남은 5건이 검사를 통과한다. 선택한 신청서는 별도로 보관하고 원문의 쪽 순서를 유지한다.
- 저장판은 기존 합성 PDF 7건의 추론 기록과 두 가지 분리 결과를 사용한다. 브라우저에서 모델을 실행하거나 실제 금융기관으로 전송하지 않는다. 로컬 서버에서는 검수 도구에서 예제 직접 분석을 선택할 수 있다. 등록은 검수자가 대조를 확인한 뒤 로컬 모의 전산에만 허용된다.
- 전체 서류에서는 분할 범위, 원문 확대에서는 해당 쪽의 판독 근거, 처리 이력에서는 전송 차단 사유를 확인한다. 관련 실험 데이터는 검수 도구에서 열 수 있다.

## 이번에 새로 조사한 화면

다른 업종에서 공유받은 접속 확인용 링크는 설계 근거에서 제외했다. 금융 심사, 국내 업무 결재, 개인 개발자의 대출 분석 도구에서 실제로 확인한 범위만 적었다.

| 사례 | 확인한 범위 | 선택한 방식 |
|---|---|---|
| [하이퍼이지 기업 여신 심사](https://hyperez.io/case-studies/capital-credit-review-agent) | 공개 사례에서 수치 대조 후 맞지 않는 값과 확인할 항목을 구분하는 절차를 읽었다. 고객사 내부 화면은 확인하지 못했다. | 상호 불일치와 숫자 판독 보류를 별개로 보여준다. |
| [WEHAGO 결재진행함](https://wehagohelp.zendesk.com/hc/ko/articles/360000522482--%EC%A0%84%EC%9E%90%EA%B2%B0%EC%9E%AC-%EA%B2%B0%EC%9E%AC%EC%83%81%EC%8B%A0-%EA%B2%B0%EC%9E%AC%EC%A7%84%ED%96%89%ED%95%A8) | 도움말 화면에서 상태 필터와 상세 정보로 이어지는 목록을 확인했다. | 한 건의 처리 이력과 해당 건의 원문을 분리해 필요한 때에만 연다. |
| [미니ERP 전자결재](https://minierp.ai/guide/approval) | 가이드에서 승인 절차와 상태별 건수 요약을 확인했다. | 검수 대상의 상태를 제목 위에 놓고 조치할 대상을 아래에서 선택한다. |
| [Loan File Assistant](https://loan-file-assistant.vercel.app) | 공개 샘플에서 첫 거래의 담보가치 대비 대출 비율 73.1%가 한도 70%를 넘는 경고를 확인했다. 두 번째 예제로 바꾸자 65.7%와 이상 없음이 보였다. | 예제를 바꾸면 이전 건의 경고와 문서 위치를 지우고 해당 건의 판정과 근거를 함께 연다. |
| [PropertyIQ](https://ky-gray-portfolio.vercel.app/propertyiq) | 개인 포트폴리오의 화면 갤러리를 열어 숫자 계산 이력과 출처를 보여 주는 구성을 살펴봤다. 실제 모델을 실행하지 않았다. | 각 숫자에서 원문으로 이동할 수 있게 하고 세부 판독 기록은 확대 창으로 옮겼다. |
| [Wagoo](https://wagoo.ai/docs/underwriting) | 공개 가이드에서 거래 목록, 업로드 후 처리 단계와 화면 예시를 확인했다. | 저장 결과와 직접 분석의 실행 상태를 구별한다. |
| [Aloan](https://aloan.ai/solutions/commercial-loan-origination-software) | 서비스 소개에서 여신 검토 메모와 금액별 출처 페이지를 확인했다. | 페이지 번호를 대조표 머리글에 포함했다. |

[Block Gemini](https://blockgemini.com/finance-credit)는 HTTP 404로 화면을 확인할 수 없었다. 다른 제품의 회사명, 로고, UI 캡처는 배포본에 포함하지 않았다.

## 재현

기존 개발 환경에서 123판 합성 PDF 디렉터리를 SAMPLES로 지정한다. LOCAL_URL은 로컬 검수 서버 주소이며 EXTERNAL_PDF는 별도의 공개 테스트 PDF 경로다.

```sh
python -m tools.package_view "$SAMPLES" index.html
python -m tools.check_print_view "$SAMPLES" index.html
python -m tools.check_web_ui "$LOCAL_URL" "$SAMPLES" index.html "$EXTERNAL_PDF" ui-check
python -m pytest -q tests/test_review_app.py tests/test_review41.py tests/test_review44.py tests/test_packet_view.py tests/test_print_edition.py
```

UI 검사는 저장판과 로컬 서버를 데스크톱 및 모바일 크기의 Chromium에서 실행한다. 대조표의 여섯 값과 원문 좌표, 분리 결과 두 가지, 7건의 페이지 목록과 필드, 로컬 분석과 등록, 파일 교체와 오류 복구를 확인한다. 모델과 평가 표본은 그대로 유지했다.
