# 118단계 재현 안내

ZIP에는 실행 코드, 학습한 세 종류의 분류기, 모델 입력 특징, 경계별 출력 및 정답표가 있다. 공개 PDF와 Qwen 가중치는 포함하지 않았다. 원본을 이용할 때는 각 발급처와 재게시처의 이용 조건을 확인한다. 실제 신청서나 AI Hub 원본을 업로드할 필요가 없다.

## 저장 기록 검산

credit118 폴더에서 실행한다. 이 단계에서는 모델을 다시 돌리지 않는다. 115~118의 비교 결과가 저장된 출력과 일치해야 한다.

```bash
python3 -BS check88.py
python3 -BS -m stage115.audit
python3 -BS -m stage116.audit
python3 -BS -m stage117.audit
python3 -BS -m stage118.audit
python3 -BS -m stage118.decision
python3 -BS -m stage115.score_vision 115
python3 -BS -m stage115.score_vision 116
python3 -BS -m stage117.score_vision
```

118단계 각 행의 첫 숫자는 경계 수다. 대괄호는 110단계 오류, 양방향 GRU 단독 오류, 117단계 제안 오류, 118단계 최종 오류 순서다. 마지막 네 수는 기존 검수 표시, 새 검수 표시, 미표시 오류, 실수를 검수에서 해제한 건수다. single과 batch는 같은 입력을 서로 다른 방식으로 계산한 결과다. 서로 더하지 않는다.

## PDF에서 연구 후보 단건 추론

118단계는 검수 해제 오류로 채택하지 않았다. 후보의 split과 flag를 운영에 사용하지 않는다. 기존 제안과 검수 여부는 old와 before_flag에서 볼 수 있다. 기존 실행은 stage110.inspect_pdf를 사용한다.

환경은 docs/replay88.md 첫 절을 따른다. 이 실험은 Linux, Python 3.12.14, PyTorch 2.11.0 CPU, PyMuPDF 1.26.6, NumPy 2.5.5, Pillow 13.0.0을 사용했다. TESSDATA_PREFIX에는 kor와 eng 학습 파일이 있어야 한다. 원문이 변경되면 지문 검사가 중단된다. 처음 두 예제는 오류 원인을 확인하기 위한 개발용 공개 문서다.

```bash
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -Bu -m stage118.inspect_pdf --example 2 --output local/rfp.json
python -Bu -m stage118.inspect_pdf --example 3 --output local/plan.json
python -B -m stage118.verify
python -B -m pytest tests -p no:cacheprovider -q
```

첫 예제는 5쪽이 시작으로 바뀌고, 둘째 예제는 3쪽이 연결로 바뀐다. 둘 다 flag가 true여야 한다. verify는 저장 특징에서 양방향 GRU와 1D CNN, 기존 검수 우선순위를 다시 실행하고 2D CNN의 저장 점수로 정책을 검산한다. 아래 전체 실행은 원본부터 2D CNN을 포함해 다시 추론한다. 출력은 매번 새로운 경로를 쓴다.

```bash
python -Bu -m stage118.inspect_pdf my.pdf --output local/my-review.json
python -Bu -m stage118.run local/k118/src local local/rerun118
python -BS -m stage118.audit new local/rerun118 --write
cmp local/rerun118/boundaries.csv records/118/new/boundaries.csv
cmp local/rerun118/documents.csv records/118/new/documents.csv
python -Bu -m stage117.run local/k117/src local local/rerun117
python -BS -m stage117.audit new local/rerun117 --write
cmp local/rerun117/boundaries.csv records/117/new/boundaries.csv
cmp local/rerun117/documents.csv records/117/new/documents.csv
```

본문 이전의 공고가 있는 실험은 별도 공고 PDF를 자동으로 구성한다. 임의의 PDF에서는 선택적으로 --notice notice.pdf를 붙인다. 출력의 old는 기존 분할, split은 최종 제안이다. 1은 해당 쪽에서 시작, 0은 앞쪽에 연결이다. overflow가 true인 경계는 우선 검수 한도를 넘겨 대기한다. 미표시와 다르다. 단건 CLI는 검수용으로 자동 등록을 하지 않는다.

## 학습과 앞선 비교

다음 명령은 새 폴더에 가중치를 저장한다. 배포본의 고정 가중치를 덮어쓰지 않는다. 116단계 학습은 기존 공개 PDF의 원본을 다시 취득하므로 기록 검산보다 오래 걸린다. 각 plan.json의 URL과 지문을 확인한다.

```bash
python -Bu -m stage118.train local/train118
python -Bu -m stage115.train local/train115
OMP_THREAD_LIMIT=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 python -Bu -m stage116.train local local/train116
python -Bu -m stage115.run new local/rerun115 local/k115/src local
python -BS -m stage115.audit new local/rerun115 --write
python -Bu -m stage116.evaluate new local local/rerun116 local
python -BS -m stage116.audit new local/rerun116 --write
```

## VLM 응답 재현

별도 환경에 Transformers 4.57.6과 Qwen2.5-VL-3B-Instruct 로컬 모델이 필요하다. MODEL 환경변수에 모델 디렉터리를 지정한다. 위의 PDF 실험이 각 공개 PDF를 받은 후 실행한다. 이미지 상단과 텍스트를 같이 읽으므로 스캔만 있는 문서와 다른 조건이다.

```bash
export OMP_THREAD_LIMIT=4 OMP_NUM_THREADS=3 MKL_NUM_THREADS=3
python -Bu -m stage115.vision old "$MODEL" local/k115/src local/old115.jsonl
python -Bu -m stage115.vision test "$MODEL" local/k115/src local/new115.jsonl
python -Bu -m stage116.vision "$MODEL" local/k116/src local/ablation116.jsonl
python -Bu -m stage117.vision "$MODEL" local/k117/src local/swap117.jsonl
```

각 행의 packet, right, raw, answer와 digest를 비교한다. ms는 실측마다 달라진다. 117단계에서 forward가 false면 A/B의 의미가 반대다. 모델 파일과 렌더링 버전이 다르면 판정도 달라질 수 있다.
