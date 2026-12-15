"""Run ONLY the packet FP32 boundary graph on NVIDIA. CUDA copies excluded."""
from pathlib import Path
import argparse
import ctypes as C
import hashlib
import json
import statistics
import subprocess
import time
import numpy as np

HASH = '2814308790b77434f2fac0c347506314be95696e8d2897863c8249999a5c51a6'


def inputs(root):
    graph = (root/'packet11-fp32.onnx').read_bytes()
    if hashlib.sha256(graph).hexdigest()!=HASH:
        raise ValueError('wrong FP32 graph')
    cases = {}
    for key, n in [('H07',13), ('H02',15), ('H06',13)]:
        with np.load(root/(key+'.npz'),allow_pickle=False) as z:
            feed = {k:np.ascontiguousarray(z[k]) for k in ['pages','hints','ref']}
        for k,shape in [('pages',(n,3,224,224)),('hints',(n-1,5)),('ref',(n-1,))]:
            a=feed[k]
            if a.shape!=shape or a.dtype!=np.float32 or not np.isfinite(a).all():
                raise ValueError((key,k))
        cases[key]=feed
    return graph,cases


def prepare(root,cache,save):
    from tools.check_quant import cpu_session
    save.mkdir(parents=True,exist_ok=True)
    dest = save/'packet11-fp32.onnx'
    dest.write_bytes((cache/dest.name).read_bytes())
    if hashlib.sha256(dest.read_bytes()).hexdigest()!=HASH:
        raise ValueError('unknown export')
    ort = cpu_session(dest)
    for k in ('H07','H02','H06'):
        with np.load(root/(k+'.npz'),allow_pickle=False) as data:
            feed = {name:data[name] for name in ('pages','hints')}
        np.savez_compressed(save/(k+'.npz'),**feed,ref=ort.run(['logits'],feed)[0])
    inputs(save)


def check(status):
    if status:
        raise RuntimeError('CUDA error '+str(status))


def run(root,out):
    graph,cases = inputs(root)
    import tensorrt as trt
    cuda = C.CDLL('libcudart.so.12')
    check(cuda.cudaSetDevice(0))
    info = subprocess.check_output(['nvidia-smi','--query-gpu=name,driver_version,memory.total',
                                     '--format=csv,noheader'],text=True).splitlines()
    logger=trt.Logger(trt.Logger.WARNING)
    builder=trt.Builder(logger)
    network=builder.create_network(0)
    parser=trt.OnnxParser(network,logger)
    if not parser.parse(graph):
        raise RuntimeError([str(parser.get_error(i)) for i in range(parser.num_errors)])
    config=builder.create_builder_config()
    config.clear_flag(trt.BuilderFlag.TF32)
    config.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE,1<<30)
    profile=builder.create_optimization_profile()
    for name in ('pages','hints'):
        shapes=[cases[k][name].shape for k in ('H07','H07','H02')]
        profile.set_shape(name,*shapes)
    config.add_optimization_profile(profile)
    start=time.perf_counter()
    plan=builder.build_serialized_network(network,config)
    if plan is None:
        raise RuntimeError('TensorRT build failed')
    result=dict(gpus=info,device=0,tensorrt=trt.__version__,sha256=HASH,precision='FP32 TF32 off',
                build_s=time.perf_counter()-start,engine_bytes=plan.nbytes,rows=[],complete=False)
    runtime=trt.Runtime(logger)
    engine=runtime.deserialize_cuda_engine(plan)
    ctx=engine.create_execution_context()
    stream=C.c_void_p()
    check(cuda.cudaStreamCreate(C.byref(stream)))
    try:
        for key,data in cases.items():
            buffers={}
            try:
                for name in ('pages','hints','logits'):
                    arr=data[name] if name!='logits' else np.empty_like(data['ref'])
                    if name!='logits':
                        if not ctx.set_input_shape(name,arr.shape):
                            raise ValueError('bad shape')
                    if tuple(ctx.get_tensor_shape(name))!=arr.shape or engine.get_tensor_dtype(name)!=trt.float32:
                        raise ValueError(name)
                    ptr=C.c_void_p()
                    check(cuda.cudaMalloc(C.byref(ptr),C.c_size_t(arr.nbytes)))
                    buffers[name]=ptr
                    if not ctx.set_tensor_address(name,ptr.value):
                        raise RuntimeError('address')
                    if name!='logits':
                        check(cuda.cudaMemcpy(ptr,C.c_void_p(arr.ctypes.data),C.c_size_t(arr.nbytes),1))
                check(cuda.cudaDeviceSynchronize())
                times=[]
                flips=0
                delta=0.
                for i in range(13):
                    start=time.perf_counter()
                    if not ctx.execute_async_v3(stream.value):
                        raise RuntimeError('execution')
                    check(cuda.cudaStreamSynchronize(stream))
                    elapsed=(time.perf_counter()-start)*1000
                    check(cuda.cudaMemcpy(C.c_void_p(arr.ctypes.data),buffers['logits'],C.c_size_t(arr.nbytes),2))
                    if not np.isfinite(arr).all():
                        raise ValueError('nonfinite')
                    delta=max(delta,float(np.max(np.abs(arr-data['ref']))))
                    flips=max(flips,int(np.sum((arr>=0)!=(data['ref']>=0))))
                    if i>=3:
                        times.append(elapsed)
                result['rows'].append(dict(case=key,ms=times,median_ms=statistics.median(times),
                                           max_delta=delta,max_flips=flips,logits=arr.tolist(),ref=data['ref'].tolist()))
            finally:
                for ptr in buffers.values():
                    check(cuda.cudaFree(ptr))
    finally:
        check(cuda.cudaStreamDestroy(stream))
    result['complete']=True
    result['same_decisions']=all(r['max_flips']==0 for r in result['rows'])
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(out,[(r['case'],r['median_ms'],r['max_flips']) for r in result['rows']])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--prepare',type=Path)
    p.add_argument('--check',action='store_true')
    p.add_argument('--out',type=Path,default=Path('trt-boundary.json'))
    args=p.parse_args()
    if args.prepare:
        prepare(args.folder,args.prepare,args.out)
    elif args.check:
        print('Checked input only',list(inputs(args.folder)[1]))
    else:
        run(args.folder,args.out)
