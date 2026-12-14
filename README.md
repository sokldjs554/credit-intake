# 기업 여신 서류 접수 · 1단계

서로 다른 원본 문서 두 개가 같은 종류일 때도 문서 경계를 학습할 수 있게 인접 페이지 쌍을 만든다. 현재 제공물은 구현용 뼈대와 검사 도구다.

1. Kaggle이나 Jupyter에서 notebooks/01-page-pairs.ipynb를 열고 첫 코드 셀을 실행한다. GPU와 별도 데이터는 필요 없다.
2. 두 번째 코드 셀에서 세 함수의 본문을 작성한 뒤 실행한다. 수정하면 반드시 재실행한다.
3. 세 번째 코드 셀에서 검사 13건과 가상 묶음 12개를 확인한다. 결과 ZIP에는 data/pairs.py와 validation.json만 들어간다.
4. 선택 사항으로 인터넷을 켜고 마지막 셀을 활성화하면 [Amazon DocSplit](https://huggingface.co/datasets/amazon/doc_split)의 공개 목록으로도 검사한다. 비상업적 연구용이며 CC BY-NC 4.0 조건을 확인한다. 원본명 단위 중복 검사로는 같은 내용을 다른 이름으로 저장한 경우를 확인할 수 없다.

학습 입력에 문서 ID·종류 등 정답 정보를 포함하지 않는다. 이 단계에서 PDF 분할 성능을 평가하거나 실제 접수 정보를 처리하지 않는다.

개발용 노트북은 nbformat 5를 설치하고 저장소 루트에서 `python tools/build.py`로 생성한다. data/pairs.py와 tools/checks.py를 사용하며 기존 노트북을 덮어쓰므로 작성 중인 노트북은 별도 사본을 사용한다.
