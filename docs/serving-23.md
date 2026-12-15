# 23–24 · 이 프로젝트의 런타임 실측

런타임별 입력·장비·정밀도·측정 범위가 달라 시간만으로 속도 순위를 매길 수 없다. 모델 로드와 PDF 렌더링, OCR 전후 처리가 모두 포함된 시간은 [기존 웹 측정](../records/22/profile-final.json)에서 따로 확인한다. 실제 고객 트래픽이나 동시 사용자 시험은 수행하지 않았다.

## NVIDIA Triton Inference Server

[실행 코드](../tools/serve_bench.py) · [CPU 설정](../benchmarks/triton/boundary/config.pbtxt) · [원시 결과](../records/23/triton.json). Linux x86-64 CPU, [서버 2.75.0 배포본](https://github.com/triton-inference-server/server/releases/tag/v2.75.0), ONNX Runtime 백엔드 1개, 세션 내부 스레드 2개. 동일한 INT8 그래프와 이미지·OCR 단서를 사용한다. 각 묶음에서 3회 예열, 10회 측정, 로컬과 HTTP 순서를 번갈아 실행했다. 로컬은 session.run, HTTP는 직렬화·루프백 요청·응답 복원을 포함한다.

| 합성 입력 | 쪽 | 로컬 중앙값 ms | Triton HTTP 중앙값 ms | 경계 판정 변화 |
|---|---:|---:|---:|---:|
| H07 | 13 | 104.33 | 146.60 | 0/12 |
| H02 | 15 | 106.17 | 125.20 | 0/14 |
| H06 | 13 | 80.85 | 96.50 | 0/12 |
| 30개 관측 통합 | | 94.96 | 124.63 | 0/38 |

모든 호출에서 로짓 최대 절대차가 0이었다. 이번 단건 CPU 조건에서는 서버 경유가 더 느렸다. 앞선 [공유 CPU 1](../records/23/triton-shared.json)과 [2](../records/23/triton-shared2.json)는 다른 모델을 준비하던 시간과 겹쳐 분리했다.

[기본 환경](review-app.md)에서 work에 경계 그래프를 재생성하고 samples에 합성 입력을 둔다. TR은 서버 압축 해제 디렉터리다. CUDA 런타임·CUPTI·DCGM 등 해당 빌드의 동적 라이브러리가 필요하다. 실제 측정은 네이티브 서버로 수행했다.

```bash
mkdir -p "$work/repo/boundary/1"
cp benchmarks/triton/boundary/config.pbtxt "$work/repo/boundary/"
cp "$work/packet11-int8.onnx" "$work/repo/boundary/1/model.onnx"
export LD_LIBRARY_PATH="$TR/lib64:$TR/backends/onnxruntime:$LD_LIBRARY_PATH"
"$TR/bin/tritonserver" --model-repository="$work/repo" --backend-directory="$TR/backends" --http-address=127.0.0.1 --http-port=8956 --allow-metrics=false --allow-grpc=false --allow-gpu-metrics=false
```

별도 터미널에서 동일한 work와 Python 환경을 지정한다.

```bash
export OMP_THREAD_LIMIT=1
python -m tools.serve_bench "$work" samples "$work/triton.json" --save "$work/inputs"
python -m tools.trt_boundary "$work/inputs" --prepare "$work" --out "$work/gpu"
python tools/trt_boundary.py "$work/gpu" --check
```

## vLLM CPU 오프라인 생성

[코드](../tools/vlm_check.py) · [반복 원본](../records/23/vllm.json) · [학습 동시 실행](../records/23/vllm-shared.json). [Qwen2.5-VL-3B-Instruct](https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct/tree/66285546d2b821cf421d4f5eb2576359d3770cd3) 가중치 두 파일의 SHA-256을 대조했다. 모델은 별도 라이선스가 적용되며 여기에는 포함하지 않았다. vLLM 0.21.0+cpu, PyTorch 2.11.0+cpu, Transformers 4.57.6, BF16, 동시 요청 1, 길이 512, temperature 0, 출력 상한 12토큰, prefix와 이미지 캐시 비활성화.

첫 쪽의 고정 영역을 잘라 672×84로 변환한 뒤 generate 호출만 쟀다. 초기화 73.50초, H07 예열 12.88초를 제외했다. H07·N01·N05의 여섯 자리 번호를 두 번씩 맞혔다. 중앙값 4,370.68ms. 세 문서 모두 기존에 분석한 합성 사례다. 이전 규칙의 오답·보류를 점검하는 소규모 실험으로 새 양식의 정확도를 뜻하지 않는다. 실제 웹에는 연결하지 않았다.

격리 환경에서 [공식 CPU 휠](https://github.com/vllm-project/vllm/releases/download/v0.21.0/vllm-0.21.0%2Bcpu-cp38-abi3-manylinux_2_34_x86_64.whl) 및 호환 패키지를 준비한다. 예시 바인딩은 CPU 0~3을 쓸 수 있는 환경 기준이다. 초기 실행에서 스레드 제한과 메모리 부담이 있어 기존 OCR 스레드 제한을 해제하고 멀티모달 메모리 프로파일링을 생략했다. 읽기 전용 캐시 경고와 종료 시 정리 경고가 있었으나 모든 생성과 JSON 저장 및 정상 종료를 확인했다. 아래에서는 쓰기 가능한 캐시를 지정한다.

```bash
unset OMP_THREAD_LIMIT
export VLLM_CPU_OMP_THREADS_BIND=0-3 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
export VLLM_TARGET_DEVICE=cpu VLLM_CPU_KVCACHE_SPACE=1 VLLM_NO_USAGE_STATS=1
export VLLM_CACHE_ROOT="$work/vllm-cache"
hf download Qwen/Qwen2.5-VL-3B-Instruct --revision 66285546d2b821cf421d4f5eb2576359d3770cd3 --local-dir "$work/qwen"
HF_HUB_OFFLINE=1 python -m tools.vlm_check "$work/qwen" samples "$work/vllm.json"
```

<a id="t4"></a>
## 24 · Kaggle TensorRT FP32 측정

[사용자 제출 원본](../records/24/credit-t4-bexclte8-result.json) · [검산과 CPU 재실행](../records/24/verified.json) · [측정 코드](../tools/trt_boundary.py) · [검증 코드](../tools/verify_t4.py) · [검증 테스트](../tests/test_t4_validation.py)

지원자가 [Kaggle 노트북](../benchmarks/credit-t4.ipynb)을 실행해 결과를 전달했다. 표시된 Tesla T4 두 장 중 **0번 한 장**을 사용했다. 드라이버 580.178.04, TensorRT 10.13.3.9, FP32, TF32 해제. 엔진 빌드 7.827초, 직렬화된 엔진 52,334,188바이트(49.91MiB). 엔진 크기는 GPU 사용 메모리와 다르다. [이전 CPU 환경에서 장치 초기화에 실패한 기록](../records/23/tensorrt-preflight.json)도 보존했다.

| 합성 접수 | 쪽 | 경계 / 비경계 | ORT 대비 변경 | 모델 중앙값 | 최대 로짓 절대차 |
|---|---:|---:|---:|---:|---:|
| H07 | 13 | 4 / 8 | 0 | 10.04ms | 4.77e-7 |
| H02 | 15 | 5 / 9 | 0 | 12.35ms | 7.15e-7 |
| H06 | 13 | 4 / 8 | 0 | 9.91ms | 5.96e-7 |

- 각 입력에서 예열 3회 후 10회 측정했다. 30회 전체의 중앙값은 10.0774ms다. GPU에 입력을 올린 뒤 실행 요청부터 스트림 동기화까지 쟀다. 입력 복사, 출력 복사, PDF 렌더링, OCR, HTTP, 빌드는 제외했다. 30회는 같은 3건의 반복 측정이다.
- Codex가 입력 ZIP의 파일 5개 해시를 노트북과 대조하고 같은 그래프를 ORT CPU 1.23.2로 재실행했다. 세 입력 모두 저장 기준과 로짓 차이가 0이었다. GPU 결과 JSON에는 매 회차 시간, 마지막 로짓과 반복 중 최대 차이·판정 변화 수가 있다. 마지막 로짓은 직접 재검산했고 앞선 회차의 개별 로짓은 보존되지 않았다.
- 임계값은 0이다. [합성 정답표](../records/21/manifest.json)와 대조한 마지막 출력에서 실제 경계 13곳과 비경계 25곳이 일치했다. H02의 중복 신청서와 H06의 쪽 번호 누락은 검수 단계에서 계속 보류한다. 분할 일치는 문서 등록 적합성이나 실제 금융 서류의 일반화 성능을 보장하지 않는다.
- 이전 CPU INT8과 정밀도·장비·측정 구간이 다르다. 같은 장비에서 ORT GPU와 TensorRT를 비교한 가속률은 미측정이다.

### 재현

노트북을 Kaggle에서 가져와 비공개 입력에 TensorRT-T4.zip을 추가하고 GPU T4와 Internet을 켠다. 코드 셀 실행 후 /kaggle/working/credit-t4-…-result.json이 생성된다. 위의 준비 절차로 재구성한 입력은 ZIP에서 각 파일이 최상위에 있어야 한다. 노트북은 최초 배포물의 바이트 단위 해시를 확인하므로 재생성한 압축 파일의 내부 데이터 직렬화 방식이 달라지면 중단될 수 있다.

저장소 루트의 Python 환경에서 다음 명령으로 결과를 검사한다. 첫 명령은 결과만 검산한다. 두 번째는 원래 입력 ZIP이 필요하다.

```bash
python -m tools.verify_t4
python -m tools.verify_t4 --zip "$HOME/Downloads/TensorRT-T4.zip"
python -m pytest tests/test_t4_validation.py -q
```

새 결과를 확인할 때는 --raw 뒤에 해당 JSON 파일을 지정한다. 중간에 멈춘 결과, 다른 모델, 누락된 입력, 중앙값 오류, 마지막 출력과 모순되는 판정 변화는 검증을 통과하지 못한다.
