"""Offline re-score without torch, cv2, PDFs or OCR."""
from hashlib import sha256
import json
import audit72,audit72b

def check():
    for module in (audit72,audit72b):
        root=module.R
        for path,digest in json.loads((root/'digests.json').read_bytes()).items():
            if sha256((root.parents[1]/path).read_bytes()).hexdigest()!=digest:
                raise ValueError('changed input: '+path)
        files=module.build()
        for name,content in files.items():
            if content.encode('utf8')!=(root/name).read_bytes():
                raise ValueError('report mismatch: '+name)
        print(root.name,'저장 판정 재채점 일치 · PDF 추론 미실행')
        print(files['summary.json'])

if __name__=='__main__':
    check()
