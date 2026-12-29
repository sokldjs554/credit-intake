# 내 PC에서 PDF 판독
64비트 Python 3.11 또는 3.12, 여유 디스크 15 GB 이상, 메모리 16 GB 이상 권장. 처음 실행할 때 패키지와 Qwen 가중치를 받습니다. 원본은 PC의 127.0.0.1에만 전달합니다. 압축을 먼저 풀고 그 폴더에서 실행하세요.

Windows PowerShell
```
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe local.py
```
Linux 또는 Apple Silicon macOS
```
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python local.py
```
Intel Mac은 이 버전의 PyTorch 휠이 제공되지 않습니다. Windows 또는 Linux를 권장합니다.
http://127.0.0.1:8765 에 접속해 2~20쪽 PDF를 열고 ‘분석 상세’ → ‘VLM 결과 연결 및 실행 방법’에서 ‘이 PC에서 VLM 실행’을 누릅니다. 첫 실행은 모델 다운로드 때문에 오래 걸릴 수 있습니다. 진행 상황은 터미널에 표시됩니다. CPU에서는 경계 한 곳에 수십 초 이상 걸릴 수 있습니다. 실행 중 탭을 닫아도 진행 중인 모델 계산은 서버에 남을 수 있습니다. 완전히 종료하려면 터미널에서 Ctrl+C를 누르세요. 여러 사람이 쓰는 컴퓨터에서는 민감한 PDF를 처리하지 마세요.

웹 데모에 연결할 JSON만 만들 때는 가상환경의 python으로 `python runner.py "파일.pdf"`를 실행하세요. 같은 폴더에 생기는 파일.vlm.json에 파일 지문과 경계별 응답, 시간만 담깁니다. 같은 PDF를 웹 데모에서 열고 VLM 결과 연결을 선택합니다. 전체 검수 결과 JSON은 원문과 추출값을 포함하므로 공개하지 마세요.

- 가중치가 PC에 이미 있으면 환경변수 CREDIT_QWEN을 모델 디렉터리로 설정하세요. CLI는 --model 옵션을 사용합니다.
- [모델과 이용 조건](https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct) · Qwen Research License 확인 필수. 원본 Qwen 가중치는 동봉하지 않습니다.
- 딥러닝은 쪽 경계 판정용입니다. PDF.js와 한국어 Tesseract로 글을 읽고 다섯 종류의 서류와 필드를 규칙으로 찾습니다. 분할안 적용은 사용자가 명시적으로 선택합니다. 금융기관 등록 기능이 없습니다.
