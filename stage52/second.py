import sys, json
from pathlib import Path
import numpy as np
from stage46.corpus import sha, signature, render
from stage51.pair import features
from .prepare import training
from .infer import fit, classify, ranges
from .read import read
from .guard import guard
from .data import plan, merge, verify, PLAN


def inspect(index, heads, pdf):
    if len(pdf) > 25 * 1024**2 or not pdf.startswith(b"%PDF-"):
        raise ValueError("expected packet PDF")
    images = render(pdf)
    x = np.stack([signature(im) for im in images])
    features0 = features(index, images)
    scores = {k: h.predict(features0) for k, h in heads.items()}
    text = read(pdf)
    return dict(
        scores=scores,
        context=classify(scores["pair143"], text),
        guarded=guard(text, scores, x @ x.T),
    )


def review(row):
    return dict(
        registration=False,
        status="review",
        before=ranges([s >= 0.5 for s in row["scores"]["pair107"]]),
        proposed_ranges=ranges([v["split"] for v in row["guarded"]]),
        check_pages=[i for i, r in enumerate(row["guarded"], 2) if r["review"]],
        decisions=row["guarded"],
    )


def second(c22, c25, weights, past, cache, out, mode="test"):
    index, f, sizes, h, _ = training(c22, c25, weights, past)
    heads = fit(f, sizes)
    if mode == "one":
        if cache.stat().st_size > 25 * 1024**2:
            raise ValueError("size")
        res = review(inspect(index, heads, cache.read_bytes()))
        with out.open("x") as stream:
            json.dump(res, stream, indent=2)
        return
    cache.mkdir(exist_ok=True, parents=True)
    s = plan()
    if mode != "dev":
        raw = PLAN.with_name("second.json").read_bytes()
        if sha(raw) != "b5322e8b67212ab603043732108899d17613ce47f5a0c563b08237f7baa88134":
            raise ValueError("second plan mismatch")
        h = np.vstack(
            [h] + [verify(merge(g, s["docs"], cache), g, s["docs"], h)[1] for g in s["packets"]]
        )
        s = json.loads(raw)
    with out.open("x") as stream:
        for i, group in enumerate(s["packets"], 1):
            for shift in range(2 if mode == "test" else 1):
                g = group[shift:] + group[:shift]
                pdf = merge(g, s["docs"], cache)
                # The role stress set intentionally retains identical pages within a file.
                if mode == "dev" or i <= s["independent_groups"]:
                    verify(pdf, g, s["docs"], h)
                else:
                    if [sha(p.tobytes()) for p in render(pdf)] != [
                        x for k in g for x in s["docs"][k]["pixels"]
                    ]:
                        raise ValueError("stress set mismatch")
                data = inspect(index, heads, pdf)
                payload = review(data) if mode == "repeat" else data
                print(json.dumps(dict(packet=i, shift=shift, **payload)), file=stream, flush=True)
                print("done", i, shift, flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 8 or sys.argv[7] not in ("test", "one", "dev", "repeat"):
        raise SystemExit("c22 c25 weights past cache_or_pdf out test|one|dev|repeat")
    second(*map(Path, sys.argv[1:7]), mode=sys.argv[7])
