"""Review-only PDF interface. No filenames, labels or source IDs enter the networks."""
from stage115.inspect_pdf import inspect as initial
from stage116.inspect_pdf import main
from stage116.visual import pages,predict,load
from . import sequence
from .policy import combine


def inspect(pdf,root,notice=None):
    row,base=initial(pdf,root,notice,with_trace=True)
    scores=predict(load(),pages(pdf))
    seq={(1,i):p for i,p in enumerate(sequence.predict(sequence.load(),row),2)}
    decisions=combine(base,{(1,i):q for i,q in enumerate(scores,2)},[row],seq)
    items=list(decisions.values())
    return dict(mode='sequence_single',automatic_registration=False,pages=len(items)+1,
                baseline_review=sum(x['before_flag'] for x in items),
                review=sum(x['flag'] for x in items),capacity=len(items)//5,
                overflow=sum(x['overflow'] for x in items),boundaries=items)


if __name__=='__main__':
    main(inspect)
