"""Stage 40 · matching input/output contract for eager and CPU ONNX models."""
from pathlib import Path
from hashlib import sha256
from time import perf_counter
from copy import deepcopy
import json,inspect
import numpy as np
import torch,onnx,onnxruntime as ort
from onnxruntime.quantization import quantize_static,CalibrationDataReader,QuantType,QuantFormat
from credit27.compare import collapse
from credit29.train import transform
from train39 import train,digest,pack,Digits,SEED,EPOCHS
from stage36 import c
from vit40 import StripViT,make_optimizer

class Runner:
    def __init__(self,net):
        self.net=net
        self.eager=isinstance(net,torch.nn.Module)
    @torch.inference_mode()
    def forward(self,x):
        return self.net(torch.from_numpy(x)).numpy() if self.eager else self.net.run(['logits'],{'ink':x})[0]
    def read(self,image):
        x=transform(image,'original')[None,None]
        t=perf_counter()
        z=self.forward(x)[0]
        elapsed=perf_counter()-t
        logits=torch.from_numpy(z)
        score,idx=logits.softmax(-1).max(-1)
        text,conf=collapse(idx.tolist(),score.tolist())
        return text,conf,logits,elapsed*1000

def finetune_vit(rows,optimizer=make_optimizer,step=None):
    f=Path(__file__).with_name('strip.pt')
    meta=json.loads(f.with_name('pretrain40.json').read_text())
    c.require(sha256(f.read_bytes()).hexdigest()==meta['sha'],'ViT 초기값 검사 실패')
    net=StripViT()
    net.load_state_dict(torch.load(f,map_location='cpu',weights_only=True))
    before=digest(net)
    torch.manual_seed(SEED)
    loader=torch.utils.data.DataLoader(Digits(rows),batch_size=32,shuffle=True,collate_fn=pack,
                            generator=torch.Generator().manual_seed(SEED),num_workers=0)
    opt=optimizer(net)
    lr=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=len(loader)*EPOCHS,eta_min=1e-5)
    ctc=torch.nn.CTCLoss(blank=0)
    net.train()
    history=[]
    t=perf_counter()
    for epoch in range(EPOCHS):
        total=0.
        for x,y,l in loader:
            if step is not None:
                loss=step(net,x,y,l,opt,ctc)
            else:
                opt.zero_grad(set_to_none=True)
                z=net(x)
                loss=ctc(z.log_softmax(-1).transpose(0,1),y,torch.full_like(l,z.size(1)),l)
                c.require(bool(torch.isfinite(loss)),'ViT CTC 비정상')
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(),3.,error_if_nonfinite=True)
                opt.step()
            lr.step()
            total+=float(loss.detach())*len(x)
        history.append(total/len(rows))
        print('ViT',epoch+1,'/',EPOCHS,'CTC',round(history[-1],5),flush=True)
    net.eval()
    after=digest(net)
    c.require(before!=after,'ViT 학습 가중치 변경 없음')
    return net,dict(source=before,trained=after,ctc=history,steps=EPOCHS*len(loader),seconds=perf_counter()-t)

class Calibration(CalibrationDataReader):
    def __init__(self,images):
        self.images=iter(images)
    def get_next(self):
        x=next(self.images,None)
        return None if x is None else {'ink':x[None,None]}

def session(path):
    op=ort.SessionOptions()
    op.intra_op_num_threads=op.inter_op_num_threads=1
    return ort.InferenceSession(str(path),sess_options=op,providers=['CPUExecutionProvider'])

def compress_gru(model):
    # The native GRU kernel still uses FP32, only the W/R tensors are stored in int8.
    graph=model.graph
    params={t.name:t for t in graph.initializer}
    replacements={}
    for n in graph.node:
        if n.op_type!='GRU':continue
        for name in n.input[1:3]:
            if name not in params or name in replacements:continue
            original=params[name]
            w=onnx.numpy_helper.to_array(original)
            scale=np.array(max(float(abs(w).max())/127.,1e-10),np.float32)
            values=(np.rint(w/scale).clip(-127,127).astype(np.int8),scale,np.array(0,np.int8))
            names=[name+'_'+suffix for suffix in ('stored','scale','zero')]
            graph.initializer.remove(original)
            for v,key in zip(values,names):graph.initializer.append(onnx.numpy_helper.from_array(v,key))
            replacements[name]=onnx.helper.make_node('DequantizeLinear',names,[name],name=name+'_unpack')
    for node in replacements.values():graph.node.insert(0,node)
    return len(replacements)

def export(net,images,folder):
    fp=folder/'ocr-fp32.onnx'
    q=folder/'ocr-mixed-int8.onnx'
    dummy=torch.from_numpy(images[0])[None,None]
    kwargs={'dynamo':False} if 'dynamo' in inspect.signature(torch.onnx.export).parameters else {}
    torch.onnx.export(net.eval(),dummy,str(fp),opset_version=17,input_names=['ink'],output_names=['logits'],**kwargs)
    onnx.checker.check_model(str(fp))
    quantize_static(str(fp),str(q),Calibration(images[:128]),quant_format=QuantFormat.QDQ,
        activation_type=QuantType.QInt8,weight_type=QuantType.QInt8,per_channel=True,
        op_types_to_quantize=['Conv','MatMul','Gemm'])
    graph=onnx.load(str(q))
    count=compress_gru(graph)
    meta=dict(gru_int8_storage=count,qdq=sum(n.op_type=='QuantizeLinear' for n in graph.graph.node),
              int8_tensors=sum(t.data_type==onnx.TensorProto.INT8 for t in graph.graph.initializer),cal_n=min(len(images),128))
    c.require(meta['qdq']>0 and meta['int8_tensors']>0,'INT8 누락')
    onnx.checker.check_model(graph)
    onnx.save(graph,str(q))
    return session(fp),session(q),meta

def prepare(base,rows,folder,expected=None,trainer=train,step=None):
    torch.set_num_threads(1)
    folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    reader,log=trainer(base,rows)
    checks=dict(hash_match=(log['trained']==expected) if expected else None)
    print('39 가중치 지문 일치',checks['hash_match'],flush=True)
    pt=folder/'ocr.pt'
    torch.save(reader.net.state_dict(),pt)
    reload=deepcopy(base.net)
    reload.load_state_dict(torch.load(pt,map_location='cpu',weights_only=True))
    reload.eval()
    c.require(digest(reload)==log['trained'],'저장 모델 재로딩 불일치')
    vit,vitlog=finetune_vit(rows,step=step)
    vitpath=folder/'vit.pt'
    torch.save(vit.state_dict(),vitpath)
    vit.load_state_dict(torch.load(vitpath,map_location='cpu',weights_only=True))
    c.require(digest(vit)==vitlog['trained'],'ViT 재로딩 실패')
    images=[x for x,_ in rows]
    fp,q,meta=export(reload,images,folder)
    nets=dict(cnn=Runner(reload),fp32=Runner(fp),int8=Runner(q),vit=Runner(vit))
    stats={}
    for k,path in zip(nets,[pt,folder/'ocr-fp32.onnx',folder/'ocr-mixed-int8.onnx',vitpath]):
        stats[k]=dict(bytes=path.stat().st_size,sha256=sha256(path.read_bytes()).hexdigest())
    model_ms={k:[] for k in nets}
    maxerr={'fp32':0.,'int8':0.}
    for i in range(105):
        x=images[i%len(images)][None,None]
        names=list(nets)
        outputs={}
        for k in names[i%4:]+names[:i%4]:
            start=perf_counter()
            z=nets[k].forward(x)
            elapsed=(perf_counter()-start)*1000
            c.require(z.shape==(1,40,11) and bool(np.isfinite(z).all()),'모델 출력 손상')
            outputs[k]=z
            if i>=5:model_ms[k].append(elapsed)
        for k in maxerr:
            maxerr[k]=max(maxerr[k],float(abs(outputs[k]-outputs['cnn']).max()))
    c.require(maxerr['fp32']<.001,'ONNX FP32 로짓 불일치')
    for k,t in model_ms.items():
        stats[k].update(model_p50=float(np.median(t)),model_p95=float(np.percentile(t,95)))
    return nets,dict(checks=checks,train=log,vit=vitlog,files=stats,quantization=meta,
                     model_runs=100,warmup=5,max_abs_logits=maxerr)
