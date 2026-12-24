"""Dependency-free audit. No model inference."""
import json
from hashlib import sha256
from audit76 import R,build

def check():
    for rel,h in json.loads((R/'digests.json').read_bytes()).items():
        if sha256((R.parents[1]/rel).read_bytes()).hexdigest()!=h:
            raise ValueError('changed input '+rel)
    files=build()
    for name,text in files.items():
        if text.encode()!=(R/name).read_bytes():
            raise ValueError('report mismatch '+name)
    print('76단계 · 저장 판정 재채점 일치 · 실제 PDF 추론 미실행')
    print(files['summary.json'])

if __name__=='__main__':
    check()
