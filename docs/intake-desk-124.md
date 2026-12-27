# 여신 서류 검수 데모

## 처음 여는 접수 건

합성 PDF H02는 15쪽이며 신청서가 두 건이다. 6쪽 등록증의 상호를 1쪽과 4쪽에 대조한다. 가상 누리의 신청서 A를 분리하면 가상 바다의 신청서 B가 남아 보류된다. B를 분리하면 남은 다섯 서류가 검사를 통과한다. 분리는 별도 보관을 뜻하며 원문 쪽은 유지한다. 대표자는 이 예제에서 동일하며 대조만으로 두 기업을 구별할 수 없다. 판독이 보류된 기업번호는 원문 숫자가 보여도 확정값으로 쓰지 않는다.

- 사이트와 내려받은 HTML은 예제 7건의 저장 결과를 사용한다. 두 선택의 결과는 `webapp.server.example`에서 각각 원래 판독의 사본에 `validate_quarantine`을 적용해 만든다. 모의 등록도 실행하지 않는다.
- 로컬 Python 서버에서 검수 도구의 ‘예제 직접 분석’을 선택하면 CPU로 판독한다. 검사 통과 후 처리 이력에서 대조 여부를 확인해야 로컬 모의 등록이 열린다. 외부 PDF는 분할 후보 확인만 가능하다.
- 원문 확대 시 선택한 행을 화면 가운데로 이동한다. 전체 서류에서 쪽을 선택하거나 방향키로 이동한다. 실험 기록은 검수 도구 안에 분리했다. 모델, 입력 PDF, 정답과 기존 판독 기록은 그대로 유지했다.

## 화면 설계에 참고한 사례

공개 페이지 18개를 살펴보고 아래 화면을 중심으로 동작과 정보 순서를 정했다. 각 제품의 인식 성능을 시험한 적은 없다.

| 출처 | 확인한 범위 | 반영한 판단 |
|---|---|---|
| [HATS 체험](https://hats.humuson.com/try) · [평가 가이드](https://hats.humuson.com/guide/evaluation/ai-review) | 체험 세션에서 지원자 평가의 이견·미평가 필터, 채용현황 보드, 통계 화면을 열었다. | 첫 접수에 판단할 일을 하나 주고 상세 목록과 이력을 다른 탭에 둔다. |
| [C-node 계약서 검토](https://c-node.com/check-contract) | 국내 서비스 소개에 실린 업로드 화면을 확인했다. | 제출 자료가 없는 방문자도 바로 검수할 수 있게 예제를 먼저 연다. |
| [Nutrient 주택대출 검토](https://nutrient.io/demos/mortgage-income-check) | 소득 및 고용 근거가 다른 예시가 보였다. 특정 급여명세서 링크의 클릭은 시간 초과였다. | 불일치를 원문과 함께 보여주고 조치 후에 남은 서류를 확인한다. |
| [MarvelousUI Cross-Check](https://marvelous-ui.com/components/cross-check) | 신원 자료 세 종을 대조하는 컴포넌트 미리보기를 관찰했다. | 기준 문서와 후보 두 건의 같은 항목을 같은 높이에 놓고 상태를 글자로도 쓴다. |
| [Lendlens](https://prscloudtech.com/portfolio/lendlens-mortgage-document-ai/live) | 샘플 기반 디자인 사례에서 원문 옆 필드 목록을 확인했다. | 펼친 원문에서는 항목을 클릭해 위치를 찾게 한다. |
| [invoice-intel](https://invoice-intel-five.vercel.app/) | 개인 프로젝트의 합성 송장 결과와 인용 구간 강조 시연을 읽었다. | 원문 좌표와 선택 항목을 연결하고, 저장된 결과임을 지속 표시한다. |
| [Proofavo](https://proofavo.com/tools/compare-pdf) | 예제 비교를 실행해 차이가 있는 두 쪽과 표시 방식을 확인했다. | 전체 서류에서 원하는 쪽으로 바로 들어간다. |
| [GSTMatch](https://gstmatch-six.vercel.app/) | 샘플 보고서를 열어 거래 목록과 페이지 이동을 확인했다. | 목록은 전체 서류에서 탐색하고 개별 건을 먼저 보여준다. |

[Draftable](https://www.draftable.com/compare)은 내부 비교 도구가 로딩 상태에 머물러 조작 근거에서 제외했다.

## 확인 방법

기존 인쇄 서식 7건의 입력 폴더를 `SAMPLES`로 지정한다. 기존 데모 환경과 서버가 준비된 상태에서 실행한다.

```sh
python -m tools.package_view "$SAMPLES" index.html
python -m tools.check_print_view "$SAMPLES" index.html
python -m tools.check_web_ui "$LOCAL_URL" "$SAMPLES" index.html "$EXTERNAL_PDF" ui-check
python -m pytest -q tests/test_review_app.py tests/test_review41.py tests/test_review44.py tests/test_packet_view.py tests/test_print_edition.py
```

`EXTERNAL_PDF`는 분할만 허용할 공개 테스트 PDF 경로다. 브라우저 검사는 Chromium의 데스크톱과 모바일 크기에서 저장판과 로컬 서버를 각각 확인한다. PDF의 3배 렌더링과 WebP의 픽셀, 판독 JSON, 파일 지문은 별도 검사한다.
