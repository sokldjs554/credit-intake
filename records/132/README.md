# 기업여신 서류 검수 · 배포 10

비공개 사이트 https://credit-packet.ykh13571.chatgpt.site/ 의 배포용 커밋은 8291fdcc9d00868ecaa86eacfffadd477355b3b8이다. 동일한 코드로 /review.html 을 연다. 배포 도구가 성공을 반환했고 소유자만 접근 가능한 상태와 버전 10을 확인했다. 호스팅 미리보기 연결이 시간 초과되어 배포 URL에서 로그인 후 조작하는 시험은 하지 못했다.

## 사용

- 첫 화면은 가상 접수 H02의 저장 기록이다. 3·4쪽에 표시하는 상호 위치 및 쪽 번호 중 일부는 대조용 수동 표시다. 저장된 4쪽 기업번호는 720303과 120303이 충돌해 비워 둔다.
- PDF 열기에서 예제 직접 분석 또는 내 PDF 선택을 사용한다. 20쪽, 25 MiB까지 처리한다. 브라우저 PDF.js 및 한글 Tesseract, 분류·추출 규칙, ONNX Runtime의 MobileNetV3가 동작한다. 최초 묶음은 규칙으로 구성한다. 모델 간 불일치가 있는 경계를 우선 제시하고 모델 분할안 적용은 별도 동작으로 둔다.
- 두 쪽 대조, 서류 묶음, 원문 검수는 한 세션을 공유한다. 수동 경계 수정 시 범위가 달라지는 문서의 검수 및 입력값을 초기화한다. 바로 직전 경계 변경은 되돌릴 수 있다. 입력값 편집, 판정 변경, 유형 변경 또는 VLM 결과 적용 후에는 이전 경계 변경을 취소할 수 없다.
- 판독 근거에서 Qwen 결과를 불러온다. 웹에서는 직접 VLM을 실행하지 않는다. PC 키트에만 로컬 실행 버튼이 있다. Kaggle에는 공개할 수 있는 예제만 사용한다. 결과 JSON에 포함된 원문은 외부에 공개하지 않는다. 분할 PDF는 이미지로 저장된다.
- 더보기에서 기존 7개 예제, 거래 대조 및 모의 등록 화면을 별도 탭으로 연다. 저장 예제 전용 기능이며 새로 올린 PDF는 해당 모의 등록 과정이나 금융기관으로 전송되지 않는다.

## 검증 범위

Chromium 156에서 배포 파일을 격리된 테스트 경로에 직접 연결했다. 휴대폰은 모바일 뷰포트와 터치 에뮬레이션을 사용했다. 실제 휴대폰 및 Safari는 확인하지 못했다.

- stage132.check.log — 1360·390·320·768·1024px에서 원문 확대, 보류, 분리, 병합, 되돌리기, 편집 복원, 필드 근거 위치, 분할 PDF 2쪽 및 JSON 내용, 새 파일 초기화 및 CNN 판독 시험.
- result.json — 1320·390·320·900px. 가상 6쪽에서 다섯 종류의 서류, 이미지와 텍스트 혼합 PDF, 만료일 경고, 충돌, 빈 쪽, 암호, 손상 및 21쪽 거부, 분석 취소와 비우기. 외부 요청과 브라우저 오류 0건.
- full.log 및 full-final.log — 예제 직접 분석을 1360·390px에서 두 차례씩 실행했다. 15쪽 OCR, CNN 14회, 구간 1–3 / 4–5 / 6 / 7–10 / 11 / 12–15를 확인했다. elapsed는 병렬 시험의 영향을 받으며 모델 성능 비교용 측정이 아니다. 합성 자료에서 동작을 확인한 결과다.
- smoke.json — 기존 국내 공개 서식 2쪽을 PC 키트의 Qwen CPU로 직접 판독했다. stage130.check.log의 로컬 요청 연결 시험에는 이 응답을 재사용했다. 별도 공개 PDF의 기존 결과도 연결해 파일 지문과 응답 오류 거부, CNN·규칙 적용 및 초기화를 확인했다. Kaggle GPU는 새로 돌리지 않았다.
- unit.log — 관련 pytest 14건. 모델 정확도나 실금융기관 운영은 평가 범위 밖이다.

## 재현

연구 저장소에서 배포용 dist를 인수로 지정한다. 배포 디렉터리에 기존 예제, 서체와 판독·모델 자산이 필요하다. 테스트에는 Chromium, Python Playwright, PyMuPDF가 필요하다. stage130.check의 work에는 기존의 related.pdf, related.vlm.json이 필요하다. testq가 있으면 해당 실행 결과를 읽으므로 새 Qwen 실행은 별도 작업 폴더를 사용한다.

```sh
python stage132/build.py "$DIST" kit
python -m stage132.check "$DIST" /tmp/review-check
python -m stage132.sample "$DIST"
python tools/check_browser_reader.py "$DIST" /tmp/review-check/result.json
python -m stage130.check "$DIST" "$WORK"
python -m pytest -q tests/test_packet_view.py tests/test_review_app.py tests/test_packet_review.py tests/test_export_packet.py
```

