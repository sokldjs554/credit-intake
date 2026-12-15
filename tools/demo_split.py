"""Generate three synthetic PDFs and time actual rendering through in-memory output."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys, json, time, statistics
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from tools.recheck_packet import frozen
from tools.check_dataset import unpack
from tools.checks import fixtures
from tools.check_quant import cpu_session
from serving.split_pdf import split_pdf, render_pages
import torch


def make_pdf(images):
    stream=BytesIO()
    pdf=Canvas(stream,pagesize=(336,470),invariant=1)
    for image in images:
        pdf.drawImage(ImageReader(image),0,0,width=336,height=470)
        pdf.showPage()
    pdf.save()
    return stream.getvalue()


def main(root,model):
    root.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(2)
    sample,_,_=frozen()
    images=unpack(sample['keys'],sample['payload'])
    session=cpu_session(model)
    results={'model_sha256':sha256(model.read_bytes()).hexdigest(),'cases':{}}
    for key,idx in [('normal',6),('mixed',7),('hidden',7)]:
        group=fixtures()[idx]
        pages=[images[p['key']].copy() for p in group]
        if key=='hidden':
            for im in pages:
                im.paste('white',(250,421,332,459))
        data=make_pdf(pages)
        folder=root/key
        folder.mkdir()
        (folder/'input.pdf').write_bytes(data)
        orig=render_pages(data)[1]
        timings=[]
        for i in range(3):
            start=time.perf_counter_ns()
            record,parts=split_pdf(data,session)
            timings.append((time.perf_counter_ns()-start)/1e6)
            if i: assert record==prev
            prev=record
        expected=[j for j in range(2,len(group)+1) if group[j-2]['doc']!=group[j-1]['doc']]
        predicted=[a for a,b in record['spans'][1:]]
        if parts:
            assert expected==predicted
            rendered=[im.tobytes() for part in parts for im in render_pages(part)[1]]
            assert rendered==[im.tobytes() for im in orig]
        if key=='hidden':
            assert record['status']=='review' and not parts
        for j,part in enumerate(parts,1):
            (folder/f'document-{j:02}.pdf').write_bytes(part)
        record.update(raw_ms=timings,median_ms=statistics.median(timings),files=len(parts),
                      expected_starts=expected,sha256=sha256(data).hexdigest())
        print(key,record['status'],record['spans'],len(parts),timings,flush=True)
        results['cases'][key]=record
    (root/'split.json').write_text(json.dumps(results,indent=2)+'\n')

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
