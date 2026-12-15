"""Opt-in six-digit field reader for the fixed synthetic forms. Preserve raw Korean OCR."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import os
import re
import subprocess
import numpy as np
from PIL import Image
import pypdfium2 as pdfium
from extract.amount_review import ink_runs
from serving.intake import validate


def digit_view(crop, scale):
    buf=BytesIO()
    crop.resize((crop.width*scale,crop.height*scale),Image.Resampling.LANCZOS).save(buf,'PNG')
    result=subprocess.run(['tesseract','stdin','stdout','-l','eng','--psm','7',
                           '-c','tessedit_char_whitelist=0123456789'],
                          input=buf.getvalue(),capture_output=True,check=True,timeout=20,
                          env={**os.environ,'OMP_THREAD_LIMIT':'1'})
    return result.stdout.decode().strip()


def accept(n,first,second):
    return n==6 and first==second and re.fullmatch('[0-9]{6}',first) is not None


def inspect(job):
    row,crop=job
    n=len(ink_runs(np.asarray(crop)))
    first,second=[digit_view(crop,s) for s in (1,2)]
    row.update(kor=row['value'],digit_views=[first,second],runs=n)
    row['value']=first if accept(n,first,second) else ''


def reread(data,record):
    if sha256(data).hexdigest()!=record['sha256']:
        raise ValueError('different PDF')
    out=deepcopy(record)
    if not out['docs']:
        return out
    jobs=[]
    with closing(pdfium.PdfDocument(data)) as pdf:
        for doc in out['docs']:
            for row in doc['rows']:
                if row['slot']!='기업번호' or ''.join(row['label'].split())!='기업번호':
                    continue
                with closing(pdf[row['page']-1]) as pg, closing(pg.render(scale=3)) as bitmap:
                    jobs.append((row,bitmap.to_pil().convert('L').crop(row['value_box'])))
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(inspect,jobs))
    out['adapted']=validate(out['docs'],len(out['split']['raw']),out['sha256'][:16],
                            datetime.fromisoformat(out['received_at']),'adapted')
    return out
