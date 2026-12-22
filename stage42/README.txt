42 · 기업 여신 서류 검수 실험
기존 Windows x64 PC, 40단계에서 사용한 Python 3.11 가상환경과 ONNX 환경이 필요합니다. CPU로 실행합니다.

1. 압축을 모두 풀고 credit36 및 credit33-replay 옆에 두세요. 예전 폴더는 그대로 둡니다.
2. START-42.cmd를 두 번 클릭하세요. 전체 파일 무결성을 확인합니다.
   첫 실행 시 PyPI에서 PDF 라이브러리 두 개를 내려받아 해시를 확인하고 사용자 폴더 credit42-pdf-v1에 둡니다.
   인터넷이 제한된 PC라면 NOTICE.txt의 두 whl 파일을 승인된 방법으로 옮겨 START-42.cmd 옆에 두세요.
   모델은 credit33-results 아래 private-40 폴더에서 찾습니다. 모델 폴더 선택창에는 ZIP이 표시되지 않습니다.
   모델 세 개가 없을 때만 원래 학습 재현을 위해 R 입력을 요청합니다. 지문이 다르면 중단합니다.
3. 원래 모델이 있으면 합성 PDF 네 종을 두 번 확인한 다음 ZIP 선택창이 뜹니다.
   632 원천 VS1.zip → 632 라벨 VL1;.zip → 71301 은행 신청서 원천 VS → 71301 은행 신청서 라벨 VL 순입니다.
   이전에 쓴 Validation 파일 그대로 선택하세요. 압축을 풀지 마세요. 필요한 경우 파일 형식을 All로 바꾸세요.
   VS1.zip은 크므로 처리 중에 창을 닫지 마세요. 신규 표본이 없으면 기존 표본으로 채우지 않습니다.
4. 끝나면 결과 폴더가 열립니다. %USERPROFILE%\credit33-results 아래 comparison-42-*.json을 확인하세요.
   PDF 의존성 설치만 실패하면 숫자 실험은 계속합니다. PDF-ONLY.cmd로 PDF 검사만 다시 실행할 수 있습니다.
   이때는 pdf-only-42-*.json을 따로 저장합니다. PDF 검사는 합성 문서만 임시 로컬 서버로 보냅니다.
   외부 전산이나 실제 고객 정보는 사용하지 않습니다. 원본·라벨·키·모델·잠금 파일은 공유하지 마세요.

결과 읽기
complete는 실행 여부입니다. pdf_pass와 checks.fixed_pass, checks.budget_pass를 따로 확인하세요.
diagnostic.first_reason은 41.1 외곽 자르기를 막은 첫 사유이며 overlapping은 중복 집계입니다.
fresh가 null이면 새 평가 결과가 없습니다. repeat_selection이 참이면 기존 목록 재실행입니다.
fresh.review의 budget은 27.5% 이내 검수를 가정한 정렬 실험입니다. fixed는 사전에 정한 임계값을 적용합니다.
risk는 통과 중 오기입률이며 전량 보류 시 null입니다. min_holds_oracle은 오답을 모두 안다고 가정한 최소 보류 수입니다.
fp32는 40단계 모델, cnn_more는 추가 학습 CNN에 기존 점수를 적용한 비교군, ranked는 두 CNN 후보 중 하나를 고릅니다.
추가 ViT는 후보와의 일치 여부를 제공합니다. 추가 모델은 메모리에서만 학습합니다. 자동 등록 기능은 켜지지 않습니다.
PDF에서 40단계 FP32는 기업번호만 교차 판독합니다. 모의 전산의 결과는 실제 은행 운영 성능을 의미하지 않습니다.
