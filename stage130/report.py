"""Build the Korean verification note from the recorded pair decisions."""
from pathlib import Path
import json
from stage130.packet import LOCK

def generate():
    raw=json.loads(LOCK.with_name('scores.json').read_bytes())
    lines=['# 기업여신 · 서류 경계 판독 검증','',
           '사전 기준은 1be6c94의 protocol.md와 frozen.json에 기록했다. 전체 경계가 분모이며 보류도 포함했다. 과분할은 같은 서류를 자른 경우, 누락은 다른 서류를 붙인 경우다.','']
    for tag,label in [('fresh','기록상 신규 3기관'),('related','기존에 본 기관 · 별도 참고')]:
        s=raw[tag]
        lines += ['## '+label,'','| 판정 | 정답 | 과분할 | 누락 | 보류 | 전체 정답률 |','|---|---:|---:|---:|---:|---:|']
        for key,model in zip(['rule','cnn','qwen','hypothetical'],['문자 규칙','CNN','Qwen + 보조 판정','두 모델 일치 시 채택 가정']):
            m=s[key]
            lines.append(f"| {model} | {m['correct']} | {m['over']} | {m['miss']} | {m['hold']} | {100*m['accuracy']:.1f}% |")
        lines+=['',f"규칙과 CNN을 대조하면 {s['cnnOnlyReview']}곳을 표시하고 오류 {s['cnnSilent']}곳을 놓쳤다. VLM 연결 후에는 {s['reviewCount']}곳을 표시하고 {s['silent']}곳을 놓쳤다.",
          f"쪽 범위와 유형 동시 일치는 규칙 {s['exact']}건, 사용자가 CNN 분할안을 선택하면 {s['cnnExact']}건이다. 미분류도 정답 범주에 포함했다.",
          f"쌍당 중앙값은 브라우저 CNN {s['cnnMedianMs']:.1f} ms, CPU Qwen {s['vlmMedianMs']/1000:.1f}초였다. 가중치 다운로드와 초기화 제외. 두 CPU 작업이 일부 겹쳤고 스레드 수가 달라 속도 우열의 근거로 쓰지 않는다.",
          f"동일 화소 기준 브라우저 ONNX와 PyTorch 점수의 최대 절대 차이 {s['maxError']:.8f}. 0.5 기준 판정은 전부 같았다.",'',
          '| 오른쪽 쪽 번호 | 정답 | 규칙 | CNN 분할 점수 | Qwen | 확인 표시 |','|---:|---|---|---:|---|---|']
        def text(v):return {0:'연결',1:'분할',None:'보류'}[v]
        for y,p,w in zip(s['truth'],s['rows'],s['review']):
            lines.append(f"| {p['right']} | {text(y)} | {text(p['rule'])} | {p['cnn']:.4f} | {text(p['vlm']['decision'])} | {'예' if w else '아니요'} |")
        lines.append('')
    lines+=['## 해석 및 한계','',
    '신규 묶음에서 정답 구간을 주면 두 재무제표의 유형과 자산총계를 모두 맞혔다. 지원 범위 밖 약정서와 위임장 중 위임장을 거래내역서로 오인했다. 사용자가 CNN 분할안을 적용한 경우 위임장과 고려저축은행 재무제표 사이의 경계를 놓쳐 아주IB투자 자산총계만 추출했다. 이 분류와 금액 추출은 텍스트 규칙을 쓴다. 모두 PDF 텍스트가 있는 서식으로 스캔 OCR 정확도는 측정하지 않았다.',
    'Qwen은 상단 17%에 해당하는 이미지와 각 32자까지의 제목을 본다. 순서를 바꾼 두 질문에 120단계 어댑터를 적용하고 응답이 불일치하면 121단계 보조 판정 기준을 사용한다. CPU에서 BF16 저장과 FP32 선형 연산을 사용했다. 실험 중 규칙과 가중치는 고정했다. PyTorch와 ONNX의 점수 차이가 최초 진단 한도 0.00001을 넘어 수치 차이와 0.5 기준 판정 일치 여부를 분리했다. 현재 시험 한도는 0.0001이다.',
    '검수 예산이나 자동 등록 기준을 충족했다는 의미는 없다. 소표본의 같은 문서 안에 인접한 경계가 있으므로 일반화 향상으로 단정하지 않는다. 실제 UI는 적용 전에 확인을 받고 경계를 바꾼다. Kaggle GPU는 미측정이다.']
    LOCK.with_name('report.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':generate()
