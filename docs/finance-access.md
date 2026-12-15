# 데이터와 시험 환경 선택표

공식 페이지 확인일은 2026-12-16 한국시간이다. 웹 공고·서비스는 변경될 수 있다. 공개 접근 가능한 설명과 승인 후 원본을 구분했다. 비용 미확인은 무료로 해석하지 않는다. 신청, 회원가입, 유료 자원 사용, 고객 정보 전송은 하지 않았다.

## 데이터 후보

| 자료 | 표본·정답·쓸 수 있는 범위 | 접근·이용 범위와 이번 실행 |
|---|---|---|
| [AI Hub 632 금융업 특화 문서 OCR](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=632) | 은행·보험 양식에 직접 작성해 촬영, 각 25,000장. 대출신청서 포함. 손글씨·인쇄체 혼합. 전사·좌표와 작성자 메타데이터 | 내국인 신청과 승인 필요. 공개 이미지·스키마·분포표만 확인. 학습·검증 1순위 |
| [AI Hub 71301 금융 및 물류](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71301) | 금융 손필기 은행 18,005장(신청서 10,005), 보험 15,990, 증권 16,005. 금융 1,072,373어절. 전체 신청서를 대출로 분류할 근거 없음 | 내국인 신청. 가상·비식별 구축, 금융 PNG와 JSON 예시 확인. 별도 물류 107,919장은 범위 밖 |
| [AI Hub 91 다양한 형태의 한글 문자 OCR](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=91) | 인쇄체 중 금융 5종 7,500장, 재가공 글꼴. 별도 필기자 152명 글자·단어 1,101,225장 | AI Hub 조건 적용. 한글 사전학습 후보. 필기 표본을 금융 신청서로 간주할 수 없음 |
| [ORAND-CAR-2014 및 CVL](https://www.orand.cl/icfhr2014-hdsr/) | 실수표 200dpi 금액 칸과 숫자열. CVL은 별도 약 300명 숫자열 | ORAND [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/), 비상업적 로컬 평가만 실행. 원본·편집 이미지·정답·예측문 재배포 없음. 공개 활용·상업 전환 시 별도 권리 확인. CVL 미사용 |
| [CORD-v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) · [라벨 설명](https://github.com/clovaai/cord) | 인도네시아 영수증. 단어 사각형, 키 여부, 필드 종류, 구조화된 정답. 공개판에서 일부 범주 제외 | CC BY 4.0, 공식 시험 Parquet 100장 로컬 평가. 좌표를 외접 상자로 바꿔 통계만 수록 |
| [MNIST](https://keras.io/api/datasets/mnist/) | 별도 숫자 train 60,000자. 원문 금융 양식이나 거래 없음 | Keras 배포본 학습용 사용. 원 데이터 미동봉. 공개 가중치 사용 전에 원천 권리와 조직 조건 재확인 |
| [Handwritten cheque VQA](https://huggingface.co/datasets/aniketVerma07/handwritten_cheque_vqa_dataset) | 3,000/312행, image·query·answers. 이미지 수와 행 수 구분 필요 | 카드 Apache-2.0 표기. 원천 수표 권리, 마스킹과 필자 정보가 불명확해 미사용 |

ORAND 출처는 Markus Diem, Stefan Fiel, Florian Kleber, Robert Sablatnig, Jose M. Saavedra, David Contreras, Juan Manuel Barrios, Luiz S. Oliveira, *ICFHR 2014 Competition on Handwritten Digit String Recognition in Challenging Datasets (HDSRC 2014)*, ICFHR 2014, Greece. CORD는 Park et al., *CORD: A Consolidated Receipt Dataset for Post-OCR Parsing*, 2019, NAVER CLOVA, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MNIST는 Y. LeCun, C. Cortes, C. J. C. Burges의 숫자 데이터다.

### 632에서 확인한 범위

[분포표](https://aihub.or.kr/web-nas/aihub21/files/editor/2022/06/f94dd9228da64b53ac892d37285557f3.png) · [문서 예시](https://aihub.or.kr/web-nas/aihub21/files/editor/2022/06/85a61b5db80c4c8a91a90e1d10c8bb11.png) · [라벨 사전](https://aihub.or.kr/web-nas/aihub21/files/editor/2022/06/c60be54f14ab4714b698e919202b61d7.png) · [JSON 예시](https://aihub.or.kr/web-nas/aihub21/files/editor/2022/06/44f317ce207e4e6d811efaf4593c6094.png)

- 은행 서식 중 대출신청서 **6,160장 이상**으로 표시된다. 연령 칸 수의 합과 행 합계, 상단 실적 50,019와 세부 합 50,000이 일치하지 않는다. 공식 개요 50,000을 사용하고 정확한 파일 수·필기 비율·필자 수는 승인 후 재집계한다. 실제 고객 대출 거래나 f363과 같은 서식이라는 근거는 없다.
- JPG/PNG와 JSON. 공개 예시는 Dataset.images 객체에 name, width/height, writer_num, shooting_env, dust, class 등이 있다. Dataset.annotations 배열 안에 polygon.text/type/points와 bbox.x/y/width/height가 공존한다. 타입 사전은 문자열인데 예시는 숫자로 표시된다. 0과 1의 의미를 추측하지 않는다. 네 점의 나열이 둘레 순서라는 보장도 없다. 작성자와 GPS 등 민감 메타데이터는 반출하지 않는다.
- OCR 전사·글씨 유형, 검출과 좌표 배치는 가능하다. 문단 읽기 순서, 표 셀 계층, 필드-값 링크는 예시로 확인되지 않았다. 신청금액·연소득·기간에 대해 문서별 필드명, 위치, 원문, 통화·단위, 정규값, 공란/판독불능, 이견 조정 기록을 **별도 2인 검수**한 뒤 KIE를 채점한다. 데이터 제공자 F1은 이번 프로젝트 성능에서 제외했다.
- 2026-10-16 검증 및 샘플, 10-20 학습 라벨 수정 이력이 있다. 버전 1.2 기준으로 신청하고 실제 ZIP 해시를 남긴다. 공개 예시는 다운로드 JSON과 다를 수 있다. 71301의 예시는 최상위 Images와 bbox[].data/x/y로 구성된다. data_type을 필기 유형으로 쓰지 않는다. writer_age 등은 작성자 ID를 대신할 수 없다.

### 신청과 공개

1. [이용정책](https://aihub.or.kr/intrcn/guid/usagepolicy.do?currMenu=151&topMenu=105)과 데이터별 서약 확인 후 본인이 가입·로그인·본인 확인을 진행한다. 자료별 다운로드에서 신청자 정보, 학습·평가 목적과 사용 환경을 제출한다. 632 경량 샘플도 로그인 연결이다. 승인된 국내 환경에서만 진행한다.
2. [공식 API 안내](https://aihub.or.kr/devsport/apishell/list.do?currMenu=403&topMenu=100)에서 이메일로 API 키를 받고 공식 Shell을 설치한다. Linux/WSL에서 `aihubshell -mode l -datasetkey 632`로 최신 파일 키를 확인한다. 승인된 원천과 라벨 쌍만 같은 버전으로 받는다. 공유 컴퓨터에서는 키가 인자·로그에 남을 수 있어 웹 다운로드를 우선한다. 공간은 압축 크기의 2~3배를 확보한다.
3. NIA 정책은 영리·비영리 연구개발과 학습용 사용을 명시한다. 모델 학습과 분리된 평가만 하는 용도, 취업 포트폴리오에 비식별 집계·가중치를 공개하는 범위는 명시적 포괄 허용을 확인하지 못했다. 신청에 기재하고 수행기관·NIA에 확인한다. NIA 사업성과임을 2차 저작물에도 표시한다. 무승인 열람·제공 금지, 국외 소재 이용·반출 별도 합의, 재식별 금지, 개인정보 발견 즉시 신고와 다운로드본 삭제가 적용된다. 이 채팅에 키와 원본을 올리지 않는다.

## 업무 연동 후보

| 공식 경로 | 개인·접수 상태 / 인증·비용 | 적용 가능 범위 |
|---|---|---|
| [금융위 D-테스트베드](https://fsc.go.kr/no010101/87513) · [포털](https://dtest.fintech.or.kr/) | 개인·팀·기업. 2026 하반기 8/12~9/8 종료. 이후 신규 접수 미확인. 회원 신청·선발, 별도 참가비 명시 미확인 | 15팀, 12주 원격 데이터 분석, AI 전형 GPU 지원. 가명·익명 외부 데이터 반입 협의. 신청서 이미지나 전산 쓰기 권한은 미확인 |
| [금융결제원 오픈뱅킹](https://openapi.kftc.or.kr/service/openBanking) · [OAuth](https://developers.kftc.or.kr/dev/openapi/open-banking/oauth) | 이용기관은 핀테크 사업자·금융기관 등. 일반 사용자 본인 인증과 개발 이용기관 자격 구분. 개인 단독 운영권·비용 미확인 | 동의 기반 계좌·거래정보 보조 검증. 여신 서류 등록 미확인 |
| [금융결제원 대출이동](https://openapi.kftc.or.kr/service/loan) | 은행·카드·캐피탈 등 참여. 대출비교 플랫폼은 판매대리중개업 자격과 협약·계약 필요. 계약 요금·세부 인증 미확인 | 기존 개인·주담대·전세·개인사업자 대출과 상환정보 확인. 임의 개인 접근 불가 |
| [위탁테스트](https://sandbox.fintech.or.kr/introduce/consign_test.do?lang=ko) | 상시. 국내 영업소를 둔 상법상 핀테크 회사, 개인·개인사업자 제외. 서류·IR·금융사 매칭 후 계약. 비용 개별 확인 | 공동 실증 협의 후보. 공개 시험키 발급 절차와 구분 |
| [국세청 사업자등록정보](https://www.data.go.kr/data/15081808/openapi.do) · [명세](https://infuser.odcloud.kr/api/stages/28493/api-docs?1728017570963) | 공공데이터포털 가입·활용신청, 개발/운영 자동승인, 무료, 서비스키. 100건/회·100만 건/일 | /status는 계속·휴폐업, /validate는 대표자·개업일 등 진위. 이번엔 전자만 명세 기반 구현, 실호출 전 |
| [금감원 OpenDART](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019002) | 인증키와 고유번호 필요. 해당 명세에서 신규 신청 제한·요금 미확인 | 공시기업의 법인·사업자번호와 회사명. 비공시 사업자 공백 존재 |
| [산업은행 기금대출](https://www.data.go.kr/data/15060633/openapi.do) · [주금공 전세금리](https://www.data.go.kr/data/15082033/openapi.do) | 포털 활용신청·키, 무료 자동승인, 개발 각각 10,000·1,000 | 상품·기간·금리 비교용. 신청인 접수 상태 없음 |
| [신용보증기금](https://www.data.go.kr/data/15034319/openapi.do) · [기술보증기금](https://www.data.go.kr/data/15159559/openapi.do) | 포털 신청·키, 무료 자동승인, 개발 각각 10,000·1,000 | 보증 종류별 현황, 등록특허 분류 매핑. 개별 보증서 진위나 접수 기능 미확인 |
| [금융결제 데이터개방](https://openapi.kftc.or.kr/service/datop) | 대국민 분석 데이터, 개별 키·비용은 데이터별 확인 필요 | 집계 분석. 개인 대출 원장과 매칭할 수 없음 |
| [GLEIF](https://www.gleif.org/en/lei-data/gleif-api) · [약관](https://www.gleif.org/en/meta/lei-data-terms-of-use) | 공개 무료, CC0, 키 없이 조회 실측 | LEI가 있는 기업에 한해 [국세청](https://api.gleif.org/api/v1/registration-authorities/RA000657)과 [대법원](https://api.gleif.org/api/v1/registration-authorities/RA000419) 등록 구분. 법인·LEI 상태는 국세청 영업 상태와 별개 |
| [NatWest 공개 API](https://openapi.natwest.com/open-banking/v2.2/unsecured-sme-loans) · [은행 상품](https://www.natwest.com/business/loans-and-finance/small-business-loan.html) | 공모 없이 무키 GET 실측. 결제 없음. 응답의 [Open Licence](https://www.openbanking.org.uk/open-licence/)와 이용조건 참조 | 영국 중소기업 무담보 대출의 공개 구간 확인. 심사·신청 API 아님 |
| [Open Bank Project](https://apisandbox-portal.openbankproject.com/) · [v5.1.0 명세](https://apisandbox.openbankproject.com/obp/v5.1.0/resource-docs/v5.1.0/obp) | 개발자 공개 시험망 상품 GET 무키 실측. 계좌 신청은 사용자·앱 인증 필요. 인증 영역 요금 미확인 | 목록·상세·미존재 검증. account-applications는 계좌 신청이므로 여신 신청 대용으로 쓰지 않음 |
| [Plaid Sandbox](https://plaid.com/docs/sandbox/) · [Assets](https://plaid.com/docs/api/products/assets/) | 개발용 무료, 대시보드 Sandbox 키 필요. 한국 개인 계정 발급 여부 미확인 | 모의 자산 리포트 생성·조회. 미국/캐나다 실데이터 Trial과 구분 |
| [영국 Companies House](https://developer.company-information.service.gov.uk/api-testing) | 개발자 시험 환경, 앱 등록·시험 사용자·회사 인증코드·OAuth. 비용 미확인 | 시험 회사 생성, 제출 후 accepted/rejected 조회 가능. 일부 검색은 실데이터이며 문서 API는 시험망 미제공. 회사 등기 도메인 |

[우리은행](https://developers.wooribank.com/), [신한은행](https://openapi.shinhan.com/), [NH](https://nhfintech.nonghyup.com/), [현대캐피탈](https://www.hyundaicapital.com/), [KB캐피탈](https://www.kbcapital.co.kr/), [롯데캐피탈](https://www.lottecap.com/) 후보 주소는 이 환경에서 503 등으로 개인 여신 접수 명세·가입·비용을 검증하지 못했다. 플랫폼 부재의 근거로 사용하지 않았다. 캐피탈 참여 경로는 위 대출이동 계약 요건으로 교차 확인했다. 실제 금융기관 등록·결과 조회에는 협약, 별도 시험 테넌트와 허용 데이터, 삭제 및 감사 범위가 필요하다. 외부 접수번호를 발급받거나 운영 시스템을 호출한 실적은 없다.
