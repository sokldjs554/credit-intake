"""Validate a direct student export against the previous two-image forward pass."""
from pathlib import Path
from hashlib import sha256
import json,runpy,platform,zipfile,statistics,time,math
import torch
import torchvision
import numpy as np
import onnx
import onnxruntime as ort


def verify_packet(user,encoder,head,fuse,pages,hints,out):
    model=user['PacketBoundary'](encoder,head,fuse).eval()
    predict=user['ort_logits']
    checks=[]
    def check(label,condition):
        if not condition:
            raise AssertionError(label+' 실패 · 셀 2를 수정한 뒤 2, 3을 다시 실행하세요.')
        checks.append(label)
        print("통과 ·",label,flush=True)

    def reference(x,h):
        return head(fuse(encoder(x[:-1]),encoder(x[1:]),h,'hybrid')).squeeze(-1)

    with torch.no_grad():
        seen=[]
        hook=encoder.register_forward_pre_hook(lambda module,inputs:seen.append(len(inputs[0])))
        try:
            y=model(pages[:5],hints[:4])
        finally:
            hook.remove()
        check("페이지당 한 번만 인코딩",seen==[5])
        check("기존 구현과 경계 순서",y.shape==(4,) and torch.allclose(y,reference(pages[:5],hints[:4]),atol=1e-4,rtol=1e-4))
        check("2쪽일 때 로짓 하나",model(pages[:2],hints[:1]).shape==(1,))

    print("ONNX 변환 중",flush=True)
    temp=out.with_suffix('.pending.onnx')
    temp.unlink(missing_ok=True)
    user['export_onnx'](model,pages[:5],hints[:4],temp)
    onnx.checker.check_model(str(temp))
    graph=onnx.load(str(temp),load_external_data=False)
    check("ONNX 그래프 및 opset",any(i.domain=='' and i.version==17 for i in graph.opset_import) and
          all(i.data_location!=onnx.TensorProto.EXTERNAL for i in graph.graph.initializer))
    del graph
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=2
    opts.inter_op_num_threads=1
    session=ort.InferenceSession(str(temp),sess_options=opts,providers=['CPUExecutionProvider'])
    tensors=list(session.get_inputs())+list(session.get_outputs())
    check("입출력 이름과 동적 축",[(v.name,v.shape[0],v.type) for v in tensors]==
          [('pages','P','tensor(float)'),('hints','B','tensor(float)'),('logits','B','tensor(float)')])
    def rejects(p,h):
        try:predict(None,p,h)
        except ValueError:return True
        return False
    px=pages.numpy()
    hx=hints.numpy()
    check("페이지 수와 단서 수 검증",all(rejects(p,h) for p,h in [(px[:0],hx[:0]),(px[:3],hx[:1]),
          (px[:3],hx[:2,:4]),(np.concatenate([px,px[:1]]),np.concatenate([hx,hx[:1]]))]))
    empty=predict(None,px[:1],hx[:0])
    check("한 쪽은 추론 생략",empty.shape==(0,) and empty.dtype==np.float32)
    outputs=[]
    with torch.inference_mode():
        for n in (2,5,13,20):
            x,h=pages[:n],hints[:n-1]
            prior=reference(x,h).numpy()
            pt=model(x,h).numpy()
            exported=predict(session,px[:n],hx[:n-1])
            assert exported.shape==pt.shape==prior.shape==(n-1,) and exported.dtype==np.float32
            assert np.allclose(pt,prior,atol=1e-4,rtol=1e-4)
            outputs.append(dict(pages=n,torch=pt.tolist(),onnx=exported.tolist(),original=prior.tolist(),
                max_error=float(np.abs(exported-pt).max()),flips=int(((exported>=0)!=(prior>=0)).sum())))
        check("2·5·13·20쪽 FP32 오차",all(r['max_error']<=1e-4 for r in outputs))
        check("경계 판정 일치",sum(r['flips'] for r in outputs)==0)
        zero=np.zeros_like(hx[:4])
        test=predict(session,px[:5],zero)
        check("OCR 단서 변경 반영",np.allclose(test,model(pages[:5],torch.from_numpy(zero)).numpy(),atol=1e-4) and
              not np.allclose(test,outputs[1]['onnx']))
        print("5쪽 입력 CPU 시간 측정 중 · 준비 3회, 본 측정 30회씩",flush=True)
        timings={'torch':[],'onnx':[]}
        calls={'torch':lambda:model(pages[:5],hints[:4]),'onnx':lambda:predict(session,px[:5],hx[:4])}
        for i in range(33):
            for key in (['torch','onnx'] if i%2==0 else ['onnx','torch']):
                start=time.perf_counter_ns()
                calls[key]()
                elapsed=(time.perf_counter_ns()-start)/1e6
                if i>=3:timings[key].append(elapsed)
    stats={key:dict(raw_ms=ts,median_ms=statistics.median(ts),p95_ms=sorted(ts)[math.ceil(.95*len(ts))-1])
           for key,ts in timings.items()}
    temp.replace(out)
    print(f"검사 {len(checks)}/10 통과")
    for key,row in stats.items():
        print(key,"모델 단독 중앙값",round(row['median_ms'],2),"ms · p95",round(row['p95_ms'],2),"ms")
    return dict(tests=checks,outputs=outputs,onnx_bytes=out.stat().st_size,onnx_sha256=sha256(out.read_bytes()).hexdigest(),
                latency=stats,timing_pages=5,warmups=3,threads=2)


def run_packet(root,api,packed,hashes):
    from IPython.display import FileLink,display
    src=root/'export_stage10.py'
    if not src.exists():raise FileNotFoundError('작성한 노트북에서 1번과 2번 셀을 실행하세요.')
    code=src.read_bytes()
    if any(line.lstrip().startswith(b'raise NotImplementedError') for line in code.splitlines()):
        print("셀 2의 세 곳을 작성하고 2번과 3번을 실행하세요.")
        return
    student=runpy.run_path(str(src))
    old=torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        encoder=torchvision.models.resnet18(weights=None)
        encoder.fc=torch.nn.Identity()
        encoder.load_state_dict(api['load_backbone'](root/'resnet18-f37072fd.pth'),strict=True)
        encoder.eval()
        head=torch.nn.Linear(2053,1)
        with torch.no_grad():
            head.weight.copy_(torch.tensor(packed['weight']))
            head.bias.copy_(torch.tensor(packed['bias']))
        ims=api['unpack'](packed['keys'],packed['payload'])
        t=torch.stack([api['page_tensor'](ims[k]) for k in packed['order']])
        x=(t-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
        h=api['batch_hints'](list(zip(packed['raw'],packed['raw'][1:])),api['footer_features'])
        record=verify_packet(student,encoder,head.eval(),api['fuse'],x,h,root/'packet-fp32.onnx')
    finally:torch.set_num_threads(old)
    digest=sha256(code).hexdigest()
    record.update(stage='export-v1',source_sha256=digest,inputs=hashes,python=platform.python_version(),torch=str(torch.__version__),
                  ort=ort.__version__,onnx_version=onnx.__version__,synthetic=True,seed=14,masked_training=False)
    dest=root/f'export-local-{digest[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('serving/export_packet.py',code)
        z.writestr('validation.json',json.dumps(record,ensure_ascii=False,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:assert z.testzip() is None and z.read('serving/export_packet.py')==code
    tmp.replace(dest)
    print('이번 실행에서 나온 파일',dest)
    display(FileLink(dest.name))
