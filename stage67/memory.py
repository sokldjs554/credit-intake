"""Measure separate CPU process peaks on the same generated input shape."""
import resource,sys,json
from pathlib import Path
import numpy as np


def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def measure(folder,name):
    x=np.zeros((12,1,80,64),np.float32)
    t=np.zeros((11,296),np.float32)
    if name=='focus':
        import torch
        from stage67.export import One,load
        torch.set_num_threads(1)
        peak0=peak()
        net=One(load(folder)).eval()
        with torch.inference_mode():
            for _ in range(10):
                net(torch.from_numpy(x),torch.from_numpy(t))
    else:
        import onnxruntime as ort
        opt=ort.SessionOptions()
        opt.intra_op_num_threads=1
        peak0=peak()
        net=ort.InferenceSession(str(folder/('focus.onnx' if name=='fp32' else 'focus-int8.onnx')),
                                 opt,providers=['CPUExecutionProvider'])
        for _ in range(10):
            net.run(None,dict(images=x,pairs=t))
    return dict(name=name,before_kib=peak0,peak_kib=peak())


if __name__=='__main__':
    print(json.dumps(measure(Path(sys.argv[1]),sys.argv[2])))
