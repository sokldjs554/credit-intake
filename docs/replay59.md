# 59단계 검산과 재현

## 저장 판정 검산

ZIP을 풀고 check59.py가 있는 폴더에서 실행한다. Python 3.10 이상 표준 라이브러리로 충분하다. Windows에서는 CHECK-59.cmd를 두 번 클릭할 수도 있다.

```bash
cd ~/Downloads/credit59
python3 check59.py
```

결과 파일의 지문과 58단계 개발 판정 재현 여부, 59단계 정책과 저장된 판정, 집계표를 대조한다. 원본 PDF를 내려받거나 모델을 다시 실행하지 않는다.

직접 검산하려면 records/59/missed.csv에서 dataset이 dev이고 review58이 0인 네 줄을 찾는다. 네 줄 모두 after와 review59가 1이다. test와 original을 함께 선택하면 24줄이다. 이 중 review58이 0인 19줄에서 after가 1인 4줄, after가 0이고 review59가 1인 6줄, 둘 다 0인 9줄을 나눠 확인할 수 있다.

- page는 합친 PDF에서 새 문서가 시작되는 쪽의 1부터 센 번호다. 원본 문서 범위와 출처는 plan.json, 과거 개발 자료는 records/58/plan.json에 있다.
- boundaries.csv의 truth는 실제 경계, before와 after는 분리 제안, review58과 review59는 검수 표시다. first_decision과 veto는 과거 분리 취소를 추적할 때 사용한다.
- documents.csv에는 양쪽 끝을 모두 맞혔는지가 있다. timing.csv의 shared_ms는 기존 처리, extra_ms는 추가 판단만, total_ms는 전체 처리다. JSONL에는 원문이나 사용자 입력을 저장하지 않는다.

## 실제 CPU 재현

Linux, AMD EPYC 9V74, Python 3.12.14, PyTorch 2.11 CPU, PyMuPDF 1.26.6, Tesseract 5.5.0을 사용했다. 실행 환경에 Tesseract와 curl이 필요하다. 이전 공개 자료 캐시를 사용해 검증했다. 새 환경은 과거 단계부터 공개 자료를 받아야 하며, 발행처가 파일을 바꾸거나 내려받기를 막으면 지문 검사가 중단될 수 있다. 해당 경로에 임의 문서로 대체하지 않는다. Windows와 Mac에서 전체 학습은 검증하지 않았다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,56,57,571,58,59,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests -q
python -m stage59.data local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55 local/56 local/57 local/571 local/58 local/59
python -m stage58.train local local/models58
cmp local/models58/m58.json records/58/m58.json
python -m stage59.bench local/ref22 local/ref25 local/weights local/past local/models58 local/58 local/out59 dev
python -m stage59.bench local/ref22 local/ref25 local/weights local/past local/models58 local/59 local/out59 test
python audit59.py local/out59 --write
for file in boundaries.csv documents.csv missed.csv; do cmp "local/out59/$file" "records/59/$file"; done
```

58단계 모델을 이미 만든 경우 모델 생성 명령을 생략하고 지문을 확인한다. 출력은 기존 기록을 덮어쓰지 않으므로 새 폴더를 사용한다. 이번 검증은 기존 58단계 재학습 모델을 불러와 가중치 지문을 대조했다. 현재 실행 시간을 담은 timing.csv와 summary.json은 환경에 따라 달라진다.

- stage59/policy.py에서 근거를 추출하고 분리·검수 제안을 만든다. stage58/pipeline.py는 선택적으로 기존 텍스트를 전달한다. stage59/bench.py의 infer는 PDF 바이트와 모델만 받으며 출처나 정답을 받지 않는다.
- stage59/data.py는 1,448쪽을 검사했다. 일부 과거 PDF의 잘못된 링크 관련 경고가 있었으나 페이지 지문은 일치했다. 전체 프로젝트 pytest 328건과 하위 검사 6건이 통과했다. pytest 외부 플러그인의 사용 중단 예정 API 경고가 하나 있었다. 배포용 ZIP에는 분할 관련 코드와 일부 테스트를 담았다.
