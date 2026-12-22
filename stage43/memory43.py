"""One fresh process per backend. No image, label or user path in stdout."""
from pathlib import Path
import sys, json, hashlib, os
import numpy as np


def memory():
    if os.name=='nt':
        import ctypes as ct
        from ctypes import wintypes as w
        class Counters(ct.Structure):
            _fields_=[('cb',w.DWORD),('faults',w.DWORD),('peak',ct.c_size_t),
                      ('rss',ct.c_size_t),('other',ct.c_size_t*6)]
        h=ct.WinDLL('kernel32').GetCurrentProcess
        h.restype=w.HANDLE
        info=ct.WinDLL('psapi').GetProcessMemoryInfo
        info.argtypes=[w.HANDLE,ct.POINTER(Counters),w.DWORD]
        info.restype=w.BOOL
        v=Counters()
        v.cb=ct.sizeof(v)
        if not info(h(),ct.byref(v),v.cb):
            raise OSError('GetProcessMemoryInfo')
        return dict(rss=v.rss/2**20,peak=v.peak/2**20)
    lines=Path('/proc/self/status').read_text().splitlines()
    return {name:int(next(s.split()[1] for s in lines if s.startswith(tag)))/1024
            for name,tag in [('peak','VmHWM:'),('rss','VmRSS:')]}


def measure(path,digest):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError('memory model identity')
    if path.suffix=='.pt':
        import torch
        from credit27.digits import AmountNet
        torch.set_num_threads(1)
        before=memory()
        net=AmountNet().eval()
        net.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
        @torch.inference_mode()
        def forward(x):
            return net(torch.from_numpy(x)).numpy()
    else:
        import onnxruntime as ort
        before=memory()
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=opts.inter_op_num_threads=1
        session=ort.InferenceSession(str(path),opts,providers=['CPUExecutionProvider'])
        def forward(x):
            return session.run(['logits'],{'ink':x})[0]
    rng=np.random.default_rng(4301)
    for _ in range(32):
        z=forward(rng.random((1,1,32,160),dtype=np.float32))
        if z.shape!=(1,40,11) or not np.isfinite(z).all():
            raise ValueError('invalid output')
    after=memory()
    return dict(before=before,after=after,rss_delta=after['rss']-before['rss'])


if __name__=='__main__':
    print(json.dumps(measure(Path(sys.argv[1]),sys.argv[2])))
