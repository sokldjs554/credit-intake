"""Linux process measurements including libraries, distinct from file sizes."""
import json
from pathlib import Path
from time import perf_counter_ns
from statistics import median
import numpy as np
from serving.digits41 import cpu_model, review_number


def status():
    fields = {}
    for line in Path('/proc/self/status').read_text().splitlines():
        name, _, value = line.partition(':')
        if name in ('VmRSS','VmHWM'):
            n, unit = value.split()
            if unit != 'kB':
                raise ValueError('memory units')
            fields[name] = int(n)/1024
    if len(fields)!=2:
        raise ValueError('missing memory fields')
    return fields


def main():
    with np.load('local41/fixture.npz') as data:
        x, y = data['gray'], data['old']
    report = dict(synthetic=True,units='MiB',before_ort=status())
    f = cpu_model('models/synthetic-digits.onnx',fixture=True)
    report['loaded']=status()
    samples=[]
    for i in range(105):
        k=i%len(x)
        start=perf_counter_ns()
        evidence=review_number(f,x[k],y[k])
        elapsed=perf_counter_ns()-start
        if evidence['status']!='agree':
            raise ValueError('agreement changed')
        if i>=5:
            samples.append(elapsed/1e6)
    report.update(after=status(),p50_ms=median(samples),ms=samples)
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
