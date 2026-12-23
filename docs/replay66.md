# 검산과 재현

## 1. 저장 기록 검산

Mac에서 압축을 풀고 폴더에 들어간 뒤 실행한다. Windows는 CHECK-66.cmd를 실행한다. Python 3.10 이상이 필요하다. 모델 설치, GPU, 인터넷은 필요 없다.

```bash
cd ~/Downloads/credit66
python3 -B -S check66.py
```

66A와 66B가 모두 통과하고 66B original candidate 복원 52, 다쪽 11, 다쪽 신청서 2, 검수 17, 미표시 오류 0이 나오면 된다. CPU와 OS에 따라 달라지는 시간은 저장한 측정값을 재집계한다. 이 명령은 새 PDF를 판독하지 않는다.

```bash
python3 -B -S -m stage66b.review --group original > queue66.csv
python3 -B -S -m stage66b.legacy > older-errors.csv
python3 -B -S -m stage66b.paired > intervals66.csv
```

첫 파일은 정답이 없는 17개 원본 검수 위치다. 둘째 파일은 과거 19개 오류의 회귀 검사다. 셋째는 기관 단위 재표집이다. records/66b/boundaries.csv에서 group이 original이고 truth와 candidate가 다른 세 행은 모두 review가 1이고 decision이 비어 있어야 한다. 순서 변경 시 right는 재배열된 묶음 안의 쪽 번호다.

## 2. 공개 서식 한 묶음 실제 추론

전달 ZIP에는 local/models65 아래 공개 서식 기반 모델이 들어 있다. 원본 PDF는 제외했다. Linux CPU에서 검증했다. Intel Mac과 Windows에서 PyTorch 설치와 실제 추론은 미검증이다. 아래 명령은 Linux Python 3.12용이며 새로 받는 자료는 공개 PDF다. 개인정보가 담긴 파일을 사용하지 않는다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
python -c "from stage66b.plan import spec,Path;from stage59.data import packet;s=spec();Path('local/demo.pdf').write_bytes(packet(s,s['packets'][0],Path('local/66b')))"
python -m stage66b.infer local/demo.pdf > local/decision.json
python -m stage66b.infer local/demo.pdf --strict > local/strict.json
```

충주시의 세 쪽을 직접 열어 경계를 먼저 표시한 뒤 pairs와 비교할 수 있다. 두 경계의 분리 제안 split은 모두 1이다. 기본 정책의 첫 경계는 모델과 제목 근거가 충돌해 decision이 null이고 두 번째는 1이다. 이 기록은 전산 등록 승인과 무관하다. PDF는 최대 20쪽, 25 MiB다.

## 3. 두 표본의 실제 추론과 재채점

Tesseract 5.5.0과 kor+eng 언어팩, curl이 필요하다. 설치와 과거 가중치 재학습은 docs/replay65.md 참고. AMD EPYC 9V74, Python 3.12.14, PyTorch 2.11 CPU, PyMuPDF 1.26.6에서 확인했다. 과거 캐시와 고정된 모델 파일을 사용했다. 새 환경에서 모든 공개 링크가 계속 열리는지는 확인할 수 없다. 지문 불일치 시 다른 파일을 대입하지 않는다.

```bash
set -e
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
tesseract --list-langs
trial=$(mktemp -d local/attempt.XXXXXX)
for stage in 66 66b; do
  for mode in prior candidate; do
    python -Bu -m stage${stage}.bench local "$trial/$stage" "$mode"
  done
  python -BS audit${stage}.py "$trial/$stage" --write > "$trial/$stage-result.json"
done
echo "$trial"
```

비교표는 해당 폴더 아래 66/comparison.csv와 66b/comparison.csv다. prior는 65, candidate는 해당 단계, phase_a는 같은 입력의 66A 제안이다. matched는 기존 검수 수량만큼 표시한 비교 실험, strict는 별도 근거 요구 방식이다. 점수 차이와 운영체제별 OCR 차이는 별도로 확인한다. 원본 저장 위치는 local/66, local/66b다. 각 기관 문서 번호는 plan.json의 packets 순서를 1부터 센다.

## 4. 보정과 자료 분리 검증

```bash
python -B -m pytest tests/test_stage66.py -q
python -B -m stage66.development local "$trial/dev.jsonl"
python -B -m stage66.calibrate "$trial/dev.jsonl" "$trial/refit"
cmp "$trial/refit/policy.json" records/66/policy.json
python -B -c "from stage66b.calibrate import development,tune,R,json; assert tune(development())==json.loads((R/'policy.json').read_bytes())"
```

테스트는 고정 기록으로 두 보정 절차를 다시 실행한다. 원천부터 중복을 확인하려면 docs/replay65.md의 stage65.screen 명령에서 모듈을 stage66b.screen으로 바꾸고 맨 뒤에 local/66 local/66b를 추가한다. 이번에는 캐시된 과거 서명 1,875쪽부터 원본을 차례로 재대조해 1,963→2,074→2,215→2,349쪽을 확인했다. 전체 과거 자료를 빈 디렉터리에서 재수집하지는 않았다.

66A 기준 고정 fb680a3, 결과 기록 539eac8, 66B 기준 고정 2cccf4c. 브랜치는 research/risk-aware-boundaries-66이다. ZIP은 재현용 발췌본이며 Git 이력은 포함하지 않는다.
