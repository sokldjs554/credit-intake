# 기업여신 검수 화면 · 로컬 수정본 134

기준은 5d0a55d의 비공개 데모 v10이다. 기존 호스팅과 기본 브랜치는 변경하지 않았다.

- 처음에는 가상 신청서의 저장된 판독을 연다. 충돌 항목을 먼저 찾고 원문 근거와 선택지를 보여준다. 충돌을 풀지 않거나 잘못된 형식의 값을 입력하면 검수 완료를 막는다. 선택한 값의 진위는 검수자가 판단한다. 다른 서류와의 불일치 등 경고는 확인 후 완료할 수 있으며 결과 JSON에도 남긴다.
- 서류 구성에서 두 쪽을 대조한다. 분리 또는 연결 유지와 상태 변경을 구별한다. 직접 결정하거나 보류한 경계는 전체 모델 적용 대상에서 제외한다. 범위를 바꾸는 경우 편집값 초기화 경고와 직전 작업 되돌리기를 유지했다.
- 분석 상세는 저장된 기록, 직접 분석, 별도 국내 서식 실험을 구분한다. 글자 인식과 분류·추출 방법, 최초 결과까지의 처리 시간 및 페이지 쌍별 CNN 시간을 구분한다. 직접 분석은 PDF.js, 필요한 쪽의 Tesseract, 텍스트 규칙, 다쪽 문서의 ONNX Runtime Web 경계 판독을 사용한다. 브라우저에서 Qwen 가중치를 실행하지 않는다. 서류 검수는 금융기관 등록과 연결되지 않는다.
- 날짜나 잔액 등 근거가 없는 필드는 빈칸을 유지한다. 보류는 서류 단위이며 경계 보류는 별도 기록이다. 저장 예제에서 기업번호는 검수자가 최초로 선택하거나 입력하기 전까지 비어 있다.

## 검증

- ui134.log · Chromium 5개 화면 크기. 원문 확인, 서류 이동, 보류, 분리·병합·복구, 후보 선택, 잘못된 기업번호 거부, 편집·내보내기, 새 PDF에서 기존 상태 초기화, 모델과 수동 판정 분리.
- reader134b.json · 4개 화면 크기. 텍스트·스캔 혼합 PDF, 빈 문서, 만료일, 금액 충돌, 암호, 손상, 21쪽, 취소 및 초기화. 브라우저 오류 및 외부 요청 0건.
- sample134b.log · 가상 15쪽 직접 분석. 1360px와 390px에서 OCR 15쪽, CNN 14개, 서류 6건. 병렬 실행으로 처리 시간은 성능 비교 근거에서 제외한다.
- models134.log · 기존 Qwen 응답 연결, 틀린 파일·누락·불일치 거부, 일괄 적용, 새 파일 초기화. 로컬 POST 시험은 이전 CPU 결과를 재사용했다. GPU 및 신규 VLM 추론은 수행하지 않았다.
- unit134.log · 기존 관련 pytest 14건 통과.
- 마지막 모바일 확대율 조정 후 최종 ZIP을 풀어 검사했다. marks134.log는 5개 너비에서 5개 항목의 전체 강조 영역이 보이는지 측정했다. zip134.log는 실제 루프백 서버에서 합성 6쪽 PDF를 올리고 스캔 쪽 OCR, CNN 판정 5곳, 서류 5건과 PC 키트 압축 검사를 확인한 기록이다.
- Linux Chromium 156과 모바일 터치 에뮬레이션을 사용했다. 실기기, macOS·Windows 실행기 및 Safari는 미검증이다. 모델 정확도에 대한 새 실험은 수행하지 않았다.

## 재현 방법

기존 v10 정적 자산 폴더를 DIST로 지정한다. 원본 자산에 덮어쓰지 않도록 복사본을 사용한다. 브라우저 시험에는 Python Playwright, PyMuPDF, Chromium이 필요하다. VLM 연결 시험은 별도로 보관한 이전 응답과 대응 PDF를 사용한다.

```sh
python stage134/package.py "$DIST" credit-review-134.zip
python -m stage134.check credit-review-134.zip
python -m stage134.marks credit-review-134.zip
D=$(mktemp -d)
cp -RL "$DIST" "$D/site"
python stage132/build.py "$D/site" kit
python -m stage132.check "$D/site" "$D/out"
python -m stage132.sample "$D/site"
python tools/check_browser_reader.py "$D/site" "$D/reader.json"
python -m stage130.check "$D/site" "$WORK"
python -m pytest -q tests/test_packet_view.py tests/test_review_app.py tests/test_packet_review.py tests/test_export_packet.py
```
