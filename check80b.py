"""Offline results check. No OCR or training here."""
from hashlib import sha256
import json
from audit80b import R,rows,reports

def main():
    for name,expected in json.loads((R/'digests.json').read_bytes()).items():
        if sha256((R.parents[1]/name).read_bytes()).hexdigest()!=expected:
            raise ValueError('file changed '+name)
    files=reports(rows(R/'output.jsonl'))
    for name,value in files.items():
        if (R/(name+'.csv')).read_bytes()!=value.encode():
            raise ValueError('changed report '+name)
    print('80단계 추가 검수 재채점 통과 · 원본 반복 일치 · 실제 추론 미실행')
    print(files['comparison'])

if __name__=='__main__':
    main()
