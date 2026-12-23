# 62단계 재현

## 컴퓨터에서 집계만 확인

ZIP을 풀고 check62.py가 있는 폴더에서 Python 3.10 이상을 사용한다. Windows는 CHECK-62.cmd를 실행할 수 있다. Mac 터미널은 아래와 같다.

```bash
cd ~/Downloads/credit62
python3 -B -S check62.py
python3 -B -S -m stage62.review
```

외부 전송과 GPU 사용 없이 저장한 결과의 지문, 규칙 재적용, 반복 판정과 표를 검산한다. 마지막에 2차 전체 정확 복원 13→13, 검수 33→25, 누락 3→2, 과분할 1→6이 나온다. 위 명령은 OCR을 재실행하지 않는다.

## 원문을 직접 대조할 때

먼저 records/62b/review.csv에서 conflict=1인 여섯 곳을 본다. packet은 묶음 번호, left와 right는 양쪽 쪽 번호다. 1번 묶음 7~8쪽과 10~11쪽을 비교한다. 오른쪽 쪽에서 새 계약이 실제로 시작하는지 기록한 뒤 boundaries.csv의 original 행에서 truth와 비교한다. 1은 분리, 0은 연결이다. base, a, b는 각 버전의 제안이다. 검수할 곳은 decision을 비웠다. 검수 목록은 정답을 읽지 않는다.

records/62에는 1차 기록, records/62b에는 2차 기록이 있다. protocol.md와 plan.json은 선정 기준과 원천, predictions.jsonl은 판정과 특징, timing.jsonl은 측정값, documents.csv는 문서별 결과다. reg_dev 및 reg_original은 각각 61단계와 1차 원본에 62B 후처리를 적용한 회귀 결과다.

## 실제 CPU 재현

Linux, AMD EPYC 9V74, Python 3.12.14, PyTorch 2.11 CPU, PyMuPDF 1.26.6, Tesseract 5.5.0을 사용했다. 실행 환경에 Tesseract와 curl이 필요하다. 이전 공개 자료 캐시를 사용해 검증했다. 새 환경은 과거 단계부터 공개 자료를 받아야 하며, 발행처가 파일을 바꾸거나 내려받기를 막으면 지문 검사가 중단될 수 있다. 해당 경로에 임의 문서로 대체하지 않는다. Windows와 Mac에서 전체 학습은 검증하지 않았다.

```bash
python3.12 -m venv .cpu
source .cpu/bin/activate
python -m pip install -r docs/intake-requirements.txt PyMuPDF==1.26.6
mkdir -p local/{ref22,ref25,weights,past,52,53,54,55,56,57,571,58,59,60,61,62,62b,tess}
export TESSDATA_PREFIX="$PWD/local/tess"
for lang in eng kor; do curl -fL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata" -o "$TESSDATA_PREFIX/$lang.traineddata"; done
tesseract --list-langs
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -m pytest tests -q
python -m stage62.screen local/ref22 local/ref25 local/weights local/past local/52 local/53 local/54 local/55 local/56 local/57 local/571 local/58 local/59 local/60 local/61 local/62 local/62b
python -m stage58.train local local/models58
cmp local/models58/m58.json records/58/m58.json
```

기존 모델이 있으면 학습만 건너뛴다. 공개 원본과 가중치는 ZIP에 포함하지 않았다. 아래 명령은 모델 준비 후 같은 폴더에서 실행한다.

## 실제 추론 한 묶음

```bash
python -c "from audit62b import spec,Path;from stage59.data import packet;s=spec();Path('local/packet.pdf').write_bytes(packet(s,s['packets'][0],Path('local/62b')))"
python -m stage62.infer local/packet.pdf > local/decision.json
```

17쪽의 pairs 16건, review_queue 11건을 확인한다. 이 명령은 준비된 모델로 PDF를 처리한다. CLI가 모델을 불러오는 시간은 집계에서 제외한다.

## 전체 비교 재실행

```bash
python -m stage62.bench local/ref22 local/ref25 local/weights local/past local/models58 local/61 local/62 local/out62
python audit62.py local/out62 --write
python -m stage62.second local/ref22 local/ref25 local/weights local/past local/models58 local/62b local/out62b
python -m stage62.recheck local/61 local/62 local/out62b
python audit62b.py local/out62b --write
for k in 62 62b; do for f in boundaries.csv documents.csv comparison.csv; do cmp local/out$k/$f records/$k/$f; done; done
python -m stage62.review --input local/out62b/predictions.jsonl --variant jpeg
```

out62와 out62b는 새 경로를 쓴다. recheck는 기록된 1차 판정과 해당 PDF에서 읽은 텍스트로 회귀 검사를 한다. 처리 시간은 실행마다 달라진다. 검산 실패 시 이전 정답이나 결과를 덮어쓰지 않는다.
