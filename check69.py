"""Standard library only. Check all fixed inputs and recompute the stored audit."""
from hashlib import sha256
import json
from audit69 import R,build
from stage69.timing import summary

def check():
    for path,digest in json.loads((R/'digests.json').read_bytes()).items():
        if sha256((R.parents[1]/path).read_bytes()).hexdigest()!=digest:
            raise ValueError('changed input: '+path)
    files=build()
    files['shared.csv']=summary(R/'shared.jsonl')
    for name,content in files.items():
        if content.encode('utf8')!=(R/name).read_bytes():
            raise ValueError('report mismatch: '+name)
    print('69단계 저장 판정 재채점 일치 · 실제 PDF 추론 미실행')
    print(files['summary.json'])
if __name__=='__main__':
    check()
