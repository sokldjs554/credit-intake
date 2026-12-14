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
