from pathlib import Path
import sys, json
from audit56 import R, rows, spec
from stage56.train import read_packet
from .train import documents, train, predict, pages
from .policy import attachment, decide


def assess(bundle, b, ims, old):
    pp = pages(b, ims)
    titles = [p.page.header for p in pp]
    evidence = []
    for a, b, v in zip(pp[:-1], pp[1:], attachment(titles), strict=True):
        h = b.page.header
        evidence.append(
            dict(
                text=bool(a.page.header and h),
                notice=v,
                consent="동의서" in h[:50] and ("필수" in h[:50] or "제공" in h[:50]),
                appendix=bool(a.folio and b.folio == a.folio + 1 and "별표" in h[:6]),
            )
        )
    scores = predict(bundle, pp)
    return dict(
        before=old,
        scores=scores,
        evidence=evidence,
        after=decide(old, scores, evidence),
    )


def dev(root, out):
    bundle, log = train(list(documents(root).values()))
    s = spec()
    with out.open("x") as f:
        for i, (g, r) in enumerate(
            zip(s["packets"], rows(R / "repeat.jsonl"), strict=True), 1
        ):
            b, ims = read_packet(s, g, root / "56")
            result = assess(bundle, b, ims, r["after"])
            print(json.dumps(dict(packet=i, variant="original", **result)), file=f)


if __name__ == "__main__":
    dev(*map(Path, sys.argv[1:]))
