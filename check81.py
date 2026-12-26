"""Offline verification only. No downloads, no deep learning dependencies."""
import json
from hashlib import sha256
from audit81 import rows,R,reports
from audit81b import R as extra,reports as second
from audit81c import R as last,reports as third

def main():
    for root in (R,extra,last):
        for name,h in json.loads((root/'digests.json').read_bytes()).items():
            if sha256((R.parents[1]/name).read_bytes()).hexdigest()!=h:
                raise ValueError('modified input '+name)
        files=(reports if root==R else second if root==extra else third)(rows(root/'output.jsonl'),rows(root/'dev.jsonl'))
        for k,v in files.items():
            if v.encode()!=(root/(k+'.csv')).read_bytes():
                raise ValueError(k+' report has changed')
        print(root.name,files['total'])
    print('저장 결과 재검산 통과 · 원본 반복 일치 · 실제 PDF 추론은 별도 실행')

if __name__=='__main__':
    main()
