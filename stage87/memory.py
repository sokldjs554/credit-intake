"""Linux process peak includes the Python runtime and libraries. Not allocated tensor bytes."""
import json,sys,subprocess
from pathlib import Path

def worker(name):
    import resource
    import numpy as np
    import onnxruntime as ort
    opts=ort.SessionOptions()
    opts.inter_op_num_threads=opts.intra_op_num_threads=1
    def peak():return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    x=np.ones((32,135),np.float32)
    before=peak()
    model=Path(__file__).resolve().parents[1]/'records/87'/name
    session=ort.InferenceSession(str(model),opts,providers=['CPUExecutionProvider'])
    for _ in range(100):session.run(None,{'x':x})
    return dict(before_kib=before,peak_kib=peak())
if __name__=='__main__':
    if sys.platform!='linux':raise SystemExit('Linux required')
    if len(sys.argv)>1:print(json.dumps(worker(sys.argv[1])))
    else:
        results={k:[] for k in ['boundary.onnx','boundary-int8.onnx']}
        for i in range(5):
            for k in list(results)[::1 if i%2==0 else -1]:
                results[k].append(json.loads(subprocess.check_output([sys.executable,'-B','-m','stage87.memory',k])))
        print(json.dumps(results,indent=2))
