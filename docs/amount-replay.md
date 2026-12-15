# 29–30단계 재현과 AI Hub 이용 안내

2026-12-16 KST 확인. 28단계 `8de504d` 뒤의 실험이다. [측정 근거](amount-transfer.md)와 [데이터별 이용 조건](finance-access.md)을 함께 확인한다. CPU로 완료해 GPU가 필요하지 않다. 국내 승인 자료는 Kaggle이나 이 채팅에 올리지 않는다.

## 먼저 받을 국내 파일

[632](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=632)와 [71301](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71301)에 각각 로그인하고 본인 확인과 이용 신청을 한다. 신청서에 실제 목적과 국내 처리 환경, 전이학습 연구의 독립 평가, 비식별 집계 공개 계획을 구체적으로 적는다. 평가 단독 사용과 포트폴리오 집계 공개는 [정책](https://aihub.or.kr/intrcn/guid/usagepolicy.do?currMenu=151&topMenu=105) 및 제공기관의 허용 범위를 먼저 확인한다. 승인을 받은 범위에서만 쓴다. 원본과 키, 문서별 결과는 공유하지 않는다.

|우선순위와 경로|원천 파일 · fileSn|라벨 파일 · fileSn|압축 크기 합계|
|---|---|---|---:|
|1 · 71301 → 정식개방데이터 → Validation → 금융 → 은행 신청서|`VS_금융_1.은행_1-2.신청서.zip` 397242|`VL_금융_1.은행_1-2.신청서;.Zip` 575247|400,494,790 B|
|2 · 632 → 01.데이터 → 2. Validation|`VS1.zip` 575016|`VL1;.zip` 575015|32,121,634,841 B|

첫 쌍은 용량이 작고 신청서에 한정된다. 대출 전용인지, 쓰인 숫자가 신청액인지 확인하지 못했다. 필체별 분석은 두 번째 쌍과 필체 코드표를 우선한다. 두 원천의 **Validation만** 사용하고 Training은 지금 필요 없다. 별도 국내 학습을 승인받으면 71301은 397174·397208, 632는 575013·575014와 575011·575012다. 632의 분할 파일 번호별 1대1 대응은 압축 해제 후 확인한다.

[632 웹 파일 목록](https://aihub.or.kr/aihubdata/data/aJaxS3FileList.do?dataSetSn=632) · [71301 웹 파일 목록](https://aihub.or.kr/aihubdata/data/aJaxS3FileList.do?dataSetSn=71301) · [확인한 경로와 바이트](../records/30/aihub-files.json). 라벨 이름의 세미콜론과 확장자 대소문자는 목록 그대로다. 재발급 시 최신 목록을 따른다. 파일 목록 조회는 다운로드 승인을 의미하지 않는다.

본인 PC에서 웹 다운로드를 권장한다. [공식 Shell](https://aihub.or.kr/devsport/apishell/list.do?currMenu=403&topMenu=100)을 사용하면 먼저 파일 키를 재확인한다. 아래 방법은 프로세스 인자에 키가 노출될 수 있어 공유 환경에서 실행하지 않는다. 명령은 안내용이며 승인 다운로드는 미실행이다.

```bash
aihubshell -mode l -datasetkey 71301
aihubshell -mode l -datasetkey 632
read -rs AIHUB_KEY
aihubshell -mode d -datasetkey 71301 -filekey 397242,575247 -aihubapikey "$AIHUB_KEY"
aihubshell -mode d -datasetkey 632 -filekey 575016,575015 -aihubapikey "$AIHUB_KEY"
unset AIHUB_KEY
```

## 원본을 로컬에 둔 채 검증하기

각 승인 폴더에 `images/`와 `labels/`를 만들고 원천과 JSON을 따로 푼다. 원본 해시와 버전은 해당 환경에만 기록한다. 아래 명령의 경로는 예시다. 실제 평가를 수행하려면 아래 학습 절차로 만든 가중치가 필요하다. 사전 확인은 가중치 없이도 된다.

```bash
python -m credit29.domestic 71301 /private/71301 --check-only
python -m credit29.domestic 632 /private/632 --check-only
python -m credit29.domestic 71301 /private/71301 "$D/run/models" "$D/run/logs"
python -m credit29.domestic 632 /private/632 "$D/run/models" "$D/run/logs"
```

* [전용 명령](../credit29/domestic.py)은 기존 [local_finance_ocr](../tools/local_finance_ocr.py)의 unpack, check_box, path_in을 사용한다. 하위 폴더를 포함해 동일한 파일명 본체로만 짝을 맞춘다. 중복 이름, 누락, 동일 페이지, 잘못된 좌표와 크기가 나오면 중단한다. 이름 대조가 불가능하면 실제 사전으로 매핑을 검토한다. 강제 순번 매칭은 하지 않는다. 공개 스키마로 만든 테스트용 두 쌍에서만 확인했다.
* 632는 확인한 코드 사전을 선택 파일 `styles.json`에 넣는다. 예를 들어 `{"type_map":{"X":"hand","Y":"print"}}`에서 X와 Y는 실제 코드로 교체한다. 71301의 data_type은 문자 종류다. 검수한 칸에만 `{"reviewed":{"img_ocr_6_f_0000002":{"0":"hand","2":"print"}}}` 형식으로 표시한다. 키는 확장자를 뺀 NFC 소문자 파일명과 0부터 시작하는 배열 인덱스다. 예시 값으로 실제 필체를 추정하지 않는다. 미분류는 unspecified다.
* 2~8자리 ASCII 숫자와 올바른 천 단위 구분만 허용한다. 부호·소수·통화 기호를 억지로 제거하지 않는다. 마스킹·공란·대상 외 개수를 따로 기록한다. 라벨 위치를 사용하는 숫자 OCR이다. 날짜 등도 포함될 수 있으며 금액 KIE 점수로 쓸 수 없다. 필체별 집계만 출력한다.
* 이 경로는 **학습 없는 별도 평가**다. 실제로 국내 학습을 추가하면 필자, 거래, 원형 양식을 확인해 그룹을 분리하고 유사본도 격리한다. 식별 불가 자료를 임의의 서로 다른 그룹으로 만들지 않는다. 한국어 전체 전사는 kor+eng 설치 후 [기존 manifest 규격](finance-replay.md#승인-후-국내-자료)에 따라 `python -m tools.local_finance_ocr /private/curated --ocr`로 CER·WER까지 측정한다. 확인된 그룹 정보가 없으면 이 명령을 위한 가짜 ID를 넣지 않는다.

## 실험을 처음부터 재현하기

전달 ZIP을 푼 루트에서 바로 실행하거나, 이력 복원 시 다음 명령을 쓴다.

```bash
git clone -b research/amount-transfer credit-review-30.bundle ../review-30
cp -R samples offline credit-review.html VERSION.txt ../review-30/
cd ../review-30
printf '/samples/\n/offline/packet11-int8.onnx\n/credit-review.html\n/VERSION.txt\n' >> .git/info/exclude
git merge-base --is-ancestor 8de504d HEAD
```

[기존 설치 버전](../records/27/environment.txt)과 [설치 명령](finance-replay.md#실행-환경) 중 Python 가상환경, CPU PyTorch, requirements와 Tesseract eng만 준비한다. 모델과 학습 원본은 작업 트리 밖에 둔다. ORAND 라이선스 범위에서 비상업적 내부 연구만 진행한다.

```bash
umask 077
D=$(mktemp -d)
curl -fLsS https://www.orand.cl/orand_car/ORAND-CAR-2014.tar.gz -o "$D/checks.tar.gz"
echo "7c4b3d9e820bbcdfd291f5679b74013bd055b4f771dc64ebd8b8ce599ff4a61a  $D/checks.tar.gz" | sha256sum -c - &&
tar -xzf "$D/checks.tar.gz" -C "$D"
bash tools/transfer.sh "$D/ORAND-CAR-2014" "$D/run"
curl -fLsS https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz -o "$D/mnist.npz"
python -m credit29.domain "$D/ORAND-CAR-2014" "$D/run/models" "$D/mnist.npz"
python - "$D" <<'PY'
import json, pathlib, sys, urllib.request
for item in json.loads(pathlib.Path("records/30/print.json").read_text()):
    urllib.request.urlretrieve(item["url"], pathlib.Path(sys.argv[1])/item["file"])
PY
python -m credit29.domestic print "$D" "$D/run/models" "$D/run/logs" --out "$D/print"
```

[실행 스크립트](../tools/transfer.sh)는 분할 지문을 확인하고 모델을 다시 훈련한 뒤 개발·보정·출처별 학습·고정·평가 순으로 실행한다. 새 디렉터리가 필요하다. 이 실험에서는 같은 명령을 개별로 실행해 일부 학습을 병행했다. CPU·라이브러리에 따라 수치와 선택 결과가 달라질 수 있다. 모델 파일 해시를 새 실행의 로그와 비교한다. 인쇄체는 출처 이전 전용 두 모델이 필요 없어 고정된 selection.json을 freeze.json으로 복사해 실행했다. 국내 자료로 가중치나 임계값을 바꾸지 않았다.

## 기록만 검산하거나 회귀 테스트 실행하기

```bash
python -m credit29.recount > /tmp/amount-recount.json
cmp records/29/recount.json /tmp/amount-recount.json
python -m pytest -q tests/test_amount_transfer.py tests/test_credit27.py tests/test_domestic.py tests/test_rehearsal.py tests/test_finance.py tests/test_amount_review.py tests/test_application_amount.py -k 'not fresh_database_restart_and_collision'
# 원본과 학습 결과가 있는 환경에서만 추가 진단
python -m credit29.audit "$D/ORAND-CAR-2014" "$D/run/models" "$D/run/logs"
```

[62개 통과 및 전산 테스트 1개 제외](../records/30/pytest.txt). 제출 계약·금액 인식, 폼 회전, 문서 분할·금융 표 기존 테스트와 새 분할·CTC·오류 집계·로컬 입력 검사에 한정했다. 외부 금융 API와 모의 등록 실험, 배포 성능 측정은 반복하지 않았다. 실험 CPU AMD EPYC 9V74, Python 3.12.14, PyTorch 2.15.0+cpu, Tesseract 5.5.0 eng. 원시 행별 배열은 판정·편집거리·ms 순이다. 수표는 출처별 정답 파일의 0 기반 행 번호, 인쇄체는 1 기반 문서 및 페이지와 0 기반 단어 순번으로만 대응한다. dev.json의 res는 탐욕, beam은 선택 모델의 빔 탐색이다. lock.json과 test.json에서는 res가 빔 탐색이며 greedy가 같은 모델의 탐욕 결과다.
