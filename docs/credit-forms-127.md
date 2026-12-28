# 기업여신 서류 검수 · 견본 127

[데모](https://credit-packet.ykh13571.chatgpt.site/)에서 전체 서류를 열고 각 문서의 ‘추출값’을 선택한다. 금액·상호·날짜를 누르면 해당 쪽 원문이 이동한다. 사이트 소스 bf41ac6, 합성 PDF H02와 그 안의 가상 누리 서류만 별도 다운로드로 제공한다. 고객 정보, 기관 로고, 직인, 인증번호 및 참고 PDF는 포함하지 않았다.

## 참고한 국내 자료와 적용 범위

| 견본 | 직접 확인한 공개 자료 | 적용 판단 |
|---|---|---|
| [기업 여신 신청서](https://credit-packet.ykh13571.chatgpt.site/#application) | 우리은행 [서식자료실](https://spot.wooribank.com/pot/Dream?withyou=CQFNT0048) 23번 [융자상담 및 신청서(기업용)](https://spot.wooribank.com/pot/bbs?cmd=download&BOARD_ID=B00181&ARTICLE_ID=21049&ATTACH_ID=40650), [화성시 운전자금 신청서](https://www.hscity.go.kr/component/file/ND_fileDownload.do?q_fileSn=776630&q_fileId=f845c947-1571-4efa-8128-dc7f927289f6) 15쪽, [고령군 신청서](http://goryeong.go.kr/front/downFile.do?BRD_ID=1019&IDX_FI=186948) 10쪽 | 우리은행 결재란, 여신 과목·기한·상환 재원, 지자체 서식의 신청인 정보와 담보·용도 선택란을 반영했다. 신청서·거래 조건·집행계획은 데모용 3쪽 구성이다. |
| [법인 사업자등록증](https://credit-packet.ykh13571.chatgpt.site/#business) | [부가가치세법 시행규칙 제9조 제4항](https://law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lspttninfSeq=186093)의 법인사업자용 제7호서식(2), [한국대학교육협의회](https://hrd.kcue.or.kr/board/download/notice/6205/file/1/9826), [한국전기기술인협회](https://www.keea.or.kr/head/files/download.jsp?path=/pds/&O_FILE=business_license.pdf), [국립목포대](https://mnucivil.mokpo.ac.kr/bbs/mnucivil/1449/224257/download.do)의 공개 증서 배치 | 법인·본점 구분, 등록번호, 개업일, 사업장과 본점, 업태와 종목을 분리했다. 상호는 기존 대조 필드 이름을 유지했다. 마스킹한 등록번호와 6자리 내부 기업번호는 별개다. |
| [국세 납세증명서](https://credit-packet.ykh13571.chatgpt.site/#tax) | [국세징수법 시행규칙 별지 제94호](https://law.go.kr/flDownload.do?gubun=&flSeq=97932447), [국세징수법 시행령 제96조](https://www.law.go.kr/LSW/lsLinkProc.do?lsNm=%EA%B5%AD%EC%84%B8%EC%A7%95%EC%88%98%EB%B2%95%20%EC%8B%9C%ED%96%89%EB%A0%B9&joNo=009600&mode=11) | 납세자, 사용 목적, 유효기간, 연장·유예 및 물적납세의무 관련 내역을 구분했다. 기간은 기존 만료 예외를 시험하기 위한 설정이다. 증명서 발급이나 유효기간 산정 업무를 구현하지 않았다. |
| [재무제표](https://credit-packet.ykh13571.chatgpt.site/#closing) | [법인세법 시행규칙 제3호의2(1)](https://www.law.go.kr/LSW/flDownload.do?gubun=&flSeq=168517267&bylClsCd=110202) 일반법인용 표준재무상태표 1~3쪽, [공개 감사보고서 참고 기록](statement-126.md) | 표준재무상태표의 해당 계정 코드와 공개 결산서의 비교 표시를 결합했다. 결산 요약에서 이익잉여금 변동을 검산한다. 코드 284는 비유동부채 합계이며 장기차입금만 있음을 주석에 적었다. 원 단위 법정 신고서와 달리 본표는 천원 단위인 요약본이다. |

하나은행 약정서와 정부24 안내 페이지는 직접 접속에 실패해 위 표의 근거에서 제외했다. 이 견본은 발급·제출할 수 없다.

## 실제 처리와 한계

- tools/credit_forms.py가 합성 양식을 그린다. serving/print_zones.py는 제목 OCR 판정에 따라 서로 다른 판독 좌표를 적용한다. 외부 PDF에는 이 경로가 적용되지 않는다. 판독 창에는 실제 PDF의 픽셀만 넣고, 항목명의 옅은 배경을 흰색으로 정리한다. 사업자등록증의 대조용 문구는 숫자 칸에서 제외한다.
- 기존 실험은 보존했다. records/ui-127에 재학습 결과가 있다. 합성 학습 6묶음 30문서로 ResNet-18 뒤의 분류층만 80회 갱신했다. 별도 합성 7묶음 93쪽 중 H06은 쪽 번호가 없어 보류했다. 나머지 31개 문서의 종류를 확정했다. 타사 혼입·기간 만료·단위 누락 등은 별도 규칙이 차단한다. H07과 N01만 모의 등록됐다.
- 웹과 ZIP은 저장된 출력이다. 로컬 CPU에서만 새 분석을 실행한다. 첫 쪽의 지정 필드와 본표 금액에 OCR을 적용한다. 체크 표시, 주소, 결재란, 부속 계획서 본문은 검수용 원문이다. 재무 계정명은 고정 서식 순서를 따른다. 숫자 888칸과 대시 180칸은 기존 템플릿 회귀 검사다. 실제 은행 고객 자료에서의 일반화 근거로 사용할 수 없다.
- Chromium에서 데모 내 4종 직접 링크와 재무·거래 표를 각각 6개 화면 폭으로 확인했다. 1320px 및 390px에서는 오프라인과 로컬 서버로 107개 원문 연결과 예외 경로를 검사했다. 호스팅 미리보기는 릴레이 시간 초과로 브라우저 확인이 제한됐다.

## 재현 명령

기존 모델 캐시 CACHE, 한국어 OCR 가중치 폴더 LANG_DIR, Tesseract, Noto Sans 및 Serif CJK, Chromium과 Playwright가 필요하다. 생성용 폴더는 새 경로를 지정한다.

```bash
python -m tools.refresh_print "$CACHE" "$LANG_DIR" local/forms127 --pdf-only
python -m tools.package_view local/forms127 local/index127.html
python -m tools.check_print_view local/forms127 local/index127.html
python -m tools.check_form_view local/index127.html
python -m tools.check_statement_view local/index127.html
python -m tools.package_forms local/forms127 local/index127.html local/export127
python -m pytest -q tests/test_form_windows.py tests/test_review_app.py tests/test_review41.py tests/test_review44.py tests/test_packet_view.py tests/test_print_edition.py tests/test_statement_tables.py
OMP_THREAD_LIMIT=1 python -m tools.refresh_print "$CACHE" "$LANG_DIR" local/rerun127 --out local/records127
python -m webapp.server "$CACHE" "$LANG_DIR" local/forms127 --port 8897
```

로컬 서버가 실행되는 동안 다른 터미널에서 기존 외부 PDF 시험 파일을 EXTERNAL에 지정해 통합 검사를 실행한다.

```bash
python -m tools.check_web_ui http://127.0.0.1:8897 local/forms127 local/index127.html "$EXTERNAL" local/results127
```
