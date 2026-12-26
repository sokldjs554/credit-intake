"""Offline audit of both validation rounds and development comparisons."""
from hashlib import sha256
from pathlib import Path
import json
from audit82 import measure,rows,R
from audit82b import reports,R as extra

def verify(folder,files,prefix=''):
    for k,content in files.items():
        if prefix and k not in ('total','cases','timing'):
            continue
        path=folder/(prefix+k+'.csv')
        if path.read_bytes()!=content.encode():
            raise ValueError('report mismatch: '+path.name)
    print(folder.name,prefix or 'test',files['total'],end='')

if __name__=='__main__':
    for name,value in json.loads((R/'digests.json').read_bytes()).items():
        p=R.parents[1]/name
        if sha256(p.read_bytes()).hexdigest()!=value:
            raise ValueError('unexpected input: '+name)
    from stage82.pressure import calculate
    for stage,folder in [('82',R),('82b',extra)]:
        if calculate(stage).encode()!=(folder/'pressure.csv').read_bytes():
            raise ValueError('packet stress mismatch')
    for stage in ('81b','81c'):
        verify(R,measure(stage,rows(R/f'dev-{stage}.jsonl')),stage+'-')
    verify(R,measure('82',rows(R/'output.jsonl')))
    verify(extra,reports(rows(extra/'dev.jsonl'),True),'dev-')
    verify(extra,reports(rows(extra/'output.jsonl'),False))
    print('저장된 판정과 순위 재검산 완료. PDF 추론은 별도로 실행합니다.')
