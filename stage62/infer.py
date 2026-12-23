"""Local-only review output. No source metadata, reference answer or remote submission."""

from pathlib import Path
import argparse, json
from .bench import load
from .second import infer
from .review import review_pairs


def public_result(result, timing):
    return dict(
        automatic_registration=False,
        review_queue=[p for p in review_pairs(result) if p["needs_review"]],
        pages=result["rec"]["base"]["pages"],
        wide_pages=result["wide_pages"],
        timing=timing,
        pairs=[
            dict(
                left=j,
                right=j + 1,
                before=b,
                version62a=a,
                after=final,
                evidence=[k for k, v in x.items() if v]
                + [k for k, v in roles.items() if v],
            )
            for j, (b, a, final, x, roles) in enumerate(
                zip(
                    result["before"],
                    result["after"],
                    result["final"],
                    result["features"],
                    result["roles"],
                    strict=True,
                ),
                1,
            )
        ],
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("pdf", type=Path)
    p.add_argument("--root", type=Path, default=Path("local"))
    a = p.parse_args()
    if a.pdf.stat().st_size > 25 * 1024**2:
        raise ValueError("file size")
    models = load(
        *(a.root / k for k in ("ref22", "ref25", "weights", "past", "models58"))
    )
    print(json.dumps(public_result(*infer(a.pdf.read_bytes(), *models)), indent=2))


if __name__ == "__main__":
    main()
