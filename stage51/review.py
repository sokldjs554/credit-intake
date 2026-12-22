"""Local review of authorized PDFs. No answer sheet is read."""

from pathlib import Path
from argparse import ArgumentParser
import json
from stage46.propose import ranges
from tools.field_trial import render
from .run import prepare, compare


def review(index, heads, data):
    if len(data) > 25 * 1024**2 or not data.startswith(b"%PDF-"):
        raise ValueError("PDF of at most 25 MiB required")
    images = render(data)
    if len(images) == 1:
        return dict(status="review", registration=False, proposed_ranges=[[1, 1]], check_pages=[])
    r = compare(images, index, heads, {})
    return dict(
        status="review",
        registration=False,
        proposed_ranges=ranges(r["votes"]["pair107"]),
        check_pages=r["review"],
        scores=r["scores"]["pair107"],
        before=ranges(r["votes"]["combined"]),
    )


def main():
    p = ArgumentParser()
    for name in ("c22", "c25", "model", "cache", "pdf", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    if a.pdf.stat().st_size > 25 * 1024**2:
        raise ValueError("file too large")
    index, heads, _ = prepare(a.c22, a.c25, a.model, a.cache)
    result = review(index, heads, a.pdf.read_bytes())
    with a.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)


if __name__ == "__main__":
    main()
