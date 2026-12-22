"""Run a real, local NVIDIA Triton Python backend with the synthetic-only OCR."""
from pathlib import Path
import argparse,hashlib,time,json
import numpy as np
import onnxruntime as ort
from pytriton.client import ModelClient
from pytriton.triton import Triton,TritonConfig
from pytriton.model_config import ModelConfig,Tensor
from pytriton.decorators import batch
from tritonclient.http import InferenceServerClient
from importlib.metadata import version
ROOT=Path(__file__).resolve().parent

def run(port):
    conf=ort.SessionOptions()
    conf.intra_op_num_threads=conf.inter_op_num_threads=1
    model=ROOT/'synthetic.onnx'
    session=ort.InferenceSession(str(model),sess_options=conf,providers=['CPUExecutionProvider'])
    xs=np.load(ROOT/'synthetic.npz',allow_pickle=False)['ink'].astype(np.float32)/255
    @batch
    def infer(ink):
        return {'logits':session.run(['logits'],{'ink':ink})[0]}
    cfg=TritonConfig(http_address='127.0.0.1',http_port=port,allow_grpc=False,allow_metrics=False)
    with Triton(config=cfg) as app:
        app.bind(model_name='digits',infer_func=infer,
            inputs=[Tensor(name='ink',dtype=np.float32,shape=(1,32,160))],
            outputs=[Tensor(name='logits',dtype=np.float32,shape=(40,11))],
            config=ModelConfig(max_batch_size=1),strict=True)
        app.run()
        url='127.0.0.1:'+str(port)
        with ModelClient('http://'+url,'digits',init_timeout_s=90) as client:
            with InferenceServerClient(url) as mc:server=mc.get_server_metadata()['version']
            rows=[]
            for i in range(-5,36):
                x=xs[i%len(xs):i%len(xs)+1]
                results={}
                times={}
                for key in (('ort','http') if i%2 else ('http','ort')):
                    t=time.perf_counter()
                    results[key]=(session.run(['logits'],{'ink':x})[0] if key=='ort' else client.infer_batch(ink=x)['logits'])
                    times[key]=1000*(time.perf_counter()-t)
                a,b=results['ort'],results['http']
                if not np.isfinite(a).all() or a.shape!=(1,40,11):raise ValueError('invalid logits')
                np.testing.assert_allclose(a,b,atol=1e-5,rtol=1e-5,equal_nan=False)
                if i>=0:rows.append(dict(**times,delta=float(abs(a-b).max()),idx=i%len(xs)))
    return dict(server=server,pytriton=version('nvidia-pytriton'),ort=ort.__version__,synthetic=True,
        sha=hashlib.sha256(model.read_bytes()).hexdigest(),rows=rows,unique_crops=len(xs),warmups=5,
        backend='NVIDIA Triton Python + CPU ORT, loopback binary HTTP',atol=1e-5,
        ms={key:np.percentile([v[key] for v in rows],[50,95]).tolist() for key in ['ort','http']})
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--port',type=int,default=8934)
    cli.add_argument('--out',type=Path,default=Path('triton40.json'))
    args=cli.parse_args()
    report=run(args.port)
    args.out.write_text(json.dumps(report,indent=2))
    print('Triton server',report['server'],'paired calls',len(report['rows']),'p50/p95 ms',report['ms'])
