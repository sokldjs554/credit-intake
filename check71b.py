"""Dependency-free re-score. Does not run OCR or the GRU."""
from hashlib import sha256
import json
from audit71b import R,build
from stage71b.queue import schedule,rows,table

def check():
    for path,digest in json.loads((R/'digests.json').read_bytes()).items():
        if sha256((R.parents[1]/path).read_bytes()).hexdigest()!=digest:
            raise ValueError('changed input: '+path)
    files=build()
    files['queue.csv']=table(schedule([r for r in rows(R/'output.jsonl') if r['group']=='jpeg'],18))
    for name,content in files.items():
        if content.encode('utf8')!=(R/name).read_bytes():
            raise ValueError('report mismatch: '+name)
    print('71B단계 저장 판정 재채점 일치 · PDF 추론 미실행')
    print(files['summary.json'])

if __name__=='__main__':
    check()
