import io,json,hashlib,base64,sys
from pathlib import Path
import numpy as np
import torch
from stage84.train import load,matrices
from stage84.data import R

def make(folder):
    x,y,_=matrices()[1][-1]
    ref=load()(x).detach().numpy()
    stream=io.BytesIO()
    np.savez_compressed(stream,x=x.numpy(),y=y.numpy(),ref=ref,
        network=np.frombuffer((R/'84/network.json').read_bytes(),np.uint8),
        onnx=np.frombuffer((R/'87/boundary.onnx').read_bytes(),np.uint8))
    raw=stream.getvalue()
    sha=hashlib.sha256(raw).hexdigest()
    code=Path(__file__).with_name('gpu.py').read_text()
    code+='\ndigest='+repr(sha)+'\npayload='+repr(base64.b64encode(raw).decode())+'\n'
    ns={}
    exec(code,ns)
    a=ns['unpack'](ns['payload'])
    np.testing.assert_allclose(ns['pytorch'](a,'cpu')(x).numpy(),ref,atol=1e-6)
    def cell(s,i):return dict(id='runner'+str(i),cell_type='code',source=s.splitlines(True),metadata={},outputs=[],execution_count=None)
    doc=dict(nbformat=4,nbformat_minor=5,metadata={'kernelspec':dict(display_name='Python 3',language='python',name='python3')},
       cells=[dict(id='help87',cell_type='markdown',metadata={},source=['# 87단계 · 경계 분류기 GPU 실측\nKaggle T4 · Internet On · Run All. 별도 입력 없음. 개발용 경계 485개, OCR 시간 제외. 출력 파일 gpu87-result.json만 공유하세요.']),cell(code,1),cell('main()',2)])
    folder.mkdir(parents=True,exist_ok=True)
    (folder/'gpu87.ipynb').write_text(json.dumps(doc,ensure_ascii=False))
    print(sha)
if __name__=='__main__':make(Path(sys.argv[1]))
