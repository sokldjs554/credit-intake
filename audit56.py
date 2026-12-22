from pathlib import Path
import hashlib, json
from audit54 import score, rows, spec as devspec

R = Path(__file__).resolve().parent / "records/56"


def spec():
    raw = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "e3ca6f7a74a281b139e387f60f45b36578bf88fa67d7278d8114738307cf2cef"
    ):
        raise ValueError("reference changed")
    return json.loads(raw)


from audit53 import evaluate
from stage56.decision import decide
from statistics import median
import csv, io, sys


def compare(s, records, variant):
    clean = []
    for r in records:
        raw, mix = decide(r["before"], r["scores"], r["images_only"])
        if r["raw"] != raw or r["after"] != mix:
            raise ValueError("policy mismatch")
        clean.append(dict(r, extra_ocr_pages=0))
    data = score(s, clean, variant)
    data.pop("extra_ocr_pages")
    data["raw"] = score(s, [dict(r, after=r["raw"]) for r in clean], variant)["after"]
    data["checks"]["exact_docs"] = data["after"]["exact_docs"] > data["before"]["exact_docs"]
    return data


def cross(rows):
    hosts = set()
    seen = set()
    out = {}
    for r in rows:
        ds = r["documents"]
        here = {d["host"] for d in ds}
        if hosts & here or r["group"] in out:
            raise ValueError("overlap")
        hosts |= here
        for d in ds:
            if d["sha256"] in seen:
                raise ValueError("repeated")
            seen.add(d["sha256"])
        if len(ds) + r["training"]["docs"] != 171:
            raise ValueError("group size")
        scores = r["scores"]
        if any(not 0 <= v <= 1 for v in scores):
            raise ValueError("invalid")
        c, _ = evaluate(ds, [dict(split=int(v >= 0.5), review=bool(v >= 0.2)) for v in scores])
        out[r["group"]] = dict(c)
    if len(seen) != 171 or len(out) != 4:
        raise ValueError("incomplete folds")
    return out


def report(folder=R):
    test = rows(folder / "test.jsonl")
    rep = rows(folder / "repeat.jsonl")
    if len(test) != 24 or test[::3] != rep:
        raise ValueError("missing or changed replay")
    train = json.loads((folder / "training-test.json").read_bytes())
    if (
        train != json.loads((folder / "training-repeat.json").read_bytes())
        or train["docs"] != 134
        or len(train["models"]) != 3
    ):
        raise ValueError("training mismatch")
    s = spec()
    out = {v: compare(s, test[j::3], v) for j, v in enumerate(("original", "reordered", "jpeg"))}
    dev = []
    for row in train["dev"]:
        a, b = decide(row["before"], row["scores"])
        dev.append(dict(row, variant="original", raw=a, after=b, images_only=False))
    out["dev"] = compare(devspec(), dev, "original")
    out["cross"] = cross(rows(folder / "cross.jsonl"))
    out["repeat_packets"] = len(rep)
    return out


def times(folder=R):
    t = rows(folder / "times.jsonl")
    if [r["packet"] for r in t] != list(range(1, 9)) or any(len(r["head_ms"]) != 15 for r in t):
        raise ValueError("timing records")
    return dict(
        head_ms=median([v for r in t for v in r["head_ms"]]),
        baseline_ms=median(r["baseline_ms"] for r in t),
        added_ms=median(r["added_ms"] for r in t),
        combined_ms=median(r["added_ms"] + r["baseline_ms"] for r in t),
    )


def export(folder=R):
    s = spec()
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(
        [
            "조건",
            "묶음",
            "다음 쪽",
            "정답",
            "55",
            "분류기 점수",
            "단독",
            "결합",
            "55 검수",
            "결합 검수",
            "결합 판단",
            "결합 검수 사유",
            "결합 오류",
            "표시 없는 오류",
        ]
    )
    for row in rows(folder / "test.jsonl"):
        g = s["packets"][row["packet"] - 1]
        if row["variant"] == "reordered":
            g = g[1:] + g[:1]
        p = 1
        truth = set()
        for key in g:
            truth.add(p)
            p += s["docs"][key]["pages"]
        for i, (a, q, b, c) in enumerate(
            zip(row["before"], row["scores"], row["raw"], row["after"], strict=True), 2
        ):
            t = int(i in truth)
            w.writerow(
                [
                    row["variant"],
                    row["packet"],
                    i,
                    t,
                    a["split"],
                    q,
                    b["split"],
                    c["split"],
                    int(a["review"]),
                    int(c["review"]),
                    c["reason"],
                    "|".join(c["flags"]),
                    "" if c["split"] == t else "과분할" if c["split"] else "누락",
                    int(c["split"] != t and not c["review"]),
                ]
            )
    return stream.getvalue().encode("utf-8-sig")


if __name__ == "__main__":
    print(json.dumps(report(*map(Path, sys.argv[1:])), indent=1))
