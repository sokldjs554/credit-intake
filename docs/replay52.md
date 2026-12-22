# 52단계 재현 방법

## 기록만 검산하기

압축을 풀고 credit52 폴더에서 실행한다. Python 3.10 이상 표준 라이브러리만 필요하다. Windows에서는 py -X utf8 check52.py를 사용할 수 있다.

```bash
python check52.py
python audit52.py
```

records/52/plan.json에 파일별 출처, SHA-256, 쪽별 렌더링 지문, 종류, 정답 순서와 첨부 유형을 기록했다. protocol.md가 사전 기준이다. results.jsonl은 원래 순서와 첫 파일을 뒤로 옮긴 순서의 예측이다. 각 배열 첫 항목이 2쪽 앞 경계이며 1은 분리다. context에 이유와 검수 표시를 남겼다. summary.json의 multi_exact는 다쪽 신청서 양끝 일치, multi_uncut은 내부 절단이 없는 수다. extra는 잘못 자른 쪽, missed는 잘라야 했던 쪽의 시작 번호다. repeat.jsonl은 검수 함수를 다시 실행한 결과다. dev.jsonl과 development.json은 개발용 자료로 신규 성능에 합치지 않는다. 개발 자료는 유형별 약관·사본 주석이 없어 해당 하위 집계는 사용하지 않는다.

## 실제 모델 다시 학습하고 비교하기

Linux CPU, Python 3.12, PyMuPDF 1.26.6과 Tesseract 5.5.0 환경을 사용했다. Tesseract 실행 파일이 PATH에 있어야 한다. Windows와 macOS의 새 설치는 검증하지 않았다. GPU·AI Hub 신청서·개인 모델이 필요 없다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,kb,out,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests/test_continuity52.py -q
python -m stage52.run local/ref22 local/ref25 local/weights local/past local/kb local/out/test.jsonl
python audit52.py local/out/test.jsonl
python -m stage52.repeat local/ref22 local/ref25 local/weights local/past local/kb local/out/repeat.jsonl
python -m stage52.run local/ref22 local/ref25 local/weights local/past local/kb local/out/dev.jsonl --dev
python audit52.py local/out/dev.jsonl --dev
```

코드가 공개 참조 PDF, RVL-CDIP 일부, ResNet-18 가중치, 평가용 PDF를 캐시에 받는다. 기존 학습 자료와 가중치는 이번 실행 때 캐시에서 읽었다. 출처가 개정되거나 내려가면 같은 실험을 재현하지 못할 수 있다. 지문 불일치 시 다른 버전으로 대체하지 않는다. 결과 파일에는 매번 새 이름을 쓴다. 원본·가중치·고객 정보는 포함하지 않았다.

## 한 묶음 직접 검수하기

아래 첫 줄은 평가용 PDF를 로컬에 병합한다. 먼저 육안으로 원본 경계를 적은 뒤 두 번째 명령을 실행한다. 모델은 정답표를 읽지 않는다. 출력에는 기존 범위, 제안 범위, 확인할 쪽, 각 경계의 이유가 담긴다. 페이지는 1부터 시작하며 양끝을 포함한다. 신뢰할 수 있는 공개 서식만 사용한다. 입력 한도는 20쪽, 25 MiB다.

```bash
python -c "from stage52.data import merge,plan,Path; s=plan(); Path('local/sample.pdf').write_bytes(merge(s['packets'][8],s['docs'],Path('local/kb')))"
python -m stage52.review local/ref22 local/ref25 local/weights local/past local/sample.pdf local/out/one.json
```

## 수정안 검산과 실측

두 번째 시험의 기준과 목록은 records/52/second-protocol.md 및 second.json이다. 아래 첫 줄은 기록 검산만 하므로 압축 해제 직후 실행할 수 있다. 나머지는 위 CPU 실험과 같은 환경과 캐시를 사용한다. 숫자는 학습용 과거 서식, 첫 평가 서식, 새 서식 순으로 비교한다. test 모드는 새 기관과 진단군을 구분해서 저장한다. dev는 규칙을 바꾼 뒤 첫 표본에서 한 재검사다. repeat는 별도 학습·재병합·판독 후 검수용 출력으로 비교한다.

```bash
python audit_guard52.py
python -m stage52.second local/ref22 local/ref25 local/weights local/past local/kb local/out/second.jsonl test
python -m stage52.second local/ref22 local/ref25 local/weights local/past local/kb local/out/development.jsonl dev
python -m stage52.second local/ref22 local/ref25 local/weights local/past local/kb local/out/check.jsonl repeat
python audit_guard52.py local/out/second.jsonl local/out/development.jsonl local/out/check.jsonl
python -m stage52.second local/ref22 local/ref25 local/weights local/past local/sample.pdf local/out/revised.json one
```

guard-summary.json의 original만 새 기관 원래 순서다. reordered는 첫 파일을 끝으로 옮긴 결과다. diagnostic은 이전 기관 사본·특약 시험이다. 숫자 비교는 pair107과 guarded를 본다. context는 실패했던 첫 제안이다. broad_hit는 여러 쪽짜리 신청·요청·의뢰가 정확히 복원된 수, multi_exact는 그중 신청서·신청 서식만 센 수다. 문서별 성공과 실패는 detail의 multi_hits에 있다. check_pages는 모델 간 판단 불일치, 약관·사본 같은 주의 항목 등을 우선 표시한다. 표시하지 않은 경계도 사람이 확인해야 한다.

주요 이유 코드는 matched_copy(보관 주체만 바뀐 같은 제목), series(연속 쪽수), attachment(첨부 약관·특약), repeated_set(같은 배치가 다시 등장), distinct_title(다른 제목과 경계 근거), separate_terms(독립 약관), body(본문), visual107(시각 모델 유지)이다. 예측 로그에 원문 전체나 신청인 정보를 기록하지 않는다.

## 기존 사본 오답 한 건 다시 읽기

다음 명령은 51단계의 검증용 두 번째 병합본을 다시 만든다. 52단계에서는 이 자료를 학습에도 사용했으므로 회귀 검사로만 해석한다. records/52/copy-check.json과 비교한다. 기존에 1·2·3·4쪽으로 나뉘던 지급보증 서식이 1~4쪽으로 이어지고 다음 원본은 5쪽에서 시작한다.

```bash
python -c "from stage52.data import merge,Path; from stage51.data import plan; s=plan(); Path('local/old.pdf').write_bytes(merge(s['packets'][1],s['docs'],Path('local/past')))"
python -m stage52.second local/ref22 local/ref25 local/weights local/past local/old.pdf local/out/old.json one
```

## 확인한 범위

- 프로젝트 전체 pytest 235개 통과. 패키지에는 52단계 전용 테스트 16개와 실행에 필요한 모듈을 발췌했다. 전체 이력과 다른 단계의 테스트 전체를 담은 백업은 아니다.
- 재현 환경에서 ZIP 해제 후 SHA256SUMS 검증, 두 결과표 다시 계산, 16개 테스트를 실행했다. anyio의 pytest 플러그인에서 지원 중단 예정 경고 1건이 있었다.
- 테스트용으로 만든 9번째 KB국민카드 묶음은 기존 1~4, 5~6, 7~12, 13쪽에서 수정안 1~4, 5~12, 13쪽으로 바뀐다. 2쪽과 4쪽은 matched_copy, 7쪽은 attachment로 유지한다. 전체 판단은 guard-dev.jsonl의 9번째 줄에서 확인할 수 있다.
