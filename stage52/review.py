"""Review a local packet without reading the stage 52 answer key."""

from pathlib import Path
from argparse import ArgumentParser
import json
from .prepare import training
from .infer import fit, infer, ranges


def review(index, heads, pdf):
    if len(pdf) > 25 * 1024**2 or not pdf.startswith(b"%PDF-"):
        raise ValueError("expected PDF up to 25 MiB")
    row = infer(index, heads, pdf)
    return dict(
        status="review",
        registration=False,
        before=ranges([p >= 0.5 for p in row["scores"]["pair107"]]),
        proposed_ranges=ranges([d["split"] for d in row["context"]]),
        check_pages=[i for i, r in enumerate(row["context"], 2) if r["review"]],
        decisions=row["context"],
    )


def main():
    parser = ArgumentParser()
    for k in ("c22", "c25", "weights", "past", "pdf", "output"):
        parser.add_argument(k, type=Path)
    args = parser.parse_args()
    if args.pdf.stat().st_size > 25 * 1024**2:
        raise ValueError("size")
    index, f, sizes, _, _ = training(args.c22, args.c25, args.weights, args.past)
    result = review(index, fit(f, sizes), args.pdf.read_bytes())
    with args.output.open("x") as out:
        json.dump(result, out, indent=2)


if __name__ == "__main__":
    main()
