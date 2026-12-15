# 실행과 검증 · 22

## 먼저 볼 세 가지

1. 전달 ZIP의 `credit-review.html`은 인터넷 없이 볼 수 있는 저장 예제 7개다. H07에서 기업번호를 클릭하고 다른 서류도 대조한다. 필드 확대, 문서·쪽 전환, 실험 기록을 사용할 수 있다.
2. 아래 서버를 실행한 뒤 H02에서 **예제 직접 분석**을 누른다. 신청서 1쪽과 4쪽의 상호를 6쪽 등록증과 비교한다. 4~5쪽 신청서의 격리 사유를 적고 재검사한다. v2에서 1쪽 신청서가 남는다. 원문 대조 후 **모의 등록**을 누르면 최초 응답을 끊어도 조회로 등록번호를 찾는다. DB는 1행이어야 한다. 잘못 격리했다면 예제 직접 분석으로 처음부터 다시 시작한다.
3. H06은 6쪽 하단을 확인한다. 경계 후보가 맞아도 쪽 번호를 검증하지 못해 추출과 등록을 멈춘다. N05는 번호가 두 배율에서 다르게 읽혀 비어 있다. 점수 표만으로 구별하기 어려운 실패들이다.

## 로컬 CPU 실행

ZIP을 풀고 README가 있는 폴더에서 명령을 실행한다. 확인 환경은 Python 3.12.14, Linux x86-64, Tesseract 5.5.0과 eng, Noto Sans CJK다. Debian 계열의 시스템 패키지는 python3-venv, tesseract-ocr, tesseract-ocr-eng, fonts-noto-cjk다. Mac의 네이티브 실행은 검증하지 않았다. 고정한 Torch CPU 휠은 Linux용이다. GPU는 필요 없다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
export OMP_THREAD_LIMIT=1
work=$(mktemp -d)
echo "$work"
curl -fLsS https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/kor.traineddata -o "$work/kor.traineddata"
python -m tools.recheck_quant "$work"
test -d samples || python -m tools.pack_samples samples
python -m pytest tests -q
python -m webapp.server "$work" "$work" samples --port 8840
```

브라우저에서 http://127.0.0.1:8840 을 연다. 첫 준비에 ResNet 가중치와 언어 데이터 다운로드, ONNX 변환·보정이 필요하다. 서버가 켜지면 준비 상태가 표시된다. 검증된 그래프 SHA-256은 `481075ee8c888b044bcee9de10737f2d77c3d728b79c41367ab4ba21f6a7dea3`이다. 실행 환경이 달라 해시 검사가 실패하면 [기존 실험](intake-results.md)의 버전을 확인한다. CPU와 라이브러리에 따라 OCR 및 지연시간이 바뀔 수 있다.

- **전체 추론**은 `samples/H01~H08`, `samples/N01~N08`의 원본 바이트와 해시가 맞는 경우에 실행한다. 해시는 지원 여부만 결정하며 예측에는 정답을 공급하지 않는다. 웹의 직접 분석은 항상 숫자 재판독을 적용한다. 저장 예제 H02·H03·H06은 당시 1차 기록이고 H07은 사후 재판독, N은 후속 기록이다. 첫 분석과 현재 분석은 다를 수 있다. 기준일은 합성 접수 시각으로 고정한다.
- **기타 PDF**는 여백을 둔 이미지로 변환해 경계 후보와 쪽 번호 검증만 실행한다. 한 쪽은 경계 모델을 건너뛴다. 분류·추출·등록은 막는다. DEV, 재저장한 예제도 외부 파일로 취급한다. 1~20쪽, 최대 25 MiB, 암호화 파일 거부. 변환한 입력에 대해 전송 가능한 검수 토큰을 발급하지 않는다.
- **단일 사용자용**이다. 활성 건 1개, 유효시간 15분, 로컬에서만 수신한다. 분석한 원본을 서버 디스크에 저장하지 않는다. 합성 등록 내역은 임시 DB에 기록하며 정상 종료 때 제거한다. 검수 버튼은 인증 또는 전자결재 기능이 아니다. 단말 격리·악성 PDF 방어·운영 권한 체계를 갖추지 않았으므로 신뢰하는 비민감 파일만 사용한다.

## 검증 추가 실행

서버를 둔 채 새 터미널에서 같은 디렉터리로 이동하고 `source .venv/bin/activate` 후 위에서 출력한 폴더를 work로 지정한다. 외부 실험은 [출처와 이용 조건](field-protocol.md)을 확인한 비상업적 연구에 한한다. 인터넷 연결과 CLIP 약 605MB 등 추가 공간이 필요하다. 원본이나 가중치는 전달 ZIP에 넣지 않았다. 공급자가 파일을 변경하면 사전 고정한 해시와 달라 재시도가 중단될 수 있다. 원본을 공개 저장소에 올리지 않는다.

```bash
export OMP_THREAD_LIMIT=1
python -m pip install -r docs/validation-requirements.txt
python -m tools.profile_web "$work" "$work" samples "$work/profile.json"
python -m tools.field_trial "$work/public" "$work" --fetch --out "$work/real.json"
python -m tools.field_trial "$work/public" "$work" --out "$work/repeat.json"
python -m tools.package_view samples "$work/view.html"
python -m playwright install chromium
python -m tools.check_web_ui http://127.0.0.1:8840 samples "$work/view.html" "$work/public/p1ko" "$work/browser"
```

## 어디서 실패했나

[평가 전 고정](../records/22/field-manifest.json) · [실행 1](../records/22/field-results.json) · [실행 2](../records/22/field-repeat.json) · [원본별 기록 검사](../tests/test_review_app.py)

로컬 커밋 665570a에서 목록·프롬프트·판정법을 고정했다. 공개 PDF 35개, 107쪽을 12묶음으로 인위적으로 합쳤다. RVL-CDIP-N MP의 영문 예산·이메일·양식 각 9건과 IRS 8건(한국어 2건 포함)이다. 답은 병합 전 문서의 쪽 수다. 새로운 실제 여신 신청 거래나 한국어 금융 KIE 자료가 아니다. 두 번 실행한 결과에서 시간 외 출력은 모두 같았다.

| 입력 | 방식 | 검출 | 과분할 | 누락 |
|---|---|---:|---:|---:|
| 전체 12묶음 | INT8 경계 모델 | 0 | 0 | 23 |
| 영문 9묶음만 | INT8 경계 모델 | 0 | 0 | 18 |
| 같은 영문 9묶음 | CLIP 유형 변화 | 14 | 10 | 4 |
| 위 CLIP 중 같은 유형 3묶음 | CLIP 유형 변화 | 3 | 3 | 3 |
| 위 CLIP 중 혼합 유형 6묶음 | CLIP 유형 변화 | 11 | 7 | 1 |

INT8은 12건 모두 검수로 돌렸다. 같은 합성 개발 자료에서도 쪽 번호 단서를 지우면 전체 구간 일치가 6/6에서 1/6으로 떨어지고 경계 21개를 놓쳤다. 쪽 번호 의존성을 보여 주지만 외부 실패 원인을 하나로 확정할 수 없다. CLIP은 74쪽에서 유형 3개를 고정 문구와 대조했다. 첫 쪽 유형 정답 24/27, 경계 정밀도 14/24, 재현율 14/18, F1 0.667이다. 첫 예산 묶음에서 3개 첫 쪽을 전부 맞히고도 경계 2개를 모두 놓쳤다. 같은 유형의 문서도 분리하려면 연속 페이지 간의 구조 변화와 제목 재시작을 따로 학습하고 새 원본 묶음에서 재검증해야 한다. CLIP은 웹 경로에서 제외했다.

## 처리 비용

[모델 단독 재실행](../records/22/quant-repeat.json) · [최초 웹 측정](../records/22/profile.json) · [최종 웹 측정](../records/22/profile-final.json)

5쪽 ONNX 경계 모델 단독 CPU 2스레드 30회 중앙값은 FP32 91.10ms와 INT8 30.21ms, 파일은 44,709,131바이트와 11,316,225바이트다. 쪽 번호 사용·미사용 각 65개 위치에서 정밀도 변환으로 판정이 바뀐 위치는 없었다. 총 22개의 고유 쌍을 반복 사용했다. 웹 전체가 같은 비율로 빨라진다고 볼 수 없다.

| 최종 버전 · 각 3회 중앙값 | 분할 | 분석 응답 | 최종 응답 | 최대 RSS |
|---|---:|---:|---:|---:|
| H07 · 13쪽 정상 | 1,840 ms | 4,378 ms | 4,458 ms | 704.0 MiB |
| H02 · 15쪽 중복 보류 | 1,885 ms | 5,360 ms | 5,360 ms | 712.8 MiB |
| H06 · 13쪽 분할 보류 | 1,894 ms | 2,137 ms | 2,137 ms | 622.6 MiB |

Linux AMD EPYC 9V74 가상 환경, CPU 할당 4코어 상당. 최종 서버 준비 3.96초는 별도다. 준비된 상태에서 H07 → H02 → H06을 세 번 순환했다. 분할은 서버 내부, 분석은 HTTP 업로드 시작부터 분석 응답 해석까지, 최종은 통과 시 등록 응답까지다. 사람의 확인과 브라우저 그리기는 제외한다. H07 첫 회는 저장 직후 응답을 끊고 조회로 복구했다. 나머지 두 회는 기존 등록을 재사용했다. H02는 격리 전 보류까지다. RSS는 서버와 자식 프로세스를 25ms 간격으로 더한 관측 최댓값의 중앙값이므로 공유 메모리 중복과 짧은 피크 누락이 가능하다. 첫 측정 H07은 4.24초였다. 두 번의 차이를 최적화 효과로 해석하지 않는다.

## 브라우저와 회귀

[Chromium 기록](../records/22/browser.json) · [pytest 기록](../records/22/pytest.txt) · [PC](../records/22/desk-1320.png) · [모바일](../records/22/desk-390.png) · [등록 완료](../records/22/registered-1320.png)

Chromium 1320×1050과 390×844 뷰포트에서 서버와 오프라인 HTML을 각각 검사했다. 조건당 107회 필드 클릭으로 쪽·강조 위치·확대 원문 픽셀과 화면 내 노출을 검사했다. 서버에서는 H02 격리·등록, H07 업로드·3쪽 원본 분리 저장·등록, H06 보류, 외부 p1ko 차단, 손상 입력과 21쪽 거절 및 초기화를 검사했다. 파일 URL 접근이 제한돼 단일 HTML은 브라우저 네트워크를 끈 뒤 내용을 직접 로드했다. 실제 휴대전화 기기와 Safari는 미검증이다.
