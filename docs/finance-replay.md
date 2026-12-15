# 후속 검증 재현

## 전달본 복원

압축을 푼 폴더에서 아래 명령을 실행한다. ZIP에 있는 HTML과 samples, offline, VERSION.txt는 원본 그대로 Git 바깥에 둔다. 26 번들은 기존 이력 보관용이고 28 번들은 새 작업과 기존 브랜치 4개를 포함한다.

```bash
git clone -b research/handwriting-verification credit-review-28.bundle ../review-28
cp -R samples offline credit-review.html VERSION.txt ../review-28/
cd ../review-28
printf '/samples/\n/offline/packet11-int8.onnx\n/credit-review.html\n/VERSION.txt\n' >> .git/info/exclude
git merge-base --is-ancestor 9d9fc91 HEAD
git fsck --full
```

## 실행 환경

Linux x86_64, Python 3.12, CPU. Tesseract 5.5.0과 eng 언어 데이터가 필요하다. eng.traineddata SHA-256은 `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`였다. 한국어 예비 검사에만 kor도 추가한다. 설치 버전은 [환경 기록](../records/27/environment.txt)을 참조한다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu torchvision==0.29.2+cpu
python -m pip install -r records/27/requirements.txt
python -m pytest -q
python -m credit27.report records/27 > /tmp/credit27-check.json
cmp records/27/results.json /tmp/credit27-check.json
```

[106개 테스트와 하위 6개](../records/28/pytest.txt)에는 기존 90개와 새 16개가 들어 있다. 기존 소규모 테스트는 그대로 포함했고 26단계의 360요청 실험이나 GPU·서빙 측정은 재실행하지 않았다. [원본 보존 확인](../records/28/preservation.json)도 참조한다.

## 27 · 원천부터 재현

[이용 범위](finance-access.md)를 먼저 확인한다. 연구용 수표와 영수증은 저장소 밖의 비공개 임시 경로에서 사용한다. 학습을 생략하려면 models 명령의 두 번째 인자로 records/27을 사용한다. 셸 변수는 같은 세션에서 유지한다.

```bash
umask 077
ulimit -c 0
D=$(mktemp -d)
export OMP_NUM_THREADS=2 OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1
curl -fLsS https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz -o "$D/mnist.npz"
curl -fLsS https://www.orand.cl/orand_car/ORAND-CAR-2014.tar.gz -o "$D/checks.tar.gz"
curl -fLsS https://huggingface.co/datasets/naver-clova-ix/cord-v2/resolve/7f0115a4b758a71d6473b8d085751692da2fef98/data/test-00000-of-00001-9c204eb3f4e11791.parquet -o "$D/cord.parquet"
echo "7c4b3d9e820bbcdfd291f5679b74013bd055b4f771dc64ebd8b8ce599ff4a61a  $D/checks.tar.gz" | sha256sum -c - &&
tar -xzf "$D/checks.tar.gz" -C "$D" ORAND-CAR-2014/{README,License.txt,CAR-A/a_test_gt.txt,CAR-B/b_test_gt.txt,CAR-A/a_test_images,CAR-B/b_test_images}
python -m credit27.digits "$D/mnist.npz" "$D/clean.pt" > "$D/clean.jsonl"
python -m credit27.digits "$D/mnist.npz" "$D/noise.pt" --noisy > "$D/noise.jsonl"
python -m credit27.checks "$D/ORAND-CAR-2014" "$D/cell26.jsonl"
python -m credit27.compare "$D/ORAND-CAR-2014" "$D" "$D/models.jsonl"
python -m credit27.receipt "$D/cord.parquet" "$D/receipts.jsonl"
python -m credit27.report "$D" > "$D/results.json"
```

MNIST와 CORD는 로더에서 SHA-256을 확인한다. 최초 학습은 OMP_NUM_THREADS=3, torch 내부 3스레드로 실행했다. 재학습할 때는 두 digits 명령 앞에 `OMP_NUM_THREADS=3 OMP_THREAD_LIMIT=3`을 붙인다. 작은 부동소수점 차이·처리 시간·Tesseract 버전에 따라 결과가 달라질 수 있다. 영수증과 모델 출력은 기존 파일을 덮어쓰지 않는다. 기존 판독기는 같은 버전·같은 입력에서 중단된 행부터 이어서 실행하므로 새 실험은 빈 디렉터리를 쓴다.

- 수표 행은 bank, 0 기반 정답 행, 길이, 중복 여부, 각 경로의 [판정, 편집거리, ms]다. 첫 배율 오류 first_edits는 보조 정보다. 모델 기록에 명암 폭·크기·보정 각도를 포함한다. 정답·예측 문자열은 제외했다. clean/noise.jsonl의 loss는 해당 학습 배치값이다.
- 영수증은 원본 행 번호와 모드별 [판정, IoU, 후보 존재]를 기록했다. IoU null은 무라벨 등 채점 제외다. 평균 IoU는 누락 0 포함이다. 각 경로에 대해 모든 행이 짝을 이루어야 [집계](../credit27/report.py)가 완료된다.
- 새 실험을 계획할 때 이번 시험 자료를 다시 독립 평가로 쓰지 않는다. 학습·조정·평가에서 같은 작성자, 거래, 원형 양식의 파생본을 분리하고 미확인 자료는 격리한다. 이 프로젝트의 새 두 가중치는 MNIST로만 학습했다.

## 승인 후 국내 자료

[로컬 검사](../tools/local_finance_ocr.py)는 공개 스키마 예시 기반이다. 실제 승인본에 대한 실행은 남아 있다. 별도 로컬 폴더의 manifest.json 구조를 아래처럼 준비한다. 예시의 X는 실제 타입 코드가 아니다. 632의 type_map은 승인본 사전에 맞게 지정한다. 71301은 source를 문자열 71301로 바꾸고 각 행에 확인된 가명 writer 키를 추가한다. 해당 데이터의 글씨 유형은 unspecified로 남긴다.

```json
{"source":"632","type_map":{"X":"hand","Y":"print"},"pages":[
  {"image":"source/P1.png","label":"labels/P1.json","split":"test","transaction":"T1","template":"F1"}
]}
```

```bash
python -m tools.local_finance_ocr /private/approved
python -m tools.local_finance_ocr /private/approved --ocr
```

첫 명령은 라벨 스키마, 이미지 크기·좌표, 완전 중복, 작성자·거래·양식 키의 train/dev/test 교차 여부를 검사한다. 경로는 같은 폴더 하위만 허용한다. 같은 신청 건과 양식 변형에 같은 그룹 키를 부여해야 한다. 그룹 정보가 없다면 임의 번호로 채우지 않는다. 승인본은 수동 표본 대조와 근접 중복 재검토도 필요하다. 두 번째는 test 전사 영역만 [기존 한국어 OCR](../serving/domestic.py)로 읽는다. NFC·앞뒤 공백 제거 후 문자와 공백 토큰 편집거리 합을 각각 총 문자·단어 수로 나눈다. 마스킹 별표와 빈 라벨은 제외한다. 원본·예측·작성자 ID를 출력하지 않는다. 집계 공개도 이용조건을 따른다. KIE나 자동 영역 검출을 평가하는 명령은 아니다.

## 28 · 외부 조회

```bash
python -m tools.financial_probe
# 국세청 서비스키 발급 후 본인의 비공개 터미널에서만 별도 실행
python -m tools.nts_public_status
```

첫 명령은 키 없이 코드에 지정한 공개 주소만 조회한다. 카카오뱅크·삼성전자의 공개 하단 표기를 기준 입력으로 고정했다. 두 번째 명령은 공식 /status 명세대로 고정된 두 공개 법인의 번호만 POST 조회한다. 키는 포털의 일반 인증키(Decoding)를 입력 프롬프트에서 받는다. 쿼리에 키가 들어가므로 URL을 저장하는 프록시·디버그 로그가 없는 승인 환경에서만 실행한다. 인증 없이 호출한 내역은 없다. 실제 국세청 응답은 아직 검증하지 않았다. 결과는 계속·휴업·폐업·확인 불가로만 구분하고 승인·등록에 사용하지 않는다. 기업이 제출한 정보의 진위 전체를 확인하는 /validate는 호출하지 않는다.
