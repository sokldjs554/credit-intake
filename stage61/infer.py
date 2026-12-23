"""Run one selected mode on a PDF. No labels, reference OCR or both-path timing."""

from pathlib import Path
import argparse, json
from .policy import observe, decide


def route(pdf, rec, texts, mode, *, shortlist, all_pages):
    if mode not in ("selective", "full"):
        raise ValueError("OCR mode")
    extra = (shortlist if mode == "selective" else all_pages)(pdf, texts)
    y = decide(rec, observe(texts, extra))
    return dict(
        mode=mode,
        pages=len(texts),
        wide_pages=len(extra),
        automatic_registration=False,
        boundaries=[dict(left=i, right=i + 1, **x) for i, x in enumerate(y, 1)],
    )


def infer(pdf, index, heads, models, mode="selective"):
    from stage59 import bench
    from stage60.reading import reread
    from .reading import selective

    texts = []
    b = bench.original(pdf, index, heads, models, observe_text=texts.extend)
    obs = bench.extract(texts)
    rec = dict(base=b, obs=obs, after=bench.decide(b, obs))
    return route(pdf, rec, texts, mode, shortlist=selective, all_pages=reread)


def main():
    import torch
    from stage59 import bench

    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--root", type=Path, default=Path("local"))
    parser.add_argument("--mode", choices=["full", "selective"], default="selective")
    args = parser.parse_args()
    if args.pdf.stat().st_size > 25 * 1024**2:
        raise ValueError("PDF exceeds 25 MiB")
    torch.set_num_threads(1)
    index, heads, _ = bench.model(
        *(args.root / k for k in ("ref22", "ref25", "weights", "past"))
    )
    models = [bench.load(args.root / "models58", "m" + n) for n in ["56", "57", "58"]]
    print(
        json.dumps(
            infer(args.pdf.read_bytes(), index, heads, models, args.mode), indent=2
        )
    )


if __name__ == "__main__":
    main()
