"""Single-process adapter for the bounded, image-only 336 x 470 synthetic PDFs."""
from io import BytesIO
import math
import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter
from models.footer import parse_footer,footer_features
from models.recovery import batch_hints
from serving.export_packet import ort_logits
from tools.recheck_packet import normalized
from tools.prepare_footer import ocr


def review_ranges(readings, logits):
    n=len(readings)
    if not 1<=n<=20 or len(logits)!=n-1 or not all(math.isfinite(x) for x in logits):
        raise ValueError('invalid page or logit count/value')
    starts=[1]+[i for i,x in enumerate(logits,2) if x>=0]+[n+1]
    spans=[(a,b-1) for a,b in zip(starts,starts[1:])]
    reasons=[]
    for a,b in spans:
        for pos in range(a,b+1):
            actual=parse_footer(readings[pos-1])
            if actual is None:
                reasons.append((pos,'unreadable'))
            elif actual!=(pos-a+1,b-a+1):
                reasons.append((pos,'sequence_conflict'))
    return spans,reasons


def render_pages(data):
    if not 0<len(data)<=25*1024**2 or not data.startswith(b'%PDF-'):
        raise ValueError('invalid PDF input')
    reader=PdfReader(BytesIO(data),strict=True)
    if reader.is_encrypted or not 1<=len(reader.pages)<=20:
        raise ValueError('encrypted PDF or invalid length')
    images=[]
    pdf=pdfium.PdfDocument(data)
    try:
        if len(pdf)!=len(reader.pages):
            raise ValueError('page count mismatch')
        for i in range(len(pdf)):
            page=pdf[i]
            try:
                if tuple(page.get_size())!=(336.,470.):
                    raise ValueError('unsupported fixture page size')
                bitmap=page.render(scale=1)
                try:
                    images.append(bitmap.to_pil().convert('RGB').copy())
                finally:
                    bitmap.close()
            finally:
                page.close()
    finally:
        pdf.close()
    return reader,images


def split_pdf(data,session):
    reader,images=render_pages(data)
    readings=[ocr(im) for im in images]
    x=normalized(images,range(len(images))).numpy()
    h=batch_hints(list(zip(readings,readings[1:])),footer_features).numpy()
    logits=ort_logits(session,x,h).tolist()
    spans,reasons=review_ranges(readings,logits)
    parts=[]
    if not reasons:
        for a,b in spans:
            writer=PdfWriter()
            for i in range(a-1,b):
                writer.add_page(reader.pages[i])
            stream=BytesIO()
            writer.write(stream)
            parts.append(stream.getvalue())
    return dict(raw=readings,logits=logits,spans=spans,reasons=reasons,
                status='review' if reasons else 'split'),parts
