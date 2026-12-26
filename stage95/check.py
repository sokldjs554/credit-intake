"""Verify the released tables using the Python standard library only."""
from .score import R,score,votes,table
from hashlib import sha256
import json

def check():
    root=R.parents[1]
    for name,expected in json.loads((R.parent/'95/manifest.json').read_text()).items():
        if sha256((root/name).read_bytes()).hexdigest()!=expected:raise ValueError(name)
    out,rows,docs=score(R/'paired.jsonl')
    out['vlm']=votes(rows,R.parent/'93/vlm.jsonl')
    if json.loads((R/'result.json').read_text())!=out:raise ValueError('report')
    for name,contents in [('boundaries',rows),('documents',docs)]:
        if (R/(name+'.csv')).read_bytes()!=table(contents).encode('utf-8-sig'):raise ValueError(name)
    for k in ['all','latency','replay','vlm']:print(k,out[k])
    print('저장 결과 검산 완료. 원본 PDF 추론과 등록은 수행하지 않았습니다.')
if __name__=='__main__':check()
