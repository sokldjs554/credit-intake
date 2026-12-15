# 외부 문서 시험 계획

목표는 원래 문서 경계 복원이다. RVL-CDIP-N MP 공개 자료의 처음 48MiB 범위에서 초기 16개 항목을 건너뛴 뒤 budget, email, form 유형별 2~6쪽 PDF 중 바이트 SHA-256 순으로 쪽 픽셀이 겹치지 않는 9건을 선택한다. 같은 종류 세 건을 합친 묶음 3개와 서로 다른 세 건을 합친 묶음 6개를 구성한다. IRS 한국어·영어 공개 양식 및 간행물 8건은 추가 3묶음으로 시험한다. 한국어는 f13614ck와 p1ko다. 입력마다 원본 전체를 유지하고 336×470에 맞춰 여백을 둔다. 문서명과 원문 텍스트는 모델에 입력하지 않는다.

기존 INT8의 경계 로짓 0 이상과 쪽 번호 대조 결과를 집계한다. RVL에서 CLIP ViT-B/32의 고정 영어 문구 세 가지 중 이미지와 가장 가까운 종류가 바뀌면 경계로 보는 비교 실험을 추가한다. 문서 첫 쪽 유형 정답과 페이지 경계 TP·FP·FN 및 보류 묶음 수를 기록한다. CLIP은 주제 변화가 경계와 어느 정도 일치하는지 보는 실험이다. 같은 유형의 경계를 놓칠 수 있다. OCR 대체 또는 등록 허용 근거로 사용하지 않는다. 첫 결과 후 프롬프트·임계값을 바꾸지 않는다. 원본이 실제 문서라도 인위적인 병합이다. 여신 KIE 성능을 의미하지 않는다.

[RVL-CDIP-N MP](https://huggingface.co/datasets/jordyvl/rvl_cdip_n_mp) 데이터 카드 CC BY-NC 4.0, RVL-CDIP-N 원저자 및 재구성 jordyvl. 원문별 권리가 다를 수 있어 로컬 연구에서만 읽고 파일명·이미지·OCR은 배포하지 않는다. [IRS](https://www.irs.gov/forms-pubs) 공개 문서도 원문은 제외한다. 주소는 https://www.irs.gov/pub/irs-pdf/ 에 매니페스트의 식별자와 .pdf를 붙인다. [CLIP](https://huggingface.co/openai/clip-vit-base-patch32)은 OpenAI 사전학습 가중치이며 별도 학습하지 않는다.
