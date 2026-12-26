# 120단계 재현

압축을 풀고 credit120 폴더 안에서 실행한다. 원본 PDF, Qwen 가중치, AI Hub 자료, 고객 서류와 인증 정보는 포함하지 않았다. 다음 명령은 서로 다른 수준의 검증이다.

## 저장 기록 검산

Python 3.11 이상에서 외부 패키지 없이 가능하다. 이 명령은 공개 자료를 내려받거나 모델을 실행하지 않는다. 두 패널에서 경계별 판단과 검수 대기열, 기관별 통계, VLM 토큰 채점 및 첫 실측 결과를 저장 기록과 대조한다.

```bash
python3 -BS -m stage120.verify
```

## CPU에서 PDF 직접 처리

[119단계 환경 설치](replay119.md)의 Linux CPU 환경을 사용한다. Python 3.12, 한국어·영어 Tesseract 5와 libtesseract가 필요하다. TESSDATA_PREFIX는 설치한 언어 파일 디렉터리로 지정한다. 처음에는 PyTorch와 Meta에서 사전학습 체크포인트를 받아 지문을 확인한다. 다운로드 가능한 공개 예제만 사용한다. 결과를 덮어쓰지 않으므로 재실행할 때는 새 출력 파일명을 준다.

```bash
export OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B -m stage120.verify --deep
python -B -m pytest -q tests -p no:cacheprovider
python -Bu -m stage120.inspect_pdf --example 9 --challenge --output local/paju.json
python -Bu -m stage120.inspect_pdf --example 2 --challenge --output local/scholarship.json
```

deep은 위험도를 다시 학습해 계수와 해제 기준을 대조하고 저장된 가중치를 검사한다. inspect_pdf는 실제로 PDF를 처리한다. 자신의 비식별 PDF는 --example 9 대신 --pdf 파일명.pdf를 쓴다. 전체 문서 분할 경로에 VLM은 들어가지 않는다.

- 파주 예제 11쪽에서 old는 기존 단건 경로의 연결, split은 119의 새 문서 제안이다. flag120은 검수 여부다. comparison에서 veto와 proposal을 확인한다. 신청서와 첨부를 나누는 기준에 따라 검수자가 원문에서 이 판단을 검토할 수 있다.
- 장학생 추천 예제는 2쪽이 별도 안내문이다. 기존 연결을 유지하면서 disagree와 alert가 켜지는지 본다. alert가 참이어도 urgent는 PDF 안의 검수 한도에 따라 거짓일 수 있다.
- 기본 출력 boundaries는 첫 실험, comparison은 후속 진단이다. 제안은 자동 등록되지 않는다. 처음 받은 PDF는 출처와 이용 조건을 확인한다.

## 학습과 전체 추론

새 작업 폴더로 실행한다. 공식 공개 URL이 바뀌면 원본 지문을 확인하기 전에는 대체 자료로 점수를 내지 않는다. fit은 117~119에 대해 동봉된 기존 방식의 신호를 사용한다. 120의 실제 PDF와 새로 만든 신호는 아래 명령으로 처리한다. PDF 다시 받기와 학습 및 모델 로딩은 기록된 모델 시간에 포함되지 않는다.

```bash
mkdir -p local/run120
python -Bu -m stage120.train local/cache local/deit.pt local/train120
python -Bu -m stage120.run vit local/cache local/run120 local/deit.pt records/120/vit.pt
python -Bu -m stage120.fit local/run120
python -Bu -m stage120.run base local/cache/120 local local/run120/test local/mobile.pt
python -BS -m stage120.audit local/run120 --write
python -Bu -m stage120.confirm_run local/cache/120b local local/run120/confirm local/mobile.pt local/deit.pt
python -BS -m stage120.challenge local/run120 --write
```

학습 재현과 고정 체크포인트 시험을 분리했다. train은 119 학습 코드의 공개 문서 복원 절차와 같은 구성이다. 모델과 원본을 재취득하려면 인터넷이 필요하다. 가중치와 원본 지문이 달라지면 환경 간 재현 여부를 따로 판단한다.

## Qwen2.5-VL-3B-Instruct

Transformers 4.57.6에서 실행했다. MODEL에 원본 BF16 체크포인트와 프로세서가 함께 있는 로컬 폴더를 지정한다. CPU 실행을 재현하려면 CUDA를 숨긴다. 모델 데이터는 약 7.1 GiB이며 추론 중 추가 메모리가 필요하다. Qwen 전체를 다시 학습하지 않는다. 캐시는 외부에 공유하지 않는다.

```bash
export CUDA_VISIBLE_DEVICES="" OMP_THREAD_LIMIT=3 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
python -Bu -m stage120.cache_vlm "$MODEL" local/cache local/hidden120 115 116 117 118 119 120
python -Bu -m stage120.lora train local/hidden120 local/adapter120
python -Bu -m stage120.lora test local/hidden120 local/adapter120 "$MODEL"
python -Bu -m stage120.live "$MODEL" local/cache/120 local/adapter120
```

cache_vlm은 PDF 상단 영상과 짧은 추출 텍스트를 입력해 두 순서의 프롬프트를 실제 추론한다. train은 마지막 선형층 입력을 이용한다. test는 마지막 선형층 출력과 잔차에서 원래 A/B 점수와 전체 어휘 1위가 그대로 재현되는지 확인하고 어댑터를 평가한다. live는 첫 쌍에서 모델에 직접 어댑터를 연결해 캐시 계산과 비교한다. 추론 환경이 달라지면 BF16 동점이나 사소한 반올림도 불일치로 검출될 수 있다.
