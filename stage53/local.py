"""For an approved, isolated workstation with cached dependencies. No ingestion service."""

from pathlib import Path
import sys, json, hashlib
from collections import Counter
from audit53 import evaluate


def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto", "urllib.Request"):
        raise PermissionError("local only")


def labels(path):
    # No file names, identities or document contents allowed. Packet order only.
    cases = json.loads(path.read_bytes())
    if type(cases) is not list or not cases:
        raise ValueError
    for case in cases:
        if type(case) is not list or not case:
            raise ValueError
        for d in case:
            if set(d) != {"kind", "pages", "terms", "copy"} or d["kind"] not in (
                "application",
                "terms",
                "other",
            ):
                raise ValueError
            if (
                type(d["pages"]) is not int
                or not 1 <= d["pages"] <= 20
                or type(d["terms"]) is not list
                or type(d["copy"]) is not dict
            ):
                raise ValueError
            if not all(type(i) is int and 1 < i <= d["pages"] for i in d["terms"]) or len(
                d["terms"]
            ) != len(set(d["terms"])):
                raise ValueError
            if not all(
                str(int(j)) == j and type(i) is int and 1 <= i < int(j) <= d["pages"]
                for j, i in d["copy"].items()
            ):
                raise ValueError
        if sum(d["pages"] for d in case) > 20:
            raise ValueError
    return cases


def aggregate(folder, truth, infer):
    counts = {k: Counter() for k in ("before", "after")}
    seen = set()
    if len(list(folder.glob("*.pdf"))) != len(truth):
        raise ValueError
    for i, case in enumerate(truth, 1):
        file = folder / f"{i:03d}.pdf"
        if file.is_symlink() or file.stat().st_size > 25 * 1024**2:
            raise ValueError
        b = file.read_bytes()
        digest = hashlib.sha256(b).digest()
        if digest in seen:
            raise ValueError
        seen.add(digest)
        row = infer(b)
        for k in counts:
            counts[k].update(evaluate(case, row[k])[0])
    return dict(registration=False, **counts)


def run(c22, c25, weights, past, folder, out):
    # Reject missing model/reference caches before reading any target inputs.
    sys.addaudithook(offline)
    from stage53.run import model
    from stage53.followup import infer as inspect
    import fitz

    fitz.TOOLS.mupdf_display_errors(False)
    fitz.TOOLS.mupdf_display_warnings(False)
    index, heads, _ = model(c22, c25, weights, past)
    truth = labels(folder / "labels.json")
    results = aggregate(folder, truth, lambda b: inspect(index, heads, b))
    with out.open("x") as f:
        json.dump(results, f, indent=2)
    print("Local aggregates only. No registration.")


if __name__ == "__main__":
    try:
        run(*map(Path, sys.argv[1:]))
    except Exception as exc:
        raise SystemExit(
            "Stopped: "
            + type(exc).__name__
            + "; check cached prerequisites, labels and packet counts locally."
        ) from None
