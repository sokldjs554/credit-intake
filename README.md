# 기업 여신 서류 접수 · 1단계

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
