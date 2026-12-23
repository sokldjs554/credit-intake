# 실행과 검산

## 저장 기록 확인

Mac의 다운로드 폴더에 압축을 풀었다면 아래 명령을 실행한다. Windows에서는 CHECK-63.cmd를 사용할 수 있다. Python 3.10 이상이 필요하다. GPU, 외부 전송 또는 모델 설치 없이 수행하는 집계 검산이다.

```bash
cd ~/Downloads/credit63
python3 -B -S check63.py
python3 -B -S -m stage63.review --variant dev_jpeg
python3 -B -S -m stage63.review --variant test
```

dev_jpeg의 4번과 5번 묶음에서 각각 오른쪽 4쪽의 검수 사유가 stamp_area와 unclear_consent인지 본다. 두 제안 모두 연결 상태이며 decision은 비어 있어야 한다. 정답을 확인하지 않고 검수할 때는 review.csv만 사용한다. 변경된 제안이 먼저 나온다.

누락된 검수까지 보려면 records/63/boundaries.csv에서 variant=test, group=new, truth=1, proposed=0, review=0을 찾는다. 1번 묶음 10쪽과 6번 묶음 5쪽이다. left와 right는 병합 문서의 쪽 번호다. 원문 파일의 실제 쪽은 documents.csv와 plan.json에서 대응시킬 수 있다. 목록 밖의 오류는 검수 CSV만으로 발견할 수 없다.

- plan.json과 protocol.md에 공개 원천, 지문, 지정 범위와 기준을 기록했다. 명세와 파일 지문 일치 여부는 check63.py가 확인한다.
- predictions.jsonl에는 61, 62B, 63의 판정과 판정에 사용한 특징이 있다. 자료 선택용 기관명이나 정답 범위를 모델에 전달하지 않는다. timing.jsonl은 별도로 측정한 기존·개선 시간이다.
- test는 신규 기관 7묶음과 보조 3묶음을 합쳐 실행한 조건이다. comparison.csv의 new는 신규 기관만, new_same은 세 기관이 함께 들어간 묶음을 제외한 결과다. aux는 보조 비교, dev는 개발 자료다. every는 매 쪽 분리다.
- test_repeat은 같은 표본을 한 번 더 처리한다. test_reordered는 맨 앞 문서를 끝으로 옮긴다. test_jpeg는 흑백 JPEG 품질 65로 변환한 자료다. 원본과 별개 문서 수로 더하지 않는다.

## 실제 CPU 재현

Linux, AMD EPYC 9V74, Python 3.12.14, PyTorch 2.11 CPU, PyMuPDF 1.26.6, Tesseract 5.5.0을 사용했다. 실행 환경에 Tesseract와 curl이 필요하다. 이전 공개 자료 캐시를 사용해 검증했다. 새 환경은 과거 단계부터 공개 자료를 받아야 하며, 발행처가 파일을 바꾸거나 내려받기를 막으면 지문 검사가 중단될 수 있다. 해당 경로에 임의 문서로 대체하지 않는다. Windows와 Mac에서 전체 학습은 검증하지 않았다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,56,57,571,58,59,60,61,62,62b,63,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests -q
python -m stage63.screen local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55 local/56 local/57 local/571 local/58 local/59 local/60 local/61 local/62 local/62b local/63
python -m stage58.train local local/models58
cmp local/models58/m58.json records/58/m58.json
```

기존 모델이 있으면 학습만 건너뛴다. 공개 원본과 가중치는 ZIP에 포함하지 않았다. 아래 명령은 모델 준비 후 같은 폴더에서 실행한다.

## 새 기관 한 묶음 직접 추론

아래 첫 명령은 전라남도 공개 자료에서 정해둔 범위 10쪽을 묶는다. 두 번째 명령은 모델을 불러와 추론한다. 이 실행에는 정답 파일이 필요하지 않다.

```bash
python -c "from audit63 import spec,Path;from stage59.data import packet;s=spec();Path('local/new.pdf').write_bytes(packet(s,s['packets'][0],Path('local/63')))"
python -m stage63.infer local/new.pdf > local/decision.json
```

decision.json 안에 9쌍이 있어야 한다. 기준안 base, 62B prior, 이번 제안 proposed를 대조한다. 마지막 두 쪽은 실제로 구분해야 하는데 세 방식 모두 놓쳤다. 자동 등록은 비활성화했다. 입력은 1~20쪽, 최대 25MiB의 암호가 걸리지 않은 PDF를 사용한다.

## 전체 실제 추론과 결과 대조

```bash
python -m stage63.bench local local/out63
python audit63.py local/out63 --write
for file in boundaries.csv documents.csv review.csv comparison.csv; do cmp "local/out63/$file" "records/63/$file"; done
python -m stage63.review --input local/out63/predictions.jsonl --variant test_jpeg
```

매번 새로운 출력 경로를 지정한다. 실행 환경이 달라지면 OCR 결과가 변할 수 있다. 시간은 동일 환경에서도 변동하므로 결과 대조에서 제외한다. 과거 공개 파일의 재다운로드 가능성은 재검증하지 않았다.

## 이전 64부 회귀 검사

모델 준비와 원본 확보 후 다음 명령을 사용한다. 저장한 62B 판정을 사용하며 PDF 텍스트와 OCR 입력 특징을 재생성해 확인한다.

```bash
python -m stage63.history local > local/history.csv
cmp local/history.csv records/63/history.csv
```
