"""Additional safety gate after the byte-frozen stage 21 reader."""
from contextlib import closing
from hashlib import sha256
import numpy as np
import pypdfium2 as pdfium


def problems(docs):
    return ['numeric:'+row['id'] for doc in docs for row in doc['rows']
            if row.get('crosscheck',{}).get('status','agree')!='agree']


def apply(raw, result, reader):
    from serving.digits41 import review_number
    if sha256(raw).hexdigest()!=result['sha256']:
        raise ValueError('different PDF')
    forward, model_name = reader
    with closing(pdfium.PdfDocument(raw)) as pdf:
        for doc in result['docs']:
            for row in doc['rows']:
                if row['slot']!='기업번호':
                    continue
                with closing(pdf[row['page']-1]) as pg, closing(pg.render(scale=3)) as bitmap:
                    crop = bitmap.to_pil().convert('L').crop(row['value_box'])
                evidence = review_number(forward,np.asarray(crop),row['value'])
                row['crosscheck']=dict(evidence,model=model_name,previous=row['value'])
                if evidence['status'] != 'agree':
                    row['value']=''
    result['numeric_model']=model_name
    issues=problems(result['docs'])
    if issues:
        decision=result['adapted']
        decision['issues'].extend(issues)
        decision.update(state='needs_review',fields={})
