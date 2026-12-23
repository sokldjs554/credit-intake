# 58단계 검산과 재현

## 1. 결과만 검산하기

ZIP 압축을 푼 뒤 check58.py가 보이는 폴더에서 실행한다. Python 3.10 이상 표준 라이브러리로 충분하다. Windows에서는 CHECK-58.cmd를 두 번 클릭할 수 있다.

```bash
cd ~/Downloads/credit58
python3 check58.py
```

이 명령은 저장된 경계와 점수로 정책·채점·CSV를 재계산한다. 실제 추론과 시간 측정은 하지 않는다. GPU와 VS1.zip, 인증키, 기존 단계 폴더는 필요 없다.

- records/58/documents.csv에서 original만 선택하고 prior와 after 열을 더하면 10과 23이다. fast는 처리 경로만 바꾼 판정, no_expansion은 새 판단 방식에 기존 점수만 넣은 결과다.
- boundaries.csv에서 original의 packet 1을 본다. truth가 1인 쪽은 3·6·7쪽이고 after는 3·7쪽이다. 놓친 6쪽의 review도 0이다. additional.csv의 middle은 같은 신청서 위치 변경, new는 추가 자료다.
- timing.csv에서 reordered를 제외한 22행의 prior_ms와 after_ms 중앙값을 비교한다. 시간은 실제 재실행마다 달라진다. 각 파일의 행 번호 대신 packet과 variant를 사용한다.

## 2. CPU에서 재학습하고 PDF로 다시 추론하기

Linux, AMD EPYC 9V74, Python 3.12.14, PyTorch 2.11 CPU, PyMuPDF 1.26.6, Tesseract 5.5.0을 사용했다. 실행 환경에 Tesseract와 curl이 필요하다. 이전 공개 자료 캐시를 사용해 검증했다. 새 환경은 과거 단계부터 공개 자료를 받아야 하며, 발행처가 파일을 바꾸거나 내려받기를 막으면 지문 검사가 중단될 수 있다. 해당 경로에 임의 문서로 대체하지 않는다. Windows와 Mac에서 전체 학습은 검증하지 않았다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,56,57,571,58,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests -q
python -m stage58.data local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55 local/56 local/57 local/571 local/58
python -m stage58.train local local/models58
cmp local/models58/m58.json records/58/m58.json
python -m stage58.bench local/ref22 local/ref25 local/weights local/past local/models58 local/58 local/out58
python -m stage58.challenge local/ref22 local/ref25 local/weights local/past local/models58 local/58 local/out58
python audit58.py local/out58 --write
for file in documents.csv boundaries.csv additional.csv; do cmp "local/out58/$file" "records/58/$file"; done
```

재실행은 새 모델·출력 폴더를 사용한다. 기준 57.1은 stage58/bench.py에서 기존 추론과 약관 검토를 호출한다. 새 경로는 stage58/pipeline.py와 policy.py에 있다. 주 실험은 11개 묶음에 원순서·반복·순환 3조건, 추가 검사는 12개 묶음이다. 실제 새 시간은 local/out58/timing.csv에서 확인한다. 점수까지 같은 경우에만 boundaries.csv 비교가 통과한다. 저장 모델과 원본 PDF는 압축 파일에서 제외했다.

## 3. 검증 기록

원자료 지문과 렌더링 중복 검사 1,364쪽을 통과했다. 일부 과거 PDF에서 MuPDF가 문법·손상된 링크 경고를 냈다. 렌더링 지문과 쪽수는 일치했다. 별도 재학습 후 m58.json의 손실 기록과 세 모델 지문이 일치했다. 프로젝트 전체 테스트는 307건과 하위 검사 6건이 통과했다. pytest 플러그인에서 향후 버전 관련 경고 1건이 있었다. ZIP은 분할 실험에 필요한 일부 테스트만 포함한다.
