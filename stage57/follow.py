"""Additional comparison after the first 22 documents became development data."""

import fitz
from .run import (
    Path,
    sys,
    json,
    model,
    predict,
    build,
    train,
    documents,
    read_packet,
    time,
)
from .veto import relation, revise
from stage52.continuity import norm
from audit571 import spec


def run_follow(cache, out, index, heads, prior, bundle):
    s = spec()
    with (out / "follow.jsonl").open("x") as f, (out / "follow-ms.jsonl").open(
        "x"
    ) as times:
        for mode in ["original", "reordered"]:
            for i, g in enumerate(s["packets"], 1):
                if mode == "reordered":
                    g = g[1:] + g[:1]
                pdf, ims = read_packet(s, g, cache)
                rec, ms = predict(pdf, ims, index, heads, prior, bundle)
                start = time.perf_counter_ns()
                with fitz.open(stream=pdf, filetype="pdf") as doc:
                    tags = relation([norm(p.get_text(sort=True))[:120] for p in doc])
                updated = revise(rec, tags)
                total = ms[1] + (time.perf_counter_ns() - start) / 1e6
                meta = dict(variant=mode, packet=i)
                print(
                    json.dumps(dict(**meta, **rec, tags=tags, updated=updated)),
                    file=f,
                    flush=True,
                )
                print(
                    json.dumps(
                        dict(**meta, prior_ms=ms[0], first_ms=ms[1], total_ms=total)
                    ),
                    file=times,
                    flush=True,
                )
                print(mode, i, flush=True)


if __name__ == "__main__":
    a, b, c, d, root, out = map(Path, sys.argv[1:])
    prior, _ = build(root / "52", root / "53")
    bundle, _ = train(list(documents(root).values()))
    index, heads, _ = model(a, b, c, d)
    run_follow(root / "571", out, index, heads, prior, bundle)
