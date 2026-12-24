"""Compare a separately recorded list of page counts with the exact PDF and prediction."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from stage71.review import review

def record(pdf,counts):
    if not pdf.startswith(b'%PDF-') or not counts or any(type(n)!=int or n<1 for n in counts) or sum(counts)>20:
        raise ValueError('expected positive document lengths within 20 pages')
    return dict(pdf=sha256(pdf).hexdigest(),lengths=counts)

def compare(pdf,entry,result):
    key=record(pdf,entry['lengths'])
    if entry!=key or key['pdf']!=result['pdf']:
        raise ValueError('different PDF')
    if sum(key['lengths'])!=result['new']['pages']:
        raise ValueError('wrong total pages')
    pending=review(pdf,result)
    starts=set()
    pos=1
    for n in key['lengths']:
        starts.add(pos)
        pos+=n
    mismatch=[]
    for e in result['new']['pairs']:
        j=e['right']
        expected=int(j in starts)
        if e['split']!=expected:
            mismatch.append(dict(right=j,entered=expected,proposed=e['split'],marked=e['review']))
    return dict(differences=mismatch,marked=pending['remaining'],
                needs_review=sorted(set(pending['remaining'])|{d['right'] for d in mismatch}),
                automatic_registration=False)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('pdf',type=Path)
    p.add_argument('record',type=Path)
    a=p.add_mutually_exclusive_group(required=True)
    a.add_argument('--lengths',type=int,nargs='+')
    a.add_argument('--result',type=Path)
    args=p.parse_args()
    data=args.pdf.read_bytes()
    if args.result:
        print(json.dumps(compare(data,json.loads(args.record.read_bytes()),
                                 json.loads(args.result.read_bytes())),indent=2))
    else:
        entry=record(data,args.lengths)
        with args.record.open('x',encoding='utf8') as f:
            json.dump(entry,f,indent=2)
