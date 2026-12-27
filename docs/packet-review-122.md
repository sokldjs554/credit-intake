# 여신 서류 검수 · 접수 건별 대조

## 1분 안에 확인하기

ZIP을 풀고 `credit-packet.html`을 Chrome에서 연다. 7건 모두 합성된 서류와 저장된 분석 결과다. 인터넷이나 GPU 없이 살펴볼 수 있다.

1. **H07 기업번호 대조**에서 오른쪽 표의 거래내역서를 누른다. 10쪽의 강조된 원문과 표의 확대 이미지를 대조한다. 한국어 OCR은 4개 서류의 첫 자리를 모두 3으로 오독했다. 숫자 재판독 결과는 모두 8이다. 여러 서류에서 같은 값이 나와도 틀릴 수 있다.
2. **추출 필드**에서 신청서의 신청금액을 선택하고 원문 단위를 확인한다. **분할 근거**에서 2→3쪽과 3→4쪽의 판단을 비교한다. **처리 이력**은 저장된 모의 전산 처리와 JSON을 보여준다.
3. **H06 쪽 번호 가림**에서는 6쪽 하단을 확인한다. 경계를 검증하지 못하면 추출과 등록을 차단한다. **N05 타사 등록증**에서는 판독이 엇갈린 번호를 보류한다. 실제 혼입 원인을 자동 식별했다는 뜻은 아니다.
4. **실험 기록**에서 충청대학교 8→9쪽을 확인한다. 121단계의 후속 후보는 원본 49곳에서 오류를 9건에서 7건으로 줄였지만 이 경계에서는 누락이 남았고 검수 표시까지 사라졌다. 해당 후보는 연구 기록에서만 비교한다.

## 설계 근거

- [DocFlow IDP](https://github.com/pntrungbk15/docflow-idp)의 공개 화면은 연속 페이지와 새 서류를 한눈에 구별한다. 여기서는 상단에 13쪽을 다섯 묶음으로 배치하고 문서명과 범위를 적었다.
- [Fieldry](https://fieldry.io/demo/bank-statements-lending/)에서 필드와 원문이 함께 강조되는 방식을 참고했다. 같은 번호가 반복된 네 곳의 원문 조각을 한 표에 놓고 행을 누르면 해당 페이지로 이동하게 했다.
- [DEEP Parser](https://koreadeep.com/ko/platform/parser)에서 같은 문서를 유지하며 출력을 전환하는 방식을 참고했다. [DEEP Ops](https://koreadeep.com/ko/platform/ops)에서 본 정보 추출과 결과 확인의 구분을 검수 사유와 모의 전산 이력에 적용했다.
- 크림색 바탕에 주황색으로 선택 위치를 표시한다. 서류 묶음 색과 별도로 문서 이름, 페이지 범위, 선택 테두리를 쓴다. 합성 PDF의 원문 색은 유지했다.

## 소스 적용과 검증

기준 커밋 `11fc71e`. ZIP의 `changes.patch`는 기존 프로젝트에서 적용할 변경분이다. 독립 실행용 HTML 외에 웹 소스와 테스트, 검증 기록을 함께 넣었다. 모델과 전체 서버 의존성은 기존 프로젝트가 필요하다. 이미 122 변경이 적용된 브랜치에는 패치를 다시 적용하지 않는다.

```bash
git apply --check /path/to/changes.patch
git apply /path/to/changes.patch
python -m pytest tests/test_review_app.py tests/test_review41.py tests/test_review44.py tests/test_packet_view.py -q
```

로컬 CPU 환경과 합성 PDF는 기존 저장소 `docs/review-app.md`의 실행 절차로 준비한다. 서버 실행 후 다른 터미널에서 같은 환경을 사용한다. `outside.pdf`는 지원 양식이 아닌 비민감 1~20쪽 PDF를 사용한다.

```bash
python -m tools.package_view samples credit-packet.html
python -m tools.check_web_ui http://127.0.0.1:8840 samples credit-packet.html outside.pdf local/ui-122
```

- Chromium에서 1320·390px로 오프라인과 서버 모드를 확인했다. 각 조건에서 기업번호 근거 4곳과 추출 필드 107개를 선택하고 원문 좌표와 잘라낸 이미지를 확인했다. 320·768·1440px는 오프라인으로 추가 확인했다. 실제 휴대폰 기기 검증은 하지 않았다.
- 로컬 서버에서 H02 혼입 격리와 재검사, H07 PDF 업로드와 분할 저장, 모의 등록 후 DB 1행, H06 및 외부 문서 등록 차단, 손상 파일·21쪽 거부, 예제 복귀를 확인했다. 외부 PDF는 분할 후보까지만 제공한다.
- `records/ui-122/`의 브라우저 기록과 `tests/test_packet_view.py`를 참조한다. 모델 학습과 실험 수치는 변경하지 않았다. 새 화면의 상호작용 검증은 OCR 정답률 측정과 구분한다. 실제 고객 서류나 금융사 전산망을 사용하지 않았다.
