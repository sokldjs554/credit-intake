"""One render pass. OCR only headers with insufficient selectable Korean text."""

import fitz
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from stage52.read import ocr
from stage52.continuity import norm
from stage55.run import (
    footers,
    render,
    features,
    signature,
    guard,
    baseline,
    refine,
    update,
)
from stage56.model import probabilities
from stage56.decision import decide as merge56
from stage57.train import pages, predict
from stage57.veto import relation, revise
from .policy import signals, decide


def read_missing(pdf, headers):
    bands = {}
    with fitz.open(stream=pdf, filetype="pdf") as f:
        for i, h in enumerate(headers):
            if sum("가" <= c <= "힣" for c in h[:120]) >= 12:
                continue
            page = f[i]
            w, h = page.rect.width, page.rect.height
            rect = fitz.Rect(0, 0, w, h * 0.155)
            s = min(1320 / w, 370 / rect.height)
            bands[i] = page.get_pixmap(
                matrix=fitz.Matrix(s, s), clip=rect, colorspace=fitz.csGRAY
            ).tobytes("png")
    with ThreadPoolExecutor(3) as pool:
        return dict(zip(bands, pool.map(ocr, bands.values()), strict=True))


def run(pdf, index, heads, models, *, observe_text=None):
    if not pdf.startswith(b"%PDF-") or len(pdf) > 25 * 1024**2:
        raise ValueError("unsupported input")
    ims = render(pdf)
    # layout() consumes the full text once. Retain it only in process for legacy decisions.
    with fitz.open(stream=pdf, filetype="pdf") as f:
        native = [page.get_text(sort=True) for page in f]
        from stage57.layout import layout

        pp = [
            layout(page, im, text)
            for page, im, text in zip(f, ims, native, strict=True)
        ]
    headers = [x.page.header for x in pp]
    top = read_missing(pdf, headers)
    text = [(n, top.get(i, "")) for i, n in enumerate(native)]
    if observe_text is not None:
        observe_text(tuple(text))
    bottom = footers(pdf, text)
    f = features(index, ims)
    scores = {k: heads[k].predict(f) for k in ("pair107", "pair143")}
    x = np.stack([signature(im) for im in ims])
    sim = x @ x.T
    previous = baseline(text, scores, sim, guard(text, scores, sim))
    refined = refine(
        [(n, h, bottom.get(i, "")) for i, (n, h) in enumerate(text)], previous
    )
    base = update(text, bottom, refined)
    old = merge56(
        base, probabilities(models[0], [x.page for x in pp]), not any(headers)
    )[1]
    evid = [
        dict(
            text=bool(a.page.header and b.page.header),
            consent="동의서" in h[:50] and ("필수" in h[:50] or "제공" in h[:50]),
            appendix=bool(a.folio and b.folio == a.folio + 1 and "별표" in h[:6]),
        )
        for a, b, h in zip(pp[:-1], pp[1:], headers[1:], strict=True)
    ]
    r = dict(
        before=old,
        scores=predict(models[1], pp),
        tags=relation(headers),
        evidence=evid,
        top=len(top),
        bottom=len(bottom),
        pages=len(ims),
    )
    r["fast"] = revise(r, r["tags"])
    r["signals"] = [signals(a, b) for a, b in zip(native, native[1:])]
    r["expanded"] = predict(models[2], pp)
    r["after"] = decide(r)
    return r
