"""Build a portable notebook with CPU/GPU parity checks and real trained weights."""
from pathlib import Path
import sys,json,base64,hashlib
import nbformat as nb


def build(folder,out):
    files={k:(folder/(k+'.pt')).read_bytes() for k in ['focus','order']}
    enc={k:base64.b64encode(data).decode() for k,data in files.items()}
    hashes={k:hashlib.sha256(data).hexdigest() for k,data in files.items()}
    page=Path('stage64/model.py').read_text().split('class Boundary(')[0]
    model=Path('stage65/model.py').read_text().split('class Sequence(')[1]
    single=Path('stage67/export.py').read_text().split('class One(')[1].split('def export(')[0]
    harness=Path('stage67/gpu.py').read_text()
    code=page+'\nclass Sequence('+model+'\nclass One('+single+'\n'+harness
    finish="""
class Ready(One):
    def __init__(self):
        super().__init__(Sequence())
    def load_state_dict(self,weights):
        return self.net.load_state_dict(weights)

result=benchmark(Ready,blobs,hashes)
dest=Path('/kaggle/working') if Path('/kaggle/working').exists() else Path.cwd()
file=dest/'gpu67-result.json'
file.write_text(json.dumps(result,indent=2))
print('저장 완료',file)
"""
    note=nb.v4.new_notebook(cells=[
      nb.v4.new_markdown_cell('# 67단계 · 모델 GPU 실측\nKaggle에서 GPU T4 한 장을 활성화하고 Run All을 누르세요. 인터넷과 데이터셋 연결은 필요 없습니다. 아래 셀에 공개 서식으로 학습한 두 모델의 가중치가 들어 있습니다.\n\n입력은 문서 3·8·14쪽과 모양이 같은 합성 텐서입니다. 실제 PDF 정확도와 OCR 시간은 측정하지 않습니다. 두 가중치를 모두 올린 상태에서 한 번 또는 두 번의 순차 추론을 워밍업 15회 후 100회씩 측정합니다. 출력 열은 쪽 수, 모델 수, 중앙값(ms), p95(ms), PyTorch 최대 할당 바이트입니다.'),
      nb.v4.new_code_cell(code),
      nb.v4.new_code_cell('import base64\nhashes='+repr(hashes)+'\nblobs={k:base64.b64decode(v) for k,v in '+repr(enc)+'.items()}'),
      nb.v4.new_code_cell(finish)])
    nb.validate(note)
    nb.write(note,out)


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
