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
