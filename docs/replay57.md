# 57·57.1 검산과 재현

## 바로 검산

ZIP을 풀고 credit57 폴더에서 실행한다. Python 3.10 이상과 표준 라이브러리만 사용한다. Windows는 CHECK-57.cmd를 두 번 클릭해도 된다. 기존 55·56 폴더와 합칠 필요가 없다.

```bash
cd ~/Downloads/credit57
python3 check57.py
```

저장된 판정으로 계산한다. 표본 목록·재학습 로그·점수·정책·결과표·CSV를 상호 대조한다. 네트워크, 모델 다운로드, 개인정보 입력은 없다.

- records/57/boundaries.csv에서 조건 original을 선택하면 91행이다. D열은 정답, E·F열은 56·57의 분할 여부다.
- records/57/follow.csv에서 original을 선택하면 114행이다. D열이 정답, E~G열이 세 방식의 판정이다. L열이 1인 곳은 56 대비 바뀐 곳이다. 분할 취소가 틀린 곳도 K열에 1로 표시된다.
- 분할값 1인 쪽과 각 묶음의 첫 쪽을 시작점으로 놓고 다음 시작점 바로 앞까지를 한 서류로 센다. 양끝이 모두 맞아야 정확 복원이다. H열은 후속안의 검수 표시다. 사람의 교정은 점수에 넣지 않았다.
- 원본 주소, 역할, 쪽수와 지문은 plan.json과 follow.json에 있다. 기관에서 공개한 빈 서식의 이용 조건을 따른다. 신청서 원문, AI Hub, 가중치, 인증 정보는 포함하지 않는다.

## CPU 학습과 판독

Linux, Python 3.12, Tesseract 5.5.0에서 실행했다. 아래 명령은 ZIP 루트에서 시작한다. 시스템에 Tesseract가 있어야 한다. 실행 시 기관의 공개 PDF, 사전 학습 자료와 언어 파일을 내려받는다. 검증 때는 이전 단계의 참조 자료와 일부 가중치 캐시를 사용했다. 원문 URL이나 지문이 바뀌면 검사가 중단될 수 있다. 맥과 윈도우의 전체 재학습은 확인하지 않았다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,56,57,571,out57,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests -q
python -m stage57.screen local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55 local/56 local/57 local/571
python -m stage57.cross local local/out57/cross.jsonl
python -m stage57.ablation local local/out57/ablation.jsonl
python -m stage57.dev local local/out57/dev.jsonl
for mode in test repeat; do
  python -m stage57.run local/ref22 local/ref25 local/weights local/past local local/out57 "$mode"
done
python -m stage57.follow local/ref22 local/ref25 local/weights local/past local local/out57
python audit57.py local/out57 >local/out57/summary.json
python audit571.py local/out57 >local/out57/follow-summary.json
cmp local/out57/summary.json records/57/summary.json
cmp local/out57/follow-summary.json records/57/follow-summary.json
```

기존 기록을 보호하기 위해 매번 새 출력 폴더를 쓴다. cmp가 종료 코드 0이면 집계가 동일하다. 별도 파일에 기록한 시간은 환경마다 달라진다. 참조 PDF 일부에서 MuPDF 구문 오류와 링크 생략 경고가 발생했고 렌더링 지문과 쪽수로 검증했다. 링크 자체는 경계 단서로 사용하지 않는다.

## 코드와 기록의 대응

|확인할 내용|파일|
|---|---|
|자료 중복 검사와 표본|stage57/screen.py, records/57/plan.json, follow.json|
|특징, 손실과 학습|stage57/layout.py, train.py, stage56/model.py, test-fit.json, repeat-fit.json|
|기관별 제외와 요인 비교|stage57/cross.py, ablation.py, cross.jsonl, ablation.jsonl|
|처음 비교한 정책|stage57/policy.py, run.py, test.jsonl, repeat.jsonl|
|분할 취소만 허용한 정책|stage57/veto.py, follow.py, follow.jsonl|
|채점과 회귀 테스트|audit57.py, audit571.py, tests/test_stage57.py|

초기 커밋 06210be의 test-ms.jsonl 및 repeat-ms.jsonl에서 extra_ms는 시작점부터 잰 **57 전체 시간**이다. 이름이 부정확해 원본 로그를 보존하고 후속 실행부터 total_ms로 바꿨다. audit57.durations는 두 형식을 구분해 전체 시간에서 prior_ms를 빼고, 두 값이 동시에 있으면 거부한다. follow-ms.jsonl은 prior_ms, first_ms, total_ms를 각각 56, 57, 57.1 누적 처리 시간으로 기록한다.
