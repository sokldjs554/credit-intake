"""CPU inference. Only local images and OCR feed the predictor."""
import argparse
import json
import re
from pathlib import Path
from time import perf_counter_ns
import torch
from stage64.data import read
from stage65.infer import signals, load
from stage65.model import inputs

# Distinguish a stand-alone heading from a reference to one in a sentence.
DOC=re.compile(r'신청서(?!류)|동의서|각서|확약서|확인서|서약서|현황서|자가진단|점검표|승낙서|위임장|청구서|관리카드|신고서|추천서|내역서|요청서|증명서|보고서|계획서|체크리스트|평가표|명단|이행서|승인서|약정서|계약서|제안서')
BODY=re.compile(r'작성요령|작성방법|구비서류|제출서류|유의사항|[2-9][.)]|제[2-9]조|현장사진|다음과같이')
INDEX=re.compile(r'^[^가-힣\d]{0,5}(?:붙임|서식|별첨|양식|별지|첨부)[^가-힣]{0,3}(?:제)?(?:호)?\d')
END=re.compile(r'귀하|귀중|서명|날인|직인|인감|대표자.{0,8}인\)')


def evidence(a,b):
    flags=signals(a,b)
    title=DOC.search(b[:55])
    old=DOC.search(a[:55])
    ref=bool(title and BODY.search(b[:title.start()]))
    same=bool(title and old and title.group()==old.group() and a[:10]==b[:10])
    flags.update(heading=bool(title and not ref and not same),
                 close=bool(END.search(a[-160:])),front='앞면' in b[:25],
                 plan=bool(re.search('사업계획서|운영계획서|제안서',b[:20])),
                 preview=bool(re.search('사업계획서|운영계획서|제안서|요약서',a[:65])),
                 ref=ref,strict_number=bool(INDEX.search(b[:22])),empty=len(b)<5)
    return flags


@torch.inference_mode()
def extract(pdf,model):
    t0=perf_counter_ns()
    if not pdf.startswith(b'%PDF-') or len(pdf)>25*1024**2:
        raise ValueError('invalid PDF')
    im,text,_,ocr=read(pdf)
    hints=[evidence(a,b) for a,b in zip(text,text[1:])]
    sparse=(len(text)>=8 and not any(h['number'] or h['strict_number'] for h in hints)
            and 4*sum(h['heading'] for h in hints)<=len(text))
    for h in hints:
        h['sparse']=sparse
    if hints:
        x,t=inputs(im,text)
        args=(x,t[None],torch.tensor([len(hints)]))
    t1=perf_counter_ns()
    logits=model(*args).tolist() if hints else []
    t2=perf_counter_ns()
    return dict(logits=logits,hints=hints,ocr=ocr),dict(read_ms=(t1-t0)/1e6,model_ms=(t2-t1)/1e6)


def setup(folder,policy_file):
    policy=json.loads(policy_file.read_bytes())
    model=load(folder,'uniform')[0]
    if policy['digest']!=json.loads((folder/'training.json').read_bytes())['variants']['uniform']['digest']:
        raise ValueError('model and policy mismatch')
    return model,policy


def run(pdf,bundle):
    from .policy import decide
    start=perf_counter_ns()
    row,timing=extract(pdf,bundle[0])
    row['outputs']=decide(row,bundle[1])
    timing['total_ms']=(perf_counter_ns()-start)/1e6
    return row,timing


if __name__=='__main__':
    from .plan import R
    from stage65.infer import report
    parser=argparse.ArgumentParser()
    parser.add_argument('pdf',type=Path)
    parser.add_argument('--model',type=Path,default=Path('local/models65'))
    parser.add_argument('--policy',type=Path,default=R/'policy.json')
    args=parser.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize')
    row,ms=run(args.pdf.read_bytes(),setup(args.model,args.policy))
    print(json.dumps(dict(**report(row),timing=ms),indent=2))
