"""CPU inference for the boundary head only. Same development matrix for all engines."""
import json,sys,time,hashlib
from pathlib import Path
import torch,numpy as np,onnx,onnxruntime as ort
from onnxruntime.quantization import quantize_dynamic,QuantType
from stage84.train import load,matrices
from stage84.data import R

def measure(call,x):
    for _ in range(32):call(x)
    samples=[]
    for _ in range(500):
        t=time.perf_counter_ns()
        call(x)
        samples.append(time.perf_counter_ns()-t)
    return dict(p50_us=np.median(samples)/1e3,p95_us=np.percentile(samples,95)/1e3,ns=samples)

def session(path):
    opt=ort.SessionOptions()
    opt.inter_op_num_threads=opt.intra_op_num_threads=1
    sess=ort.InferenceSession(str(path),opt,providers=['CPUExecutionProvider'])
    return lambda a:sess.run(None,{'x':a})[0]

@torch.inference_mode()
def run(out):
    out.mkdir(exist_ok=True,parents=True)
    torch.set_num_threads(1)
    x,y,_=matrices()[1][-1]
    m=load()
    f=out/'boundary.onnx';q=out/'boundary-int8.onnx'
    torch.onnx.export(m,x[:2],str(f),input_names=['x'],output_names=['logits'],opset_version=17,
                      dynamic_axes={'x':{0:'N'},'logits':{0:'N'}},dynamo=False)
    quantize_dynamic(str(f),str(q),weight_type=QuantType.QInt8,per_channel=True)
    for path in (f,q):onnx.checker.check_model(str(path))
    nodes=sum(n.op_type=='MatMulInteger' for n in onnx.load(str(q)).graph.node)
    assert nodes==3
    res=dict(torch=torch.__version__,ort=ort.__version__,onnx=onnx.__version__,integer_layers=nodes,
             n=len(x),threads=1,results={})
    ref=m(x).numpy()
    for name,a,call,file in [('torch',x,m,None),('fp32',x.numpy(),session(f),f),('int8',x.numpy(),session(q),q)]:
        outp=np.asarray(call(a))
        if name=='fp32':np.testing.assert_allclose(outp,ref,atol=1e-5,rtol=1e-5)
        item=dict(bytes=file.stat().st_size if file else None,
                  sha256=hashlib.sha256(file.read_bytes()).hexdigest() if file else None,
                  correct=int(((outp>=0)==y.numpy()).sum()),flips=int(((ref>=0)!=(outp>=0)).sum()),
                  max_diff=float(np.max(abs(outp-ref))))
        # Dynamic activation quantization can depend on the batch.
        for n in [1,32]:
            logits=np.concatenate([np.asarray(call(a[i:i+n])) for i in range(0,len(a),n)])
            item[str(n)]=dict(correct=int(((logits>=0)==y.numpy()).sum()),
                 flips=int(((ref>=0)!=(logits>=0)).sum()),**measure(call,a[:n]))
        print(name,item['bytes'],item['1']['correct'],item['1']['flips'],item['1']['p50_us'])
        res['results'][name]=item
    (out/'cpu.json').write_text(json.dumps(res)+'\n')
if __name__=='__main__':run(Path(sys.argv[1])if sys.argv[1:]else R/'87')
