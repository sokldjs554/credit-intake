"""GPU runner. Input payload is injected by stage87.notebook."""
import io,sys,platform,json,base64,hashlib,subprocess,tempfile,time
from pathlib import Path
import numpy as np
import torch

def unpack(payload):
    b=base64.b64decode(payload)
    assert hashlib.sha256(b).hexdigest()==digest
    return np.load(io.BytesIO(b),allow_pickle=False)

def pytorch(a,dev):
    d=json.loads(a['network'].tobytes())
    def tensor(v):return torch.tensor(v,device=dev)
    weights={k:tensor(v) for k,v in d['state'].items()}
    mu,scale=tensor(d['mean']),tensor(d['scale'])
    def infer(x):
        x=((x-mu)/scale).clamp(-4,4)
        for i in ('0','2','4'):
            x=torch.nn.functional.linear(x,weights[i+'.weight'],weights[i+'.bias'])
            if i!='4':x=x.relu()
        return x/d['temperature']
    return infer

def tensorrt():
    try:
        import tensorrt as trt
        if int(trt.__version__.split('.')[0])>=10:return trt
    except ImportError:pass
    folder=tempfile.mkdtemp()
    ver='10.13.3.9'
    subprocess.run([sys.executable,'-m','pip','install','--no-cache-dir','--target',folder,
        '--extra-index-url','https://pypi.nvidia.com','--no-deps',
        'tensorrt-cu12-bindings=='+ver,'tensorrt-cu12-libs=='+ver],check=True,timeout=720)
    sys.path.insert(0,folder)
    import tensorrt_libs
    import tensorrt_bindings as trt
    return trt

def engine(trt,blob,n,result):
    log=trt.Logger(trt.Logger.WARNING)
    builder=trt.Builder(log)
    net=builder.create_network(0)
    parser=trt.OnnxParser(net,log)
    if not parser.parse(blob):raise ValueError([str(parser.get_error(i)) for i in range(parser.num_errors)])
    conf=builder.create_builder_config()
    conf.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE,256<<20)
    conf.set_flag(trt.BuilderFlag.FP16)
    prof=builder.create_optimization_profile()
    prof.set_shape('x',(1,n),(32,n),(512,n))
    conf.add_optimization_profile(prof)
    plan=builder.build_serialized_network(net,conf)
    if plan is None:raise RuntimeError('TRT build failed')
    result['engine_bytes']=len(bytes(plan))
    runtime=trt.Runtime(log)
    eng=runtime.deserialize_cuda_engine(plan)
    ctx=eng.create_execution_context()
    def infer(x):
        y=torch.empty((len(x),1),device=x.device)
        if not (ctx.set_input_shape('x',tuple(x.shape)) and ctx.set_tensor_address('x',x.data_ptr())
                and ctx.set_tensor_address('logits',y.data_ptr())
                and ctx.execute_async_v3(torch.cuda.current_stream().cuda_stream)):
            raise RuntimeError('TRT inference failed')
        return y
    return infer,(log,runtime,eng,ctx)

def profile(call,x,a):
    out={}
    for n in [1,32]:
        torch.cuda.reset_peak_memory_stats()
        z=call(x).cpu().numpy()
        if not np.isfinite(z).all() or z.shape!=a['y'].shape:raise ValueError('output')
        v=x[:n]
        for _ in range(50):call(v)
        torch.cuda.synchronize()
        ns=[]
        for _ in range(500):
            t=time.perf_counter_ns()
            call(v)
            torch.cuda.synchronize()
            ns.append(time.perf_counter_ns()-t)
        pred=torch.cat([call(q)for q in x.split(n)]).cpu().numpy()
        if not np.isfinite(pred).all():raise ValueError('nonfinite')
        out[str(n)]=dict(p50_us=float(np.median(ns)/1000),p95_us=float(np.percentile(ns,95)/1000),
            correct=int(((pred>=0)==a['y']).sum()),flips=int(((pred>=0)!=(a['ref']>=0)).sum()),
            max_diff=float(abs(pred-a['ref']).max()),torch_peak_bytes=torch.cuda.max_memory_allocated(),
            device_free_bytes=torch.cuda.mem_get_info()[0],ns=ns)
        print(n,out[str(n)]['correct'],out[str(n)]['p50_us'])
    return out

@torch.inference_mode()
def main():
    a=unpack(payload)
    if not torch.cuda.is_available():raise RuntimeError('Kaggle Settings에서 GPU T4를 켜세요.')
    torch.cuda.set_device(0)
    torch.backends.cuda.matmul.allow_tf32=False
    x=torch.from_numpy(a['x']).cuda()
    dest=Path('/kaggle/working/gpu87-result.json')
    result=dict(stage=87,sha256=digest,python=platform.python_version(),torch=torch.__version__,
                cuda=torch.version.cuda,device=torch.cuda.get_device_name(),n=len(x))
    result['torch_fp32']=profile(pytorch(a,x.device),x,a)
    dest.write_text(json.dumps(result))
    try:
        trt=tensorrt()
        result['tensorrt']=trt.__version__
        call,keep=engine(trt,a['onnx'].tobytes(),x.shape[1],result)
        result['trt_fp16_allowed']=profile(call,x,a)
    except Exception as e:
        result['trt_error']=type(e).__name__
        print('TensorRT 미완료',e)
    dest.write_text(json.dumps(result))
    print(dest, list(result))
