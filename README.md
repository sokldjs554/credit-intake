# 기업 여신 서류 접수 · PDF 분할에서 모의 전산 등록까지

**네 문서의 번호가 모두 일치했지만 기업을 잘못 등록했다.** 합성 H07의 기업번호 831207이 네 번 모두 331207로 인식됐다. 문서 간 일치만으로 오독을 찾지 못해 숫자 전용 판독을 추가했다. 새 합성 PDF 8건에서 정상 통과는 1건에서 4건으로 늘고 잘못 통과한 건은 2건에서 0건으로 줄었다. 같은 표 구조를 사용한 소규모 결과다. 실제 고객 자료와 금융기관 전산 연동은 검증하지 않았다.

[통합 실험·재현 명령](docs/intake-results.md) · [첫 실패 기록](records/21/results.json) · [후속 8건](records/21/number/results.json) · [20단계 사용자 pytest](tests/test_registration_policy.py)

[로컬 웹 실행과 재현](docs/review-app.md) · [프로젝트 범위](README.md) · [외부 문서 시험](docs/field-protocol.md) · [최종 CPU 측정](records/22/profile-final.json)

![원문과 기업번호 재판독 비교](records/22/desk-1320.png)

## 검증본 23 · 공개 재무자료까지 확장

[검수 화면](records/134/credit-review-1360.jpg) · [국내 문서 결과와 재현](docs/field-results-23.md) · [Triton·vLLM·TensorRT](docs/serving-23.md) · [프로젝트 범위](README.md)

- 우리금융그룹 연결손익계산서의 지정된 표 10개에서 항목과 금액 정답은 **10 → 23/30칸**, 오기입은 **2 → 2칸**, 보류는 **18 → 5칸**이다. 개선은 KIE 추가 학습에서 나왔다. 레이아웃 목표 칸 검출은 29개로 동일했다.
- 국내 실적 자료 18개를 재구성한 6묶음에서 기존 경계 모델은 12곳 모두 놓쳤다. 최근접 표지 비교는 12곳을 찾고 18곳을 더 잘랐다. 실제 고객 여신 접수의 일반화는 미검증이다.
- CPU Triton은 로컬보다 느렸고, CPU vLLM은 합성 번호 3개를 두 번씩 맞혔다. TensorRT는 GPU가 필요하다. 모두 별도 실험이며 아래 웹과 모의 등록 경로는 유지했다. 새 실험은 Codex가 수행했다.

## 전달본 22 · 기존 접수 화면

[검수 화면](records/134/credit-review-1360.jpg) · [검수 화면](records/134/credit-review-1360.jpg)

- **바로 확인**　ZIP의 credit-review.html에서 H07 원본과 기업번호 두 값을 확인한다. 클릭 가능한 저장 기록이다.
- **직접 분석**　[CPU 실행 안내](docs/review-app.md)를 따라 로컬 서버를 연다. H02를 분석해 다른 기업의 신청서를 격리하고 검수 v2에서 모의 등록한다. H06은 쪽 번호를 검증할 수 없어 분할부터 멈춘다.
- **적용 한계**　공개 PDF 35개를 12묶음으로 합친 107쪽에서 기존 모델은 경계 23개를 모두 놓쳤다. [CLIP 비교](records/22/field-results.json)도 영문 9묶음에서 경계 14개를 찾고 과분할 10개를 냈다. 임의의 외부 PDF는 분할 후보 검토까지만 제공한다.
- **검증 기록**　[회귀 테스트](records/22/pytest.txt)와 [브라우저 확인](records/22/browser.json)을 재현할 수 있다. 개인 프로젝트이며 현재 공개 배포나 실제 금융기관 연동은 없다.

## 이전 단계별 개발 기록

1~20단계 제출본을 검증했다. [등록 정책](rules/registration.py)과 [로컬 HTTP 실험](records/19/http.json)에서 합성 접수 F01 저장 직후 응답을 끊고 수신 서버를 재시작했다. 등록 요청 1회와 조회 1회로 복구했다. 동시 요청 8회에도 등록번호 1개와 DB 1행만 생성됐다.

[18단계 검수](rules/packet_review.py)는 중복 신청서와 이전 검사 결과를 차단하고 [17단계 날짜 규칙](rules/intake_dates.py)은 서울 최초 접수일을 사용한다. [16단계 합성 평가](records/16/holdout/results.json)에서는 세 항목 대조로 보류 대상 12건 중 잘못 통과한 건이 8건에서 0건으로 줄었다. 정상 12건 중 6건도 보류했고 두 문서가 같은 글자를 오독한 사례가 남아 있다. 무인 등록을 채택하지 않았다. 실금융 문서의 전체 처리나 외부 기관 전산 연동은 검증하지 않았다.

[INT8 실측](records/11/submission.json) · [합성 PDF 분할](records/11/split.json) · [문서 분류](records/12/evidence.html) · [제목 OCR](records/13/holdout/summary.csv) · [금액 추출](records/14/holdout/results.json) · [금액 재검사](records/15/holdout/results.json) · [기업 대조 코드](extract/company_pair.py)

## 1단계 페이지 쌍 구성

서로 다른 원본 문서 두 개가 같은 종류일 때도 문서 경계를 학습할 수 있게 인접 페이지 쌍을 만든다. data/pairs.py는 제출한 코드다. 처음부터 작성할 수 있도록 노트북에는 빈 함수가 들어 있다.

1. Kaggle이나 Jupyter에서 notebooks/01-page-pairs.ipynb를 열고 첫 코드 셀을 실행한다. GPU와 별도 데이터는 필요 없다.
2. 두 번째 코드 셀에서 세 함수의 본문을 작성한 뒤 실행한다. 수정하면 반드시 재실행한다.
3. 세 번째 코드 셀에서 검사 13건과 가상 묶음 12개를 확인한다. 결과 ZIP에는 data/pairs.py와 validation.json만 들어간다.
4. 선택 사항으로 인터넷을 켜고 마지막 셀을 활성화하면 [Amazon DocSplit](https://huggingface.co/datasets/amazon/doc_split)의 공개 목록으로도 검사한다. 비상업적 연구용이며 CC BY-NC 4.0 조건을 확인한다. 원본명 단위 중복 검사로는 같은 내용을 다른 이름으로 저장한 경우를 확인할 수 없다.

학습 입력에 문서 ID·종류 등 정답 정보를 포함하지 않는다. 이 단계에서 PDF 분할 성능을 평가하거나 실제 접수 정보를 처리하지 않는다.

개발용 노트북은 nbformat 5를 설치하고 저장소 루트에서 `python tools/build.py`로 생성한다. templates/pairs.py와 tools/checks.py를 사용하며 기존 노트북을 덮어쓰므로 작성 중인 노트북은 별도 사본을 사용한다.

## 1단계 재검증

제출한 소스와 records/01/submission.json의 해시를 대조한 뒤 가상 자료 검사와 보충 시험을 실행한다.

```sh
python -m tools.recheck --local
python -m unittest discover -s tests -v
```

Codex가 고정된 공개 CSV 4개를 SHA-256으로 확인한 후 제출 코드로 다시 집계한 값은 records/01/recheck.json에 있다. 공개 목록 집계까지 재현하려면 인터넷이 연결된 환경에서 `python -m tools.recheck`를 실행한다. 이 명령은 재검증 기록을 갱신한다. 최종 평가 목록과 원본 PDF는 사용하지 않는다. 학습·검증 원본명 교집합이 비어 있어도 다른 이름으로 저장된 같은 내용은 검출할 수 없다.

## 2단계 학습 쌍 선택

notebooks/02-sampling.ipynb에는 제출한 1단계 코드가 들어 있다. 두 번째 코드 셀의 두 함수를 직접 작성한다. 가상 12묶음에서 중복 제거와 동일 시드의 한 배치 구성을 검사한다. 검증·평가에는 적용하지 않는다. 비율의 효과는 학습과 독립 평가 전까지 미확인이다. 노트북 재생성은 `python -m tools.build_sampling`으로 한다.

### 2단계 검증 기록

data/sampling.py는 제출본 89bbfdda다. records/02/submission.json에는 제출자의 가상 자료 검사, records/02/recheck.json에는 Codex의 로컬 재검사와 DocSplit 학습 목록 집계가 있다.

- `python -m tools.recheck_sampling --local`로 제출 코드 두 개의 해시와 가상 사례 11건을 대조한다.
- `python -m tools.recheck_sampling`은 고정된 학습 목록 두 개를 내려받아 기록을 갱신한다. 기존 파일은 `--cache DIR`로 mono.csv와 poly.csv를 지정할 수 있다. 검증·최종 목록은 사용하지 않는다.

100개 시드의 배치에서 3,200회 추출한 고유 쌍은 2,382개였다. 연속 쌍은 1,600회 추출 중 고유 843개였다. 동일 쌍의 최대 등장 횟수는 7회다. 배치마다 같은 시드를 재사용하면 순서도 동일해진다. 2대1대1은 학습 분포 실험 조건이며 모델 개선 여부는 평가 전이다.

## 3단계 이미지 입력

notebooks/03-page-dataset.ipynb에는 앞선 제출본 두 개와 5종의 가상 서식 32쪽을 포함했다. CPU에서 두 이미지를 읽고 정답을 따로 반환하는 PyTorch Dataset과 DataLoader를 구현한다. 텐서로부터 두 쪽을 복원해 순서와 패딩을 확인한다. 가상 서식은 입력 경로 검사 전용이며 실제 모델 성능이나 6단계 업무 흐름을 검증하지 않는다.

노트북 실행에는 PyTorch, NumPy, Pillow 및 IPython이 필요하다. 생성에는 별도로 nbformat 5 및 Noto Sans CJK가 필요하다. Linux에서 `python -m tools.build_dataset`으로 생성한다. templates/page_dataset.py는 직접 작성할 뼈대다.

### 3단계 검증 기록

data/page_dataset.py는 제출본 7c4bbb80이다. records/03/submission.json은 제출 기록이며 records/03/recheck.json은 Codex가 같은 PyTorch 2.11.0 CPU 환경에서 독립적으로 재검사한 기록이다. Python 버전은 각각 3.13.18과 3.12.14다.

- `python -m tools.recheck_dataset`은 03 노트북에 포함된 가상 이미지 32쪽을 읽어 10개 검사와 추가 검사를 실행하고 재검사 기록을 갱신한다.
- 전체 130쌍에서 키에 대응하는 좌우 텐서와 정답을 대조했다. 배치 크기 43에서 43, 43, 43, 1개가 유지됐다. 5개 이미지 모드와 4개 크기 조합에 대해 출력 모양, 수치 범위, 자료형을 검사했다. 실제 서류 분할 실험은 별도다.

## 4단계 경계 모델

notebooks/04-boundary.ipynb는 1~3단계 제출 코드와 동일한 가상 서식을 담는다. templates/boundary.py의 네 부분을 직접 작성해 현재 쪽만 사용하는 모드와 공유 CNN으로 두 쪽을 처리하는 모드를 구현한다. PyTorch, 호환되는 torchvision, NumPy, Pillow, IPython을 사용한다. 개발 환경에서 nbformat 5를 추가로 설치하고 `python -m tools.build_boundary`로 재생성할 수 있다.

ResNet-18은 외부 가중치를 받지 않고 초기화한다. 작은 배치, 공유 가중치, 특징 결합, 이진 분류 손실 및 역전파 검사까지 수행한다. 가중치 갱신, 사전학습 모델의 입력 정규화, 학습·평가 자료 분리 실험과 성능 비교는 다음 작업이다.

### 4단계 검증 기록

models/boundary.py는 제출본 ec9b325b다. records/04/submission.json은 사용자가 실행한 10개 검사이며 records/04/recheck.json은 Codex의 재검증이다. 재현 명령은 `python -m tools.recheck_boundary`다. 가상 서식으로 출력 크기 1·3·8을 확인하고 입력, 첫 합성곱, 분류층의 기울기를 검사한다. 현재 쪽 모델은 오른쪽에만, 공유 인코더 모델은 양쪽 입력에 기울기가 전달됐다. 4단계 가중치 갱신은 0회다.

## 5단계 학습 루프와 미세조정

notebooks/05-training.ipynb에는 1~4단계 제출본, 가상 자료, 세 함수를 작성할 templates/train.py와 검사기가 들어 있다. 개발용 빌드는 `python -m tools.build_train`이다. CPU에서 Internet을 켜고 세 코드 셀을 순서대로 실행한다. 원본 가중치와 모델은 결과 ZIP에 넣지 않는다. Internet을 쓸 수 없을 때 RUN_TRANSFER=False로 코드 검사만 진행할 수 있다.

- [torchvision ResNet-18](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html)의 IMAGENET1K_V1 가중치를 받아 SHA-256을 확인한다. 4단계 인코더에 fc를 제외한 가중치를 불러오고 분류층은 0으로 초기화한다. 3단계 흰색 패딩 처리 후 ImageNet 채널 평균·표준편차를 적용한다.
- 디버깅 전용 가상 묶음 r1 6개에서 22개 고유 쌍을 추출한다. r2 확인용 6묶음의 65쌍은 중복을 제거하지 않는다. 원본 ID와 이미지 바이트의 교집합을 검사한다. 양식과 구성은 공유하므로 일반화 판단에 사용하지 않는다.
- 두 모델에 동일한 배치를 전달한다. 분류층은 SGD 0.001로 3회, 이어서 분류층과 마지막 블록은 SGD 0.0001로 3회 갱신한다. 배치는 각 8쌍, 시드는 14~19다. BatchNorm 통계를 고정한다. 검증 전후 상태와 갱신한 파라미터 그룹을 해시로 대조한다.
- 진단용 로짓 기준은 0이다. 누락된 동종·이종 경계, 과분할 수, 묶음 완전 일치 수와 원시 로짓을 보관한다. 독립 평가용 임계값을 이 자료에서 선택하지 않는다.

개발 확인 과정에서 Codex는 임시 학습 함수로 로컬 Jupyter에서 05 노트북을 실행했다. 미세조정 후 현재 쪽 모델의 동종 경계 누락·이종 경계 누락·과분할은 2·19·0건, 두 쪽 모델은 0·14·11건이었다. 완전 일치는 각각 1/6묶음이었다. 코드 검사 10건, 기울기 초기화 누락과 BatchNorm 모드 오류 검출, ZIP 구성까지 점검했다. 임시 함수와 이 결과를 사용자 제출 코드나 독립 성능 기록으로 집계하지 않는다.

### 5단계 제출본 검증과 오류 분석

training/train.py는 사용자가 제출한 307c5344 원본이다. records/05/submission.json에 사용자 실행 기록을 보관했다. Codex가 같은 가중치로 학습한 기록은 recheck.json, 두 쪽 모델의 분류층 각 특징 묶음이 로짓에 기여한 값은 parts.json이다. 각 파일은 records/05 아래에 있다.

```sh
python -m tools.recheck_train
python -m tools.inspect_pairs
```

두 명령은 동일한 공식 가중치 캐시를 사용한다. 캐시 파일 경로는 --weights로 지정할 수 있다. PyTorch 2.11.0+cpu와 torchvision 0.26.0+cpu에서 재검증했다. 사용자 Python은 3.13.18, 로컬은 3.12.14였다. 학습 코드 검사 10건 통과, 전체 260개 로짓의 최대 절대 차이는 2.69e-7 미만이었다. 두 방식과 두 학습 시점에 같은 65쌍을 채점해 경계 판정이 모두 일치했다.

| 미세조정 후 | 동종 누락 | 이종 누락 | 과분할 | 완전 일치 |
|---|---:|---:|---:|---:|
| 현재 쪽 | 2 | 19 | 0 | 1/6 |
| 두 쪽 | 0 | 14 | 11 | 1/6 |

과분할 11회는 신청서의 고유한 연속 쌍 3개가 5·5·1회 반복된 결과다. P02에서 2→3쪽의 연속 쌍 로짓은 +0.034690이며 3→4쪽 새 신청서의 로짓은 +0.033326이다. 원소별 곱 특징의 선형 기여는 각각 +0.02862와 +0.02662였다. 두 점수의 순서가 뒤집혀 단일 임계값으로 두 곳을 동시에 정확히 나눌 수 없다. 이 분해만으로 특징을 제거하면 개선된다고 결론내릴 수 없다. 분류층만 갱신한 결과와 마지막 블록까지 갱신한 결과의 오류 건수도 같았다.

## 6단계 분할 오류와 검토 예산

notebooks/06-review.ipynb는 5단계 제출 로짓과 가상 서식 비교 이미지를 포함한다. 외부 연결과 GPU 없이 실행한다. templates/review.py에서 분할 범위 복원, 검토 위치 선택, 오류별 집계를 직접 구현한다. 개발용 재생성은 5단계 재검증과 분해를 실행한 뒤 `python -m tools.build_review`로 한다.

전체 65곳 중 10% 이내인 6곳을 각 모델의 로짓 절댓값이 작은 순으로 고른다. 동점은 익명 묶음 ID, 쪽 번호 순이다. 정답은 검토 대상 선택에 쓰지 않는다. Codex 임시 구현에서는 두 쪽 모델의 검토 위치 6곳 중 5곳이 동일한 쌍의 반복이었다. 검토 위치를 모두 정답으로 교체하면 과분할이 11→6회로 줄었지만 완전 일치는 1/6으로 유지됐다. 사람의 실제 검토, 독립 평가, 모델 개선과 구분한다.

### 6단계 제출본 검증

evaluation/review.py는 제출본 203d67e5다. records/06/submission.json은 사용자 제출 기록이고 records/06/recheck.json은 Codex 재검증 결과다. `python -m tools.recheck_review`는 5단계 원시 로짓으로 검토 위치, 각 문서의 구간, 유형별 오류 수를 다시 대조한다. 검사 10건과 추가로 쪽 범위·선택·채점을 비교한 무작위 사례 500건을 통과했다.

두 쪽 모델의 과분할은 11→6건, 이종 경계 누락은 14→14건, 동종 누락은 0→0건이었다. 검토 대상 6곳은 고유 쌍 2개였으며 5회 반복된 신청서 쌍의 오류가 교정됐다. 검토 후에도 P01~P06에서 순서대로 4·5·3·4·0·4개의 경계 오류가 남았다. 현재 쪽 모델은 6곳 모두 원래 맞은 곳을 선택했다. 두 모델의 묶음 완전 일치는 모두 1/6으로 변하지 않았다. 사람이 모두 맞힌다고 가정한 시뮬레이션이다.

## 7단계 인쇄된 쪽 번호 비교

[실험 설계](docs/stage07.md)는 비교 실행 전 커밋 93f21fc에서 고정했다. notebooks/07-footer.ipynb는 저장된 OCR 원문과 CNN 특징으로 분류층을 직접 학습한다. Python, PyTorch, IPython이 있는 CPU 환경에서 네트워크 없이 실행할 수 있다. templates/footer.py의 세 함수를 작성한다. 2·4·5·6단계 제출 함수의 일부를 그대로 가져와 사용한다.

입력 재생성은 `python -m tools.prepare_footer`를 사용한다. Tesseract 5.5.0과 eng 언어 데이터, Pillow, PyTorch CPU 2.11.0, torchvision 0.26.0이 필요하다. 첫 실행에는 공식 가중치 다운로드가 필요하며 --weights로 로컬 캐시를 지정할 수 있다. 출력은 records/07/inputs.json과 features.f32이며, nbformat 5에서 `python -m tools.build_footer`로 노트북을 다시 만든다.

Codex 임시 구현으로 10개 검사, 누락된 전체 쪽 수 비교를 감지하는 변이 검사, 세 시드의 분류층 학습과 ZIP 저장을 확인했다. 가상 서식의 쪽 번호가 32/32로 모두 읽혔다. 검토 전 완전 일치 평균은 이미지 쌍 1/6, 결합 6/6, 추론 때 번호를 가린 결합 모델 1/6이었다. 쪽 번호만 보는 규칙도 6/6이었다. 검토 후 동종 경계 누락은 이미지 쌍과 결합 모두 0건이라 사전 기준을 충족하지 않았다. 실제 문서나 새로운 양식에 대한 독립 평가 전이다. 이 임시 결과는 사용자가 작성한 7단계 코드의 결과로 집계하지 않는다.

### 7단계 제출본 검증

models/footer.py는 사용자가 제출한 be917dfa다. records/07/submission.json은 제출 기록, records/07/recheck.json은 Codex의 재실행이다. `python -m tools.recheck_footer`로 세 시드의 분류층 학습을 재현한다. 검사 10건이 통과했고 65개 경계 × 4가지 입력 조건 × 3개 시드의 판정 780개가 일치했다. 최대 로짓 절대 차이는 4.77e-7 이하였다. 시드 37의 현재 쪽 모델에서 선택 위치 6개의 순서가 일부 달랐지만 집합과 채점 결과는 일치했다.

## 8단계 새 합성 양식 평가

Codex가 [평가 계획](docs/stage08.md)과 정답·이미지 해시(578316e), 채점 코드(56072ca)를 먼저 고정하고 추론했다. 두 양식 계열에 각각 6거래, 거래당 12쪽과 실제 경계 5개다. 거래 12건에 조건 4개를 짝지어 총 576쪽을 렌더링했다. 비교 단위는 12거래다. 원시 로짓, 모의 검토 위치, 규칙의 보류, OCR 원문과 채점 결과는 records/08/results.json에 있다. 고객 문서나 공개 벤치마크 평가로 해석하지 않는다.

| 조건 | 쪽 번호 정독 / 144쪽 | 첫 쪽 규칙 보류 / 132곳 | 두 쪽 모델 완전 일치 / 12 | OCR 결합 완전 일치 / 12 | 결합 동종·이종 누락 / 60곳 |
|---|---:|---:|---:|---:|---:|
| 원본 | 144 | 0 | 0 | 12 | 0·0 |
| 전면 흐림 | 12 | 120 | 0 | 0 | 12·48 |
| 번호 미인쇄 | 해당 없음 | 132 | 0 | 0 | 12·48 |
| 하단 중앙으로 이동 | 0 | 132 | 0 | 0 | 12·48 |

검토 전 세 시드 평균이다. 원본은 첫 쪽 규칙도 12개를 맞혔다. 원본의 두 쪽 모델은 과분할이 평균 69.33곳이었지만 동종 누락은 0이라 결합의 엄격한 동종 누락 감소 요건은 충족할 수 없었다. 나머지 세 조건에서 결합 모델은 새 경계를 하나도 찾지 못했다. 검토 위치 13곳에 정답을 제공해도 완전 일치 수는 그대로였다. 고정 우하단 영역은 중앙으로 이동한 번호를 읽을 수 없고 훈련 자료에서는 번호 누락을 경험하지 못했다. 이 평가로 결합 모델을 채택하지 않는다. 추후 개선은 별도 개발 자료에서 진행하고 새로운 시험 묶음을 준비한다.

아래 명령은 저장된 학습 특징으로 모델을 재구성하고 8단계 이미지를 다시 렌더링해 OCR과 CNN을 실제 실행한다. 7단계와 동일한 환경에 Noto CJK Sans·Serif 글꼴이 필요하다. 동일한 OCR 영역 픽셀은 캐시해 한 번만 읽는다. 가중치는 --weights로 지정할 수 있다.

```sh
python -m tools.holdout_forms
python -m tools.evaluate_holdout
python -m unittest discover -s tests
python -m tools.build_audit
```

사용자 직접 구현용 notebooks/08-audit.ipynb는 저장 결과를 포함해 CPU와 표준 라이브러리로 재채점한다. 템플릿은 templates/audit.py다. Codex는 임시 구현으로 검사 10건과 ZIP 출력을 확인하고 이전 오답을 덮어쓰는 결함이 검출되는지 확인했다.

### 8단계 제출본 검증

evaluation/audit.py는 사용자 제출본 74102111이다. records/08/submission.json은 사용자의 저장 결과 재채점 기록, records/08/recheck.json은 Codex의 재현 기록이다. `python -m tools.recheck_audit`로 해시 일치와 검사 10건, 추가 무작위 500건을 확인한다. 4조건 × 3시드 × 4방식 × 132개 위치의 로짓 6,336개를 대조했다. 채택 기준은 네 조건 모두 미충족이었다. 이 단계에서 사용자가 새 OCR이나 모델 추론을 실행한 것으로 집계하지 않는다.

## 9단계 판독 영역 탐색과 누락 학습

[개발 실험 설계](docs/stage09.md)에 따라 기존 8단계 자료를 개발용으로 전환했다. 8단계 결과를 덮어쓰지 않는다. tools/prepare_recovery.py에서 하단 12%의 가로 잉크 분포를 이용해 글자 영역을 찾고 원본과 선명도 보정본을 Tesseract로 읽는다. 기존 고정 영역 원문도 후보에 포함한다. 첫 탐색에서 흐린 글자가 빠져 배경 밝기에 따라 전경을 구분하도록 조정했다. 9단계의 입력·근거 좌표와 CNN 특징은 records/09에 있다.

```sh
python -m tools.prepare_recovery
python -m tools.build_recovery
```

8단계와 같은 환경 및 가중치를 쓴다. notebooks/09-recovery.ipynb는 CPU에서 오프라인으로 실행한다. templates/recovery.py의 세 함수는 사용자가 직접 작성한다. 저장된 OCR과 이미지 특징을 이용해 학습할 때만 입력을 가리고 두 판독 방식과 두 학습 방식을 교차한다. 8단계의 기존 결합 모델 로짓을 허용 오차 안에서 재현해야 한다.

Codex 임시 구현으로 로컬 Jupyter에서 10건 통과, 충돌 무시 오류 검출, 세 시드 재학습, ZIP 내용까지 확인했다. 검토 전 개발 묶음 전체 일치 수의 평균은 아래와 같다.

| 조건 | 고정 | 탐색만 | 누락 학습만 | 둘 다 |
|---|---:|---:|---:|---:|
| 선명 | 12 | 12 | 12 | 12 |
| 흐림 | 0 | 0 | 0 | 2 |
| 미인쇄 | 0 | 0 | 0 | 0 |
| 하단 중앙 | 0 | 12 | 0 | 12 |

흐린 페이지의 올바른 번호는 12→60/144쪽이었다. 미인쇄 조건에서 두 변경을 적용하면 평균 누락은 60→47, 과분할은 0→10이었다. 전체 개선을 주장하지 않는다. 사용자 코드 제출 후 별도 기록으로 검증하고 이후 평가는 새 양식을 사용한다.

### 9단계 제출본 검증과 별도 합성 시험

models/recovery.py는 사용자 제출본 9c470de0이다. records/09/submission.json은 사용자의 개발 실험, recheck.json은 Codex가 세 시드로 재학습한 결과다. 입력·코드 해시와 10개 검사, 경계 6,336개 및 검토 순서가 일치했다. 최대 로짓 절대 차이는 7.16e-7 이하였다.

[별도 시험 계획](docs/recovery-holdout.md)과 새 서식 및 정답은 f2446ac, 채점 코드는 44e314b에서 추론 전 고정했다. Codex가 사용자 코드로 분류층 6개의 해시를 확인하고 Tesseract와 ResNet-18을 실행했다. 양식 3계열에 각 6거래, 거래당 6문서(10·12·14쪽)다. 216쪽 × 5조건인 1,080장 중 부분 누락 조건은 기존 변형과 같은 쪽을 포함한다. 픽셀 고유본은 864장이다. 통계 단위는 18거래다. 고객 서류나 실제 접수 운영 자료를 사용하지 않았다.

**검토 전 묶음 완전 일치 수**는 18건 중 세 시드 평균이다. 행은 같은 거래를 변형한 조건이다.

| 인쇄 조건 | 고정 | 탐색만 | 누락 학습만 | 두 변경 |
|---|---:|---:|---:|---:|
| 선명 | 18 | 18 | 18 | 18 |
| 흐림 | 2 | 3 | 2 | 3.33 |
| 미인쇄 | 0 | 0 | 0 | 0 |
| 위치 변경 | 0 | 18 | 0 | 18 |
| 부분 누락 | 12 | 18 | 10.33 | 15.67 |

위치 변경은 탐색만으로도 216쪽의 번호를 모두 읽었다. 이 조건은 단순 OCR 첫 쪽 규칙도 18/18이었다. 부분 누락에서는 탐색만 사용한 결합 모델이 18건을 맞혔지만 같은 OCR 원문을 사용한 단순 규칙은 108곳을 보류해 0건이었다. 다만 번호 유무가 문서 단위로 번갈아 나오는 제한된 실험이다. 흐림은 탐색 시 정독이 32→80쪽으로 늘었지만 4쪽은 잘못 읽혔다. 탐색과 누락 학습을 함께 쓰면 검토 전 과분할이 평균 0→8.67회로 늘었다. 번호가 전혀 없으면 두 변경을 합쳐도 완전 일치가 0건이었다.

조건별 후보 198개 중 19개를 정답으로 교정한 모의 검토 후에 사전 기준을 통과한 것은 탐색만 적용한 경우 위치 변경과 부분 누락, 두 변경을 적용한 경우 위치 변경뿐이다. 선명한 조건은 기준의 동종 누락이 이미 0이므로 엄격한 감소가 불가능하다. 전 조건 채택 기준을 충족한 모델은 없다. 이 결과로 출력 임계값을 변경하지 않았다.

- [조건별·시드별 집계](records/10/summary.csv)와 [원시 OCR·좌표·로짓·검토 대상](records/10/results.json), [정답과 렌더링 해시](records/10/manifest.json)
- fixed는 고정 판독, search는 하단 탐색 추가, _drop은 누락 학습 추가다. before는 원 판정, review는 정답 교정 모의 검토다.
- 이전 단계와 동일한 CPU 환경 및 가중치가 필요하다. 해시가 고정된 분류층과 이미지 재현에는 동일한 PyTorch·Pillow·글꼴·실행 환경이 필요하다. 환경 차이로 해시가 다르면 자동으로 검증을 중단한다. 명령은 저장소 루트에서 실행한다.

```sh
python -m tools.recheck_recovery
python -m tools.unseen_forms
python -m tools.evaluate_recovery
python -m unittest discover -s tests
```

## 10단계 ONNX FP32 변환

notebooks/10-onnx.ipynb에서 templates/export_packet.py의 세 부분을 구현한다. 학습 시드 14의 원본 학습 분류층(누락 학습 미적용)을 사용한다. 1회 인코딩 후 인접 특징을 짝짓는다. 동적 길이 P에 대해 경계 수는 P-1이다. OCR, 하단 탐색과 단서 계산은 모델 외부에서 수행한다. ONNX에 포함하는 것은 정규화된 이미지에서 특징을 추출하는 CNN과 단서 결합, 분류층이다. 변환 점검용 입력은 3단계 가상 페이지를 조합한 것으로 독립 성능 시험에 재사용하지 않는다.

### 10단계 제출본 검증

사용자가 작성한 [변환 코드](serving/export_packet.py)와 [Kaggle 실측 원본](records/10/submission.json)을 보존했다. Codex가 [같은 코드를 다시 실행](records/10/recheck.json)해 소스, CNN 가중치, 시드 14 분류층, 9단계 코드, 이미지 해시와 OCR 입력을 대조했다. 앞서 작성한 [임시 구현 점검](records/10/codex_smoke.json)은 아래 비교에서 제외했다.

두 환경 모두 10개 검사를 통과했다. 20쪽 입력의 앞 2·5·13·20쪽에서 각각 1·4·12·19개 로짓을 비교했다. 앞부분이 겹치는 총 36회 비교에서 기존 쌍별 추론과 ONNX의 경계 판정 차이는 0건이었다. PyTorch 묶음 추론과 ONNX 사이 최대 절대 오차는 Kaggle 1.43e-6, 로컬 7.15e-7이다. 이는 변환 일관성 검사다. 1쪽이면 추론을 생략하며 Python 래퍼에서 1~20쪽 범위와 단서 개수를 검사한다.

| CPU 2스레드, 단위 ms | PyTorch 중앙값 | ORT 중앙값 | PyTorch p95 | ORT p95 |
|---|---:|---:|---:|---:|
| 사용자 Kaggle · ORT 1.23.2 | 201.60 | 145.00 | 236.62 | 157.98 |
| Codex 로컬 · ORT 1.21.0 | 105.56 | 91.93 | 125.81 | 139.14 |

두 런타임 모두 5쪽을 한 번에 인코딩한다. 준비 3회 뒤 순서를 교대로 바꿔 각 30회 측정하고 p95는 정렬한 29번째 값으로 계산했다. Kaggle에서 모델 추론 중앙값이 28.1% 감소했다. 로컬에서는 중앙값이 줄었으나 p95는 늘었다. PDF 읽기, 이미지 전처리, OCR과 세션 생성 비용은 포함하지 않았다. PyTorch는 양쪽 2.11.0 CPU다. 두 실행에서 ONNX 파일 크기는 44,709,131바이트로 같고 기록된 SHA-256은 다르다. 제출 ZIP에는 그래프 자체가 없어 해시 차이의 원인은 확인하지 못했다. 두 환경의 ONNX 로짓 간 최대 차이는 3.58e-7이다.

저장소 최상위에서 아래와 같이 재현한다. 로컬 검증 환경은 Python 3.12.14, torch 2.11.0 CPU, torchvision 0.26.0, ONNX 1.17.0, onnxruntime 1.21.0이며 NumPy, Pillow, nbformat이 필요하다. 첫 실행은 공식 CNN 가중치를 받는다. 재실행 파일은 별도 폴더에 생성되며 제출 원본을 덮어쓰지 않는다.

```sh
mkdir -p /tmp/credit-intake-replay
python -m tools.recheck_packet /tmp/credit-intake-replay
python -m unittest discover -s tests
python -m tools.build_quant
```

## 11단계 CNN 정적 양자화

[노트북](notebooks/11-int8.ipynb)을 Kaggle CPU, Internet ON으로 연다. [작성할 네 부분](templates/quantize_packet.py)은 보정 순회 초기화, 다음 묶음 반환, Conv 정적 양자화, 중앙값과 p95 집계다. 10단계 제출 코드를 내장했다. QDQ 형식의 채널별 INT8 가중치와 UINT8 활성값을 쓴다. 분류층은 FP32로 유지한다. [검사기](tools/check_quant.py)가 실제 그래프와 추론 결과를 검사한다.

보정용 r1과 개발용 r2는 각각 가상 원본 7건 16쪽으로 6묶음을 구성한다. 그룹 간 문서 ID, 쪽 키, 이미지 바이트가 겹치지 않는다. 그룹 내에서 같은 쪽을 재사용하며 양식도 공유한다. 65개 위치 중 고유 쌍은 22개다. 저장된 쪽 번호 단서와 모두 누락된 단서를 각각 시험한다. 판정 변화, 누락과 과분할, 전체 경계가 맞는 묶음 수, 파일 크기와 5쪽 모델 단독 시간을 함께 기록한다. 새 서식 일반화 시험에 쓰지 않는다.

Codex가 로컬 Jupyter에서 임시 구현으로 검사했다. [ORT 1.21.0](records/11/codex_smoke.json)과 [ORT 1.23.2](records/11/codex_smoke_ort123.json)의 사전 점검 결과는 사용자 제출 실적에서 제외한다. 미작성 상태에서 ZIP을 만들지 않고 p95 순번을 잘못 계산한 구현을 거부하는지도 확인했다. 결과 ZIP에는 작성 코드와 validation.json만 담는다.

### 11단계 제출본 검증

사용자가 [보정 순회·정적 양자화·지연시간 집계](serving/quantize_packet.py)를 구현했다. Codex가 [제출 원본](records/11/submission.json)의 30회 실측과 조건별 65개 로짓, 원본 문서 ID에서 만든 정답을 대조했다. [재실행 기록](records/11/recheck.json)의 audit에 환경 간 차이를 남겼다. 사용자 제출의 FP32 해시는 10단계 Kaggle 기록과 같다. 비교에는 같은 세션에서 측정한 11단계 값을 사용했다.

| 5쪽 · 준비 3회 후 각 30회 | FP32 | Conv INT8 | 감소율 |
|---|---:|---:|---:|
| 파일 바이트 | 44,709,131 | 11,316,225 | 74.7% |
| Kaggle 중앙값 ms | 151.40 | 101.94 | 32.7% |
| Kaggle p95 ms | 186.87 | 134.47 | 28.0% |
| 로컬 중앙값 ms | 87.79 | 27.73 | 68.4% |
| 로컬 p95 ms | 117.39 | 49.55 | 57.8% |

두 환경 모두 ORT 1.23.2 CPU 2스레드로 실행했다. Kaggle은 Python 3.13.18, ONNX 1.23.2, 로컬은 Python 3.12.14, ONNX 1.19.1이다. 크기는 같지만 두 그래프의 해시는 환경 간에 다르다. 재실행에서 제출본 대비 로짓 최대 절대차는 FP32 약 9.54e-7, INT8 약 0.2644다. 판정 임계값 0에서 환경 간 변화는 없었다. 로그만으로 차이의 원인을 단정하지 않는다.

| 입력 단서 | FP32 → INT8 판정 변화 | 두 모델 각각 경계 누락 | 과분할 | 묶음 완전 일치 |
|---|---:|---:|---:|---:|
| 저장된 OCR | 0/65 | 0 | 0 | 6/6 |
| 번호 단서 전체 누락 | 0/65 | 21 | 0 | 1/6 |

누락 조건은 이미지 픽셀을 유지한 채 단서만 바꾼 대조군이다. 동종 서류 경계 2곳과 이종 경계 19곳을 놓쳤다. 동일 양식의 소규모 합성 개발 검사이므로 실제 접수 업무의 정확도 보존을 보장할 수 없다.

### PDF에서 개별 파일까지 · Codex가 추가한 통합 점검

[어댑터](serving/split_pdf.py)가 336×470 포인트 가상 서식을 PDFium으로 렌더링한다. 7단계 고정 우하단 Tesseract OCR을 실제로 실행하고 INT8 경계 모델의 후보 구간을 만든다. 구간별 쪽 번호와 총 쪽수가 모두 맞아야 pypdf로 내보낸다. 하나라도 누락·충돌하면 전체 묶음을 검수로 보내고 출력 파일을 만들지 않는다. 인쇄 번호가 없는 정상 서류도 보류하는 보수적인 규칙이다. 기업 식별·격리, 번호 위치 탐색, 일반 PDF 지원, 외부 전산 등록은 이 검사 범위에서 제외했다.

[실행 기록](records/11/split.json)은 각 3회다. 준비된 CPU 세션에서 PDF 바이트 입력부터 메모리에서 개별 PDF 생성 또는 보류 판정까지 측정했다. 파일 읽기·쓰기와 모델 준비 시간은 제외했다. 출력 파일은 다시 렌더링해 쪽 순서와 모든 픽셀을 원본과 대조했다.

| 합성 입력 | INT8 후보 구간 수 | 출력 | 중앙값 |
|---|---:|---|---:|
| 정상 13쪽 | 5 | PDF 5개 | 1,284 ms |
| 다른 신청서를 끼운 15쪽 | 6 | 1~3쪽과 4~5쪽을 분리해 PDF 6개 | 1,486 ms |
| 위 15쪽의 인쇄 번호를 실제로 지운 사본 | 1 | 검수 보류, PDF 0개 | 1,446 ms |

재현 환경은 위 로컬 환경과 torch 2.11 CPU, torchvision 0.26, NumPy, Pillow, IPython, nbformat, pypdfium2 4.30.1, pypdf 6.21.4, reportlab, Tesseract 5와 eng 데이터다. 처음 실행하면 ResNet 가중치를 받는다. 실행마다 빈 임시 디렉터리를 사용한다. CLI에서 노트북용 FileLink가 표시되는 경우 파일은 지정한 임시 디렉터리에 있다.

```sh
dest=$(mktemp -d)
python -m tools.recheck_quant "$dest"
OMP_THREAD_LIMIT=1 python -m tools.demo_split "$dest/pdf" "$dest/packet11-int8.onnx"
python -m unittest discover -s tests -v
python -m tools.build_document
```

## 12단계 여신 서류 5종 분류

[독립 실행 노트북](notebooks/12-document.ipynb)에서 [분류층 초기화·구간 특징 결합·학습 한 단계·보류 판정](templates/document.py)을 직접 작성한다. CPU만 사용한다. 입력은 저장된 7단계 특징과 11단계 Kaggle의 검수 전 INT8 구간이다. 분류층은 직접 학습한다. 5종은 여신 신청서, 사업자등록증, 재무제표, 납세증명서, 거래내역서다. 원본 7건으로 학습하고 별도 원본 7건을 재조합한 6묶음의 문서 위치 27개를 채점한다. 정답과 구간 양끝이 일치할 때만 분류를 채점한다. 분할 오류의 전파를 확인하기 위해 미검수 구간도 비교한다.

[미지원 가상 문서 생성기](tools/prepare_document.py)는 견적서, 참석 확인서, 점검표의 특징을 만든다. 재생성하려면 위 명령의 dest 경로로 `python -m tools.prepare_document "$dest"`를 실행한다. Noto Sans CJK 글꼴이 필요하다. 0.8은 실습용 고정 확률 기준이다. [Codex의 임시 실행](records/12/codex_smoke.json)에서 미지원 3건 중 1건이 잘못 통과했다. 사용자 실측과 구분한다. 학습과 추론을 확인하고 평균 특징 결함을 검출했으며 미작성 시 제출 ZIP이 생기지 않는지 확인했다.

### 12단계 제출본 재검증

[사용자 코드](models/document.py)는 각 구간의 첫 쪽과 전체 쪽 평균을 합쳐 1,024차원 입력을 만든다. 교차 엔트로피로 선형층을 학습하고 최대 softmax 값이 0.8 미만이거나 출력이 유한하지 않으면 보류한다. [제출 기록](records/12/submission.json)을 [로컬에서 재학습](records/12/recheck.json)했다. 동결된 7단계 특성, 11단계 경계 예측, 미지원 3장의 해시를 검사했다. PyTorch 2.11 CPU 1스레드, 시드 14, Adam 0.005, 전체 배치 80회다. 학습 손실은 1.7049에서 0.1629로 감소했다. 환경 간 최대 절대차는 손실 2.39e-7 미만, 확률 1.20e-7 미만이다. 판정 차이는 63개 출력 중 0개였다. 63은 조건별 출력 27+27+6과 미지원 3개의 합이다.

| 구간 입력 | 정답 | 오분류 | 보류 | 경계 불일치 | 전체 일치 |
|---|---:|---:|---:|---:|---:|
| 정답 구간 | 22 | 0 | 5 | 0 | 1/6묶음 |
| 번호 단서가 있는 INT8 구간 | 22 | 0 | 5 | 0 | 1/6묶음 |
| 번호 단서를 제거한 INT8 구간 | 1 | 0 | 0 | 26 | 1/6묶음 |

마지막 조건은 검수 전 오류 전파 시험이다. 정답 문서 26개에 일치하는 구간이 없었고, 여러 문서를 합친 잘못된 출력 구간은 5개였다. 11단계의 누락 경계 21개와 집계 단위가 다르다. 합성 개발 원본 7건이 27개 위치에 반복된다. 번호 단서가 있는 조건에서 보류 5개는 모두 같은 사업자등록증이다. 원본 기준 6건 정답, 1건 보류다.

[제목 원문과 판정](records/12/evidence.html)을 내려받아 확인할 수 있다. 사업자등록증은 1순위가 맞아도 69.15%로 보류됐고, 별도 미지원 3건 중 시설 점검표는 납세증명서 84.70%로 잘못 통과했다. 최대 확률 하한 하나로 둘을 동시에 해결할 수 없다. 수치는 모델의 softmax 출력이다. 문서가 정확할 확률로 보정하지 않았다.

## 13단계 제목 OCR과 분류기 대조

[노트북](notebooks/13-title.ipynb)에서 [정규화, 두 판독의 일치 확인, 분류 결과와 대조](templates/title_review.py)를 작성한다. 같은 자료를 중복 없이 7+3건으로 평가한다. [OCR 근거](records/13/titles.json)는 336×470 이미지의 첫 쪽 고정 영역 (10,51)~(327,101)을 2배와 3배로 확대한 뒤 Tesseract 5.5.0 kor, PSM 7로 읽은 원문, 단어 위치, OCR 점수다. 좌표는 원본 픽셀 기준이며 오른쪽과 아래 끝은 제외한다. 로컬의 한국어 모델 파일을 재사용했고 해시는 기록에 포함했다. 노트북은 이 저장본과 12단계 확률을 사용한다.

[Codex의 임시 구현 시험](records/13/codex_smoke.json)에서 제목 단독과 두 방식의 대조는 모두 지원 7건 정답, 미지원 3건 보류였다. 제목 단서만 제거하면 두 방법 모두 지원 7건까지 보류했다. 이 자료에서는 대조 방식의 추가 이익을 입증할 수 없다. 같은 제목을 두 배율에서 읽으면 같은 오류가 반복될 수 있다. 이후 독립 시험은 아래와 같이 별도 자료로 수행했다. 임시 구현은 사용자 작업에 포함하지 않았다.

저장소 최상위에서 실행한다. 첫 두 명령은 저장된 자료를 사용한다. OCR 재생성과 실습 파일 생성에는 기존 개발 환경에 Noto Sans CJK, Pillow, nbformat이 필요하다. OCR 재생성만 별도 Tesseract 실행 파일과 kor.traineddata가 필요하다. 마지막 명령은 저장된 OCR을 그대로 쓸 수도 있다.

```sh
python -m tools.recheck_document
python -m unittest discover -s tests -v
# 선택 사항 · 아래 경로를 kor.traineddata가 있는 폴더로 지정
python -m tools.prepare_titles /path/to/tessdata
python -m tools.build_titles
```

### 13단계 제출본과 독립 합성 시험

사용자가 [공백 처리·제목 일치·교차 검증](models/title_review.py)을 작성했다. Codex가 [제출 기록](records/13/submission.json)을 [재검증](records/13/recheck.json)했다. 구현 검사 23건, 두 조건의 문서별 판정과 집계가 일치했다. 제출 노트북은 저장한 확률과 OCR을 사용했다. 로컬에서 OCR 20개도 다시 실행해 단어와 좌표까지 대조했다. 개발용 지원 원본 7건과 미지원 3건은 제목 방식과 교차 검증이 모두 맞혔다.

독립 시험은 Codex가 수행했다. 추론 전 로컬 커밋 `03e8129`에 [계획](docs/title-holdout.md), [코드 및 학습 입력 해시](records/13/holdout/lock.json), [정답과 이미지 해시](records/13/holdout/manifest.json)를 고정했다. 3개 새 서식군, 6개 가상 기업의 원본 48건(지원 30, 미지원 18)이다. 기본·흐림·위치 이동·본문 충돌은 같은 원본에서 만든 네 조건이다. 192개 판정 입력에 대해 두 번씩 CNN과 한국어 OCR을 실행했다. 두 실행의 결과 파일 SHA-256은 `4aae7ff919233dba066bdf7c9b4bdc2c82356209500ef4b7508e17f58666a1f2`로 일치했다. 결과를 확인한 뒤 분류기, 판독 영역, 임계값, 정책을 수정하지 않았다.

| 기본 조건 | 지원 정답 | 오분류 | 보류 | 미지원 오통과 |
|---|---:|---:|---:|---:|
| 분류기 | 2 | 4 | 24 | 3/18 |
| 제목 단독 | 30 | 0 | 0 | 0/18 |
| 교차 검증 | 8 | 0 | 22 | 0/18 |

교차 검증은 분류기보다 정답 6건이 늘고 보류 2건이 줄었다. 제목과 CNN 1순위의 불일치로 지원 22건을 보류했다. 사전 기준에서 분류기 대비 개선, 제목 단독 대비 개선 실패다. 제목 흐림에서 교차 검증은 6/30건 정답, 24건 보류였다. 이동 시 고정 영역에서 제목을 읽지 못해 지원 문서 전부를 보류했다.

- 제목·본문 충돌은 48건 모두 보류가 정답이다. 분류기 4건, 제목 단독 48건, 교차 검증 4건이 통과했다. 교차 검증의 네 건은 모두 신청서 제목을 붙인 거래내역서다. 문서 H01-05는 모델의 신청서 점수가 59.43%였는데 제목과 1순위가 일치해 통과했다. 이미지 분류기 역시 제목이 포함된 페이지를 보므로 독립된 본문 검사가 필요하다. 분류기의 오통과 4건과 교차 검증의 오통과 4건은 동일한 원본이 아니다.
- [조건·서식별 집계](records/13/holdout/summary.csv) · [문서별 확률·두 OCR 판독·단어 상자·사유](records/13/holdout/results.json). 비교 화면은 이 기록과 재생성한 첫 쪽으로 동작한다. 390px와 1280px에서 조건별 192개 조합의 이미지 로딩과 판정 전환을 검사했다.
- 정답 구간으로 분류를 분리해 검사했다. 실제 고객 문서, 범용 PDF, 자동 등록 성능을 검증하지 않았다. 12단계 소규모 학습 자료를 유지했고 개발 자료와 일부 글꼴 및 용지 크기를 공유한다.

## 14단계 신청금액 KIE

[노트북](notebooks/14-amount.ipynb)에서 [금액과 단위 해석, 구간 내 행 선택, 금액 상태](templates/application_amount.py)를 구현한다. [별도 개발 자료](records/14/ocr.json)는 합성 12묶음이고 각각 다른 신청서가 다음 쪽에 있다. 고정된 셀 좌표에서 한국어 OCR을 실행해 둔 자료다. 노트북은 신청서 구간과 셀 판독을 제공한다. 본문에서 신청금액을 확인하고 원문 좌표를 연결하는 한 필드가 범위다. 13단계 판정을 변경하거나 자동 등록에 연결하지 않았다.

Codex가 [임시 구현](records/14/codex_smoke.json)으로 24건의 검사와 노트북 실행을 확인했다. 읽을 수 있는 6건과 보류 대상 6건을 분리했고 구간 검사 누락 결함과 미작성 상태를 시험했다. 사용자 성능으로 집계하지 않는다.

### 로컬 재현

저장소 최상위에서 실행한다. Python 3.12.14, PyTorch 2.11.0 CPU, torchvision 0.26.0 CPU, Pillow 13.0.0, Tesseract 5.5.0, Noto Sans/Serif CJK, NumPy, nbformat, ONNX와 ONNX Runtime이 필요하다. 모델 파일은 ZIP에서 제외했다. [tessdata_fast 한국어 가중치](https://github.com/tesseract-ocr/tessdata_fast/blob/main/kor.traineddata)와 최초 실행 시 받는 ResNet-18의 해시를 검사한다. 환경이 달라 픽셀 해시가 바뀌면 평가를 중단한다.

```sh
work=$(mktemp -d)
curl -fLsS https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/kor.traineddata -o "$work/kor.traineddata"
python -m tools.recheck_titles "$work"
python -m tools.evaluate_titles "$work" "$work" "$work/results"
cmp records/13/holdout/results.json "$work/results/results.json"
python -m tools.title_report "$work/title-review-13.html"
python -m unittest discover -s tests
python -m tools.build_amount
```

### 14단계 제출본 재검증

사용자는 [원 단위 변환, 구간 내 신청금액 선택, 상태 판정](extract/application_amount.py)을 구현했다. [제출본](records/14/submission.json)은 저장된 OCR을 사용했다. Codex가 합성 개발 12묶음 24쪽을 다시 만들고 32개 행의 라벨·값·위치와 선택된 모든 근거를 [재검증](records/14/recheck.json)했다. 검사 24건이 통과했다. 정답 금액 6건 중 양수 5건은 ready, 명시된 0원은 nonpositive였다. 나머지 6건은 판독 불가 4건, 충돌 1건, 라벨 누락 1건으로 보류했다. 다음 쪽의 다른 신청서가 섞인 경우는 없었다. ready는 양수인 신청금액이 다음 검사를 받을 수 있다는 뜻이다. 실제 전산에는 전송하지 않았다.

### 새 양식 2종에서의 합성 시험

Codex가 [사전 계획](docs/amount-holdout.md), [문서·정답·이미지 및 코드 해시](records/14/holdout/manifest.json), [실행 코드](tools/amount_trial.py)를 로컬 커밋 `7593351`에 고정한 뒤 평가했다. J·K 각 12건으로 원본은 총 24건이며 기본·흐림은 쌍을 이룬다. 금액이 있는 원본 12건은 양수 10건과 0원 2건이다. 나머지 12건은 보류가 정답이다. 셀 좌표와 문서 구간은 제공했으며 글자를 읽고 단위를 처리하는 과정을 점검했다.

| 입력 | 정확한 금액 | 오기입 | 누락 | 안전 보류 | 근거 부족 기입 |
|---|---:|---:|---:|---:|---:|
| OCR 전 정답 문자열 | 12 | 0 | 0 | 12 | 0 |
| 기본 이미지 OCR | 12 | 0 | 0 | 12 | 0 |
| 가우시안 흐림 1.35 | 10 | 0 | 2 | 11 | 1 |

[원시 행과 좌표, 상태, 채점](records/14/holdout/results.json)을 두 번 재현했다. 두 실행의 파일 SHA-256은 77e59339c5bdc0ce291bf5803b45959e8c77bfde7b623bf2f418e66ffe03bec0으로 일치했다. 오기입 열은 정답 금액이 있는 경우만 센다. 흐림에서 실제로는 잘못된 금액 1건이 ready가 됐다. 근거 행을 24건 모두 제대로 골라도 그 안의 숫자는 잘못 읽힐 수 있다.

- K11에서 원문 `71,11 원`은 쉼표 위치가 잘못돼 보류해야 한다. 기본 OCR은 `71.11원`으로 읽어 보류했고 흐림 OCR은 `7111 원`으로 읽어 7,111원을 통과시켰다. 이 조건에서 무인 전달을 허용하지 않는다.
- K01의 71,750,000원은 흐림에서 `71,.750,.000 원`으로 변했다. K05의 두 근거 중 하나가 `71.000 원`으로 변했다. 두 경우 모두 보류했다.
- 별도 회귀 시험에서 13단계가 신청서로 잘못 통과시킨 거래내역서 4건은 본문에 신청금액 행이 없어 4건 모두 막혔다. 같은 단계가 신청서로 분류한 기본 조건의 진짜 신청서 4건 중 2건만 3천만 원을 추출했다. 다른 2건은 쉼표가 마침표로 판독돼 보류했다. 이미 본 선별 자료이므로 위 독립 점수에 포함하지 않았다.

## 15단계 금액 원본 대조

[노트북](notebooks/15-amount-review.ipynb)에서 [잉크 열 구간 탐색, 아래쪽 작은 획 세기, 전달 여부 판정](templates/amount_review.py)을 작성한다. 14단계의 제출 함수를 내장했다. [준비된 자료](records/15/cells.json)는 실제 합성 금액 칸과 2배 확대 OCR 및 원본 크기 선명화 OCR이다. 노트북에서 픽셀 분석과 판정만 실행한다. OCR은 로컬에서 만들어 저장했다. 두 OCR은 같은 엔진을 사용하므로 함께 틀릴 수 있다. 금액을 보정하지 않고 다음 검사로 전달할지 결정한다.

[Codex 임시 구현](records/15/codex_smoke.json)은 실습 사전 점검이다. 14단계에서 이미 본 흐림 원본 24건 중 양수 정답 10건의 정상 전달은 기존 8건, 재판독 7건, 획 대조 5건이었다. 위험 전달은 각각 1·1·0건이다. K11의 두 판독은 모두 쉼표를 놓쳤다. 작은 획을 세는 검사가 이 사례를 보류했으나 양수 보류가 2건에서 5건으로 늘었다. 새 개발 원본 12건의 흐림 조건에서도 정상 전달이 6건에서 3건으로 줄었다. 결과를 본 뒤 설계한 대책이므로 독립 성능이 아니다. 이 임시 시험과 사용자 제출 결과는 구분한다.

### 재현

위 13단계 환경과 같은 한글 가중치가 필요하다. 직접 작성할 15단계 노트북만 실행할 때는 CPU와 NumPy, Pillow, IPython이면 된다. 서버가 필요 없는 비교 HTML은 저장된 결과를 표시한다.

```sh
work=$(mktemp -d)
curl -fLsS https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/kor.traineddata -o "$work/kor.traineddata"
python -m tools.recheck_amount "$work"
python -m tools.amount_trial "$work" "$work/results.json"
cmp records/14/holdout/results.json "$work/results.json"
python -m tools.amount_report "$work/amount-review-14.html"
python -m unittest discover -s tests
python -m tools.build_amount_review
```

### 15단계 제출본 재현과 새 합성 금액 칸 시험

사용자는 [열 구간 추출·작은 획 계산·금액 검토](extract/amount_review.py)를 구현했다. [제출 원본](records/15/submission.json)에서 실행한 것은 저장된 두 OCR 결과와 회색조 칸을 이용한 판정이다. Codex는 [재실행](records/15/recheck.json)에서 19개 검사를 통과하고 80개 금액 칸의 원문 판독과 입력 이미지, 36개 원본의 조건별 판정과 근거를 대조했다. 흐린 K11은 두 OCR이 모두 7,111원을 제시했으나 작은 획이 1개 남아 보류했다. 기존 흐림 회귀 입력 24건에서 정상 양수 전달은 8건에서 5건으로, 위험 전달은 1건에서 0건으로 바뀌었다.

Codex가 [계획](docs/amount-review-holdout.md), [입력과 코드 해시](records/15/holdout/manifest.json), [채점 코드](tools/review_trial.py)를 로컬 커밋 `900bc41`에 고정하고 새 금액 칸을 평가했다. 두 인쇄 조건에 각 20개 원본을 사용했다. 전체 원본 40개 중 24개는 양수이며 나머지 16개는 비정상 표기 또는 0원이다. 기본과 흐림은 같은 원본의 변형이다. 두 번 실행한 [원시 결과](records/15/holdout/results.json)의 SHA-256은 981a9476510b2e5b608390ef9e561dfc02f6d14b5aa3dae846b36e148326d861로 일치했다.

| 화질 | 방법 | 정상 전달 | 위험 전달 | 양수 보류 | 나머지 보류 |
|---|---|---:|---:|---:|---:|
| 기본 | 기존 | 23 | 0 | 1 | 16 |
| 기본 | 재판독 | 21 | 0 | 3 | 16 |
| 기본 | 재판독과 획 검사 | 21 | 0 | 3 | 16 |
| 흐림 | 기존 | 14 | 1 | 10 | 15 |
| 흐림 | 재판독 | 14 | 1 | 10 | 15 |
| 흐림 | 재판독과 획 검사 | 12 | 1 | 12 | 15 |

흐림 L18의 원문은 `43 962 원`이다. 이번 문법은 숫자 안 공백을 금지한다. 두 판독 모두 공백을 없앴고 작은 획은 0개여서 43,962원이 통과했다. L05와 L08에서는 쉼표가 있어도 작은 획을 세지 못해 올바른 값까지 보류했다. 등록한 개선 기준에 미달해 이 검사를 자동 전달 경로에 적용하지 않았다. 이 시험은 금액 칸에 한정된다. 문서 종류와 행 선택, 실제 금융 문서 성능은 측정 범위 밖이다. 비교 HTML은 저장된 판정과 픽셀을 표시한다. 모바일 390px와 PC 1280px에서 각각 82개 조합을 검사했다.

## 16단계 신청서와 등록증 대조

[실습 노트북](notebooks/16-company.ipynb)에서 [값 정리, 버전·구간별 근거 선택, 문서 대조](templates/company_pair.py)를 작성한다. [합성 접수 12건](records/16/pairs.json)은 24쪽의 고정 셀에서 Tesseract로 읽은 OCR과 좌표를 담는다. 이전 버전 행은 의도적으로 삽입한 검사 입력이다. 기업번호 6자리는 모의 식별자다. 1쪽과 2쪽의 구간과 종류를 제공한다. 분할·분류·OCR을 다시 실행하지 않으며 금액 검수와 실제 등록은 별도다. Codex가 [임시 구현](records/16/codex_smoke.json)으로 노트북과 23개 검사를 실행했다. 이전 버전을 제외하지 않는 결함과 미작성 상태를 점검했다. 사용자 구현 결과로 집계하지 않는다.

아래는 15단계 시험을 재현하고 16단계 실습을 생성하는 명령이다. 노트북만 실행할 때는 CPU와 Python 표준 라이브러리, IPython으로 충분하다.

```sh
work=$(mktemp -d)
curl -fLsS https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/kor.traineddata -o "$work/kor.traineddata"
python -m tools.recheck_amount_review "$work"
python -m tools.review_trial "$work" "$work/results.json"
cmp records/15/holdout/results.json "$work/results.json"
python -m tools.review_report "$work/ink-check-15.html"
python -m unittest discover -s tests
python -m tools.build_company_pair
```

### 제출본 재현과 새 합성 양식 평가

사용자가 작성한 [세 함수](extract/company_pair.py)와 [제출 결과](records/16/submission.json)를 그대로 보존했다. Codex는 [재검증](records/16/recheck.json)에서 소스와 입력 해시를 확인했다. 23개 검사를 다시 실행하고 합성 12건의 24쪽을 다시 판독해 근거 73개와 판정을 대조했다. 정상 일치 4건, 필요 보류 8건이었다.

Codex가 새 두 양식 N·O에 대해 [평가 계획](docs/company-holdout.md)과 [입력·규칙 해시](records/16/holdout/manifest.json)를 로컬 커밋 `8630a79`에서 고정했다. 합성 접수 24건은 정상 12건과 보류 대상 12건으로 구성했다. 기본 48쪽에 등록증의 흐린 사본 24쪽을 추가했다. 화질별로 같은 접수를 비교했다. 문서 구간·종류·셀 좌표를 제공했다. Tesseract 5.5.0과 kor fast로 194개의 고유 셀을 판독하고 동일 픽셀의 결과를 재사용했다. 두 번 실행한 [개별 판정과 집계](records/16/holdout/results.json)가 바이트 단위로 일치했다.

| 입력 | 대조 | 잘못 통과 | 정상 통과 | 불필요 보류 | 필요 보류 |
|---|---|---:|---:|---:|---:|
| 원문 문자열 | 번호 | 8 | 12 | 0 | 4 |
| 원문 문자열 | 세 항목 | 0 | 12 | 0 | 12 |
| 기본 OCR | 번호 | 8 | 12 | 0 | 4 |
| 기본 OCR | 세 항목 | 0 | 6 | 6 | 12 |
| 등록증 흐림 OCR | 번호 | 1 | 1 | 11 | 11 |
| 등록증 흐림 OCR | 세 항목 | 0 | 0 | 12 | 12 |

기본 화질에서 정상 통과가 감소해 사전 개선 기준을 충족하지 못했다. 정상 통과는 두 문서가 실제로 같은 기업이라는 판정만 센다. Z01의 상호 ‘모의 솔빛상사’는 양쪽에서 ‘모의 솔빚상사’로 읽혔다. 세 항목이 원문과 모두 맞은 정상 통과는 5건이다. Z13~Z18은 등록증의 ‘상호’를 ‘상이’로 읽어 모두 보류했다. 흐림에서는 24건 전부가 보류됐다. 자료를 보고 규칙을 수정하지 않았다. 실문서 성능이나 무인 연동의 안전성을 입증하지 않는다.

검수 HTML은 저장된 결과를 원문과 대조한다. Chromium 390px와 1280px에서 접수 24건 × 화질 2종 × 필드 3개의 강조 위치에 대응하는 상자 수, 이미지 디코딩, 선택 상태와 가로 넘침을 검사했다. 직접 실행할 때는 기존 OCR 환경에 Noto Sans/Serif CJK, Pillow 13.0.0을 사용한다. 전체 단위 검사는 앞 단계의 의존성도 필요하다.

```sh
work=$(mktemp -d)
curl -fLsS https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/kor.traineddata -o "$work/kor.traineddata"
python -m tools.recheck_company "$work"
python -m tools.company_trial "$work" "$work/results.json"
cmp records/16/holdout/results.json "$work/results.json"
python -m tools.company_report "$work/company-check-16.html"
python -m unittest discover -s tests
```

## 17단계 최초 접수일과 다섯 서류의 검증

[노트북](notebooks/17-dates.ipynb)은 CPU에서 인터넷 없이 실행한다. 1번을 실행하고 2번의 [세 함수](templates/intake_dates.py)를 작성해 실행한 뒤 3번을 실행한다. 최초 접수 시각을 서울 날짜로 고정하고 신청일·결산일·납세증명서 유효기간·거래기간을 검사한다. 등록증은 16단계 기업 대조에 쓰인다. 14·16단계 사용자 코드는 해시를 검증해 포함했다. P01과 P04의 합성 OCR 기업 정보에 통제된 날짜·금액·나머지 서류 필드를 조합한 규칙 검사다. 별도 평가 데이터와 새 OCR 추론은 포함하지 않는다.

Codex는 [임시 구현으로 검사 35개와 시나리오 11개](records/17/codex_smoke.json)를 실행했다. 서울 날짜 변환을 누락한 구현은 검사에서 실패했고 미작성 상태는 ZIP을 만들지 않았다. 실습 노트북은 nbformat 설치 후 `python -m tools.build_intake_dates`로 다시 만든다.

### 사용자 제출본 재현

[제출 코드](rules/intake_dates.py)와 [제출 결과](records/17/submission.json)를 변경 없이 보존했다. Codex는 17단계 노트북에 제출 코드를 넣어 새 커널에서 다시 실행했다. 14·16·17단계 소스 해시와 결과 JSON의 전체 내용이 일치했다. 날짜 검사 35개가 통과했다. 합성 시나리오 11개는 규칙 충족 2개, 보류 9개로 기대 사유까지 모두 맞았다. 신청금액이 0이고 증명서 만료일이 누락되면 두 사유가 함께 남았다. 매출이 0원이고 발급일이 접수일인 경우는 통과했다. 시나리오별 보류 비율은 실무 발생률을 의미하지 않는다.

### 서울 자정 전후 추가 비교

Codex가 구현 검토 후 구성한 [규칙 비교](tools/recheck_dates.py)다. 서울 기준 2024년 2월 29일, 2024년 3월 1일, 2027년 1월 1일, 2100년 3월 1일을 각각 기준으로 만료·발급·신청·결산·거래 종료·동시 위반·유효·결측과 역전을 검사한다. 조건 32묶음마다 자정 1초 전, 정각, 오전 9시를 서로 다른 최초 접수 시각으로 입력했다. 이는 96개의 합성 규칙 입력이다. 실물 영수증이나 대출 서류에 대한 독립 모델 평가에는 포함하지 않는다.

비교를 위해 동일한 함수를 사용하고 대조군에만 UTC 달력 날짜가 유지되도록 그날 00시 UTC를 넘겼다. 이 대조군은 이번에 만든 가정이며 기존 배포 코드의 측정값이 아니다. 입력 오프셋을 UTC−8, UTC+5시 30분, UTC+14로 바꾸어 같은 순간에 판정이 바뀌지 않는지도 확인했다.

| 최초 접수일 기준 | 잘못 통과 | 불필요 보류 | 위반 사유까지 일치 |
|---|---:|---:|---:|
| UTC 날짜 사용 | 4 | 20 | 72/96 |
| 사용자 서울 날짜 변환 | 0 | 0 | 96/96 |

[전 입력과 판정](records/17/recheck.json)에서 B1-1은 2024년 2월 28일 만료 증명서다. UTC 14시 59분 59초에는 서울에서 아직 유효하고 1초 뒤에는 만료된다. 이 비교는 최초 접수일이 달라진 경우에 한정한다. 재검수 시 현재 시각으로 덮어쓰면 안 된다. [검수 화면 생성기](tools/date_report.py)는 저장된 판정과 두 기업의 기준값을 묶는다. Chromium 390px와 1280px에서 각각 96개 시간 선택과 11개 시나리오를 확인했다.

저장소 최상위에서 첫 세 명령은 Python 표준 라이브러리만 사용한다. 전체 테스트는 앞 단계의 라이브러리도 필요하다.

```sh
python -m tools.recheck_dates
python -m tools.date_report date-check-17.html
python -m unittest discover -s tests -p 'test_intake_dates.py'
python -m unittest discover -s tests
```

## 18단계 문서 중복과 격리 후 재검증

[CPU 실습 노트북](notebooks/18-packet-review.ipynb)에서 [세 함수](templates/packet_review.py)를 채운다. 15쪽 중 4~5쪽에 다른 기업의 신청서가 끼어 있다. 격리한 두 쪽도 원본 범위에 포함하고, 포함된 다섯 유형의 누락·중복, 격리 사유, 검사 결과의 접수 ID와 버전을 확인한다. 접수 ID와 버전을 신뢰할 수 있게 공급하는 주체는 서버로 가정한다. 이 단계는 검수 상태를 판정한다. 실제 버전 발급과 전산 등록, 승인, OCR 재추론은 수행하지 않는다.

17단계에서 저장한 필드 판정 11건에 중복 → 격리 후 이전 결과 → 새 결과의 모의 상태 3건을 더했다. Codex가 [임시 구현](records/18/codex_smoke.json)으로 검사 44개와 14개 상태를 확인했다. 이전 버전을 받아들이는 결함을 검출했고 미작성 상태에서는 ZIP 생성을 건너뛰었다. 사용자 구현으로 집계하지 않는다. nbformat 설치 후 `python -m tools.build_packet_review`로 노트북을 재생성할 수 있다.

### 18단계 제출본 재현과 검수 이력

사용자의 [쪽 범위·서류 구성·검사 버전 대조 코드](rules/packet_review.py)와 [제출 결과](records/18/submission.json)를 원본 그대로 보존했다. Codex가 제출 코드와 17단계 입력의 SHA-256을 대조하고 빈 작업 폴더의 새 커널에서 노트북을 다시 실행했다. 구현 검사 44개와 상태 14개의 결과 JSON 전체가 일치했다. 14개 중 통과 3개, 검수 보류 11개였다. 앞의 11개는 17단계 모의 입력에서 가져왔고 뒤의 3개는 동일 접수에서의 연속 상태다.

| 접수 M의 변경 | 현재 버전 | 판정 | 이유 |
|---|---|---|---|
| 타사 신청서 4~5쪽 포함 | 1 | 보류 | 신청서 두 부 |
| 4~5쪽 격리 | 2 | 보류 | 이전 버전 검사만 존재 |
| 새 필드 검사 완료 | 2 | 검수 통과 | 다섯 종류 각 한 부, 최신 검사 통과 |
| 만료일을 12월 14일로 변경 | 3 | 보류 | 변경 후 재검사 필요 |
| 12월 15일 최초 접수 기준 재검사 | 3 | 보류 | 납세증명서 만료 |

Codex가 추가한 [교차 검사](tools/recheck_packet_review.py)는 구간과 유형 구성 9가지에 검사 결과 8가지를 조합했다. [저장한 판정](records/18/recheck.json)은 72개 입력에서 사유와 순서까지 일치했다. 통과 대상 2개와 보류 대상 70개에서 잘못 통과와 불필요 보류는 각각 0개였다. 규칙이 명확한 합성 입력이며 실제 PDF의 인식률이나 운영 오류율로 해석할 수 없다.

**서버가 지켜야 하는 조건**은 구간과 필드가 변경될 때 버전을 반드시 올리는 것이다. 같은 버전을 계속 보내면 검수 함수만으로 내용 변경을 알 수 없다. Codex가 [SQLite 예제](serving/review_store.py)에 변경과 동시에 이전 결과를 지우고 현재 버전에서만 새 결과를 쓰는 처리를 추가했다. 두 연결로 순서를 통제해 늦게 도착한 검사와 이전 화면에서의 수정 등 3건을 거부했고 DB를 다시 열어 최종 보류 사유를 확인했다. 신뢰된 내부 검사기가 최초 버전을 보존한다고 가정한다. 실제 동시 부하, 사용자 인증, 외부 전산은 시험 범위 밖이다.

검수 이력 8개는 정해 둔 쪽 구간과 17단계의 모의 날짜 조건 두 개를 사용한다. [검수 화면 생성기](tools/packet_report.py)는 실행을 재현한 뒤 저장된 기록을 HTML로 만든다. Chromium 390px와 1280px에서 8개 상태의 쪽 수, 격리 위치, 검수 상태와 이동 버튼을 확인했다.

```sh
python -m tools.recheck_packet_review
python -m tools.packet_report packet-check-18.html
python -m unittest discover -s tests -p 'test_packet_review.py'
python -m unittest discover -s tests
```

위 세 개의 개별 재현 명령은 Python 표준 라이브러리로 실행할 수 있다. 전체 테스트는 이전 단계 의존성이 필요하다.

## 19단계 응답 유실과 모의 등록 대조

[노트북](notebooks/19-registration.ipynb)에서 [전송 조건, 등록 영수증 대조, 다음 동작](templates/registration.py)을 구현한다. 17단계 F01의 모의 값과 18단계 검수 상태를 포함했다. 문서 ID와 전송 참조는 실습용으로 생성한다. CPU에서 인터넷과 별도 파일 없이 실행할 수 있다. 1번 실행 후 2번의 세 함수를 작성하고 2번과 3번을 차례로 실행한다.

[모의 수신 코드](tools/check_registration.py)는 각 시나리오에서 SQLite 메모리 DB를 새로 만든다. 같은 키와 같은 본문을 다시 보내면 기존 결과를 반환하고 같은 키로 본문이 달라지면 충돌로 처리한다. 본문 해시는 이 합성 스키마에 한정해 키를 정렬한 UTF-8 JSON을 사용한다. 범용 RFC 8785 구현, 독립 HTTP 서버, 실제 전송·대기, 영속적인 재시도 큐는 포함하지 않는다. 장애는 코드로 주입한다.

Codex가 [임시 구현](records/19/codex_smoke.json)으로 검사 47개와 시나리오 11개를 확인했다. 저장 후 응답 유실에서 등록 요청 1회와 조회 1회로 DB 1행을 확인했다. 조회 없이 재시도하는 결함을 검출했으며 미작성 시 ZIP은 생성되지 않는다. 이 기록은 사용자 제출 점수와 분리한다. nbformat 설치 후 `python -m tools.build_registration`으로 노트북을 다시 만들 수 있다.

### 사용자 코드 검증 및 HTTP 복구 실험

사용자의 [전송 조건·등록 결과 대조·다음 동작](rules/registration.py)과 [실행 기록](records/19/submission.json)을 원본 그대로 보존했다. Codex가 소스와 이전 단계 입력의 SHA-256을 검증하고 새 커널에서 19단계 노트북을 실행했다. 검사 47개와 시나리오 11개의 결과 JSON이 모두 일치했다.

Codex가 [발신 코드](serving/dispatch.py), [별도 수신 프로세스](serving/registration_http.py), [통합 시험](tools/registration_trial.py)을 추가했다. 매 시험에 임시 SQLite 파일과 127.0.0.1의 임의 포트를 사용한다. 수신 서버가 검수 시 고정한 합성 본문 해시를 따로 보관한다. 사용자의 can_dispatch는 전달받은 두 버전만 비교할 수 있다. 발신자에게 남은 검수 결과와 본문이 모두 예전 버전이면 이 둘은 일치한다. 이 상황에서도 현재 버전과 다른 해시는 수신자가 409로 거절했다.

| 합성 접수 F01의 시험 조건 | 등록 요청 | 조회 | DB 시작 → 종료 | 발신 측 판정 |
|---|---:|---:|---:|---|
| 저장 직후 응답 유실, 수신 프로세스 재시작 | 1 | 1 | 0 → 1 | 등록 확인 |
| 503 후 미등록 확인 | 2 | 1 | 0 → 1 | 등록 확인 |
| 조회 해시 불일치 | 1 | 1 | 0 → 1 | 수동 대조 |
| 조회도 실패 | 1 | 1 | 0 → 0 | 수동 대조 |
| 일시 장애 계속 | 4 | 4 | 0 → 0 | 재시도 종료 |
| 이미 등록한 금액을 변경해 재전송 | 1 | 0 | 1 → 1 | 수동 대조 |
| 이전 검수 버전 | 0 | 0 | 0 → 0 | 발신 차단 |
| 본문과 검수 버전이 모두 오래됨 | 1 | 0 | 0 → 0 | 수신 거절 후 수동 대조 |

[HTTP 원시 기록](records/19/http.json)에 순차 시나리오 13가지와 동일 키·본문의 8개 동시 요청 결과를 담았다. 두 번 실행해 기록이 일치했다. 동시 시험은 HTTP 201 한 번, 200 일곱 번, 동일 등록번호 한 개였다. 저장 직후 응답 유실은 실제 연결 종료로 재현했다. 로그의 status 0은 HTTP 응답을 받지 못했다는 내부 표기다. 재시도 1·5·25초는 설정값만 기록했다. Chromium 390px와 1280px에서 [저장 기록 화면](tools/registration_report.py)의 14개 조건과 제어 버튼을 점검했다.

시험은 단일 조직의 고정 합성 입력에 한정된다. 등록번호는 비어 있지 않은 문자열인지 검사하고 접수 ID·버전·본문 해시는 전송값과 비교한다. 동시 재요청의 등록번호 동일성은 별도 시험에서 대조한다. 실제 인증, 기관 전산, 발신 프로세스 재시작 후의 영속 큐, 전체 PDF 자동 처리와 실운영 부하는 검증하지 않았다. 수신 서버는 실습 경로만 구현한다.

저장소 최상위에서 아래 명령으로 재현할 수 있다. Python 3.12 표준 라이브러리와 로컬 루프백 포트를 사용한다. 시험 종료 시 수신 프로세스와 임시 DB가 정리된다.

```sh
python -m tools.recheck_registration
python -m tools.registration_trial
python -m tools.registration_report registration-check-19.html
python -m unittest discover -s tests -p 'test_registration_http.py'
```

## 20단계 등록 정책 회귀 테스트

[오프라인 CPU 노트북](notebooks/20-policy-tests.ipynb)에서 [테스트 세 개](templates/registration_policy_tests.py)를 직접 작성한다. [합성 입력](tools/registration_examples.py)과 사용자 등록 코드를 포함했다. 메모리 SQLite를 사용하며 별도 서버는 필요 없다. pytest가 없으면 Python으로 세 함수를 호출하고 검사 방식도 기록한다.

Codex가 [임시 테스트](records/20/codex_smoke.json)로 원본 통과와 응답 유실 직후 재전송, 다른 버전 영수증 수용, 검수 버전 무시의 세 결함 검출을 확인했다. DB 행 수와 최종 상태만 검사하는 약한 테스트는 첫 결함을 놓쳐 제출 검사에서 거부됐다. 검증한 임시 코드는 사용자 작성분에 포함하지 않는다. 노트북 생성은 nbformat 설치 후 `python -m tools.build_policy_tests`로 재현할 수 있다.

### 20단계 사용자 제출본 검증

사용자가 작성한 [세 테스트](tests/test_registration_policy.py)와 [제출 원본](records/20/submission.json)을 그대로 보존했다. Codex가 소스 4개 해시를 대조하고 새 커널에서 pytest로 실행했다. 원본 세 테스트는 통과했다. 조회 없이 재전송한 복사본은 응답 유실·영수증 불일치 검사에서 실패했다. 다른 버전 영수증을 허용한 복사본은 영수증 불일치 검사, 검수 버전을 무시한 복사본은 전송 차단 검사에서 실패했다. 검사 결과 전체가 제출본과 일치했다. 원본 DB 행 수 외에 등록 요청 횟수와 처리 순서를 확인해 최종 행 수만으로 알 수 없는 오류를 잡았다.

```sh
python -m pytest tests/test_registration_policy.py -q
python -m tools.recheck_policy_tests
```

## 21단계 PDF 통합 개발 시험 · Codex 실행

[분할·분류·추출·검수](serving/intake.py) → [기업번호 재판독](serving/numeric_review.py) → [모의 등록 및 복구](serving/dispatch.py)를 연결했다. [1차 사전 계획](docs/intake-protocol.md)과 [후속 판독 계획](docs/number-protocol.md), [평가 결과와 실행 환경](docs/intake-results.md)을 구분했다. 제공한 ZIP의 intake-21.html에서 최초 오답과 사후 재현을 비교할 수 있다. 실제 재실행은 문서의 tools.run_intake 명령을 사용한다.
