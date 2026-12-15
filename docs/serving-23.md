# 23 · 이 프로젝트의 런타임 실측

두 측정은 입력과 작업이 달라 속도 순위를 매길 수 없다. 모델 로드와 PDF 렌더링, OCR 전후 처리가 모두 포함된 시간은 [기존 웹 측정](../records/22/profile-final.json)에서 따로 확인한다. 실제 고객 트래픽이나 동시 사용자 시험은 수행하지 않았다.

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

## TensorRT FP32 · 실행 대기

[장치 확인 기록](../records/23/tensorrt-preflight.json) · [스크립트](../tools/trt_boundary.py) · [Kaggle 노트북](../benchmarks/credit-t4.ipynb). FP32 모델과 합성 3건의 입력·ORT 기준값을 새로 생성해 해시와 배열을 검사했다. 현재 환경에서 NVIDIA 장치가 없어 cudaSetDevice(0)가 오류 35로 멈췄다. 엔진 빌드·GPU 실행 시간·동등성은 미확인이다. 다른 프로젝트의 측정은 사용하지 않았다.

1. 비공개 Kaggle Notebook에서 T4와 Internet을 켠다. 별도 제공한 credit-t4-input.zip을 **비공개 Input**으로 추가하고 credit-t4.ipynb를 가져온다. 프로젝트 확인용이며 외부 가중치가 포함된 파일을 공개하지 않는다.
2. 코드 셀 하나를 실행한다. 설치·FP32 빌드·입력별 3회 예열과 10회 동기화 실행을 진행한다. 시간에서 호스트 복사는 제외한다. 셀 및 설치 과정 전체는 GPU 환경에서 아직 검증하지 못했다.
3. /kaggle/working/credit-t4-…-result.json에서 complete, 3개의 rows, max_flips, max_delta, median_ms를 확인한다. 각 비교 기준은 동일 FP32의 로컬 ORT 출력이다. 판정 불일치가 있으면 그대로 보고한다. GPU와 드라이버, 초기 빌드 비용도 보존한다.
