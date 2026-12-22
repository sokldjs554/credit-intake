"""Post hoc challenge, kept separate from the prespecified benchmark."""
from pathlib import Path
import sys
import json
import fitz
from stage47.headers import evidence
from stage47.revision import revised
from .packets import packets,plan
from .pipeline import intake

def preflight(data):
    # Text-dependent worksheets cannot establish boundaries across scanned inserts.
    with fitz.open(stream=data,filetype='pdf') as doc:
        if doc.needs_pass or not 1<=len(doc)<=80 or doc.is_repaired:
            raise ValueError('unsupported PDF')
        return [i for i,p in enumerate(doc,1) if not evidence(p)[0]]

def safe_review(data,mode='ocr',model=None):
    missing=preflight(data)
    if missing:
        return dict(state='review_packet',registration=False,documents=[],
                    reason='insufficient_text_layer',check_pages=missing)
    return intake(data,mode,model)

def run(cache,out):
    spec=plan()
    results=[]
    for i,data in packets(cache):
        group=spec['packets'][i-1]
        truth=[1]
        for k in group[:-1]:
            truth.append(truth[-1]+spec['documents'][k]['pages'])
        with fitz.open(stream=data,filetype='pdf') as doc:
            pred=revised([evidence(p) for p in doc])
            old=None if pred is None else [1]+[j+2 for j,x in enumerate(pred) if x]
            # Clone one existing body page as pixels only. The document length is unchanged.
            pix=doc[truth[1]-2].get_pixmap(matrix=fitz.Matrix(.9,.9))
            rect=doc[truth[1]-2].rect
            doc.delete_page(truth[1]-2)
            page=doc.new_page(pno=truth[1]-2,width=rect.width,height=rect.height)
            page.insert_image(page.rect,pixmap=pix)
            altered=doc.tobytes()
        blocked=safe_review(altered)
        results.append(dict(packet=i,truth=truth,stage471=old,clean_flags=preflight(data),
                            raster_page=truth[1]-1,guard=blocked))
    with out.open('x') as f:
        json.dump(results,f,indent=2)

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
