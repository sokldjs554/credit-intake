"""Local proposal with no writes, for text-bearing Korean contracts and product manuals."""
import argparse,json
import fitz
from .revision import evidence,revised
from stage46.propose import ranges

def review(path):
    with fitz.open(path) as doc:
        if not doc.is_pdf or not 1<=len(doc)<=20 or doc.needs_pass:
            raise ValueError('Expected a trusted unencrypted PDF of 1-20 pages')
        bits=revised([evidence(p) for p in doc])
    return {'status':'review','registration':False,
            'reason':'insufficient_text' if bits is None else 'verify_ranges',
            'proposed_ranges':None if bits is None else ranges(bits)}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('pdf')
    print(json.dumps(review(p.parse_args().pdf)))
