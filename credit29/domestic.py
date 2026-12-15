"""No fitting. Local AI Hub validation or a separate public print benchmark."""

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image, ImageOps

from credit29.evaluate import dump, report, result, summary
from credit29.reader import frozen, predict
from serving.domestic import ocr
from tools.local_finance_ocr import check_box, path_in, unpack


def number(text):
    if not isinstance(text, str):
        return ""
    s = text.strip()
    if re.fullmatch(r"[0-9]+|[1-9][0-9]{0,2}(?:,[0-9]{3})+", s):
        return s.replace(",", "")
    return ""


def compare(image, y, nets, policy):
    predictions = predict(image, nets, policy)
    t = perf_counter()
    text = ocr(
        ImageOps.expand(Image.fromarray(image), border=16, fill=255), numeric=True
    )
    predictions["print"] = (number(text), 1000 * (perf_counter() - t))
    return {k: result(y, *v) for k, v in predictions.items()}


def fingerprint(im):
    return sha256(str(im.shape).encode() + im.tobytes()).digest()


def print_eval(folder, nets, policy, out):
    import pymupdf as pdf

    seen = {}
    rows = []
    counts = Counter()
    for n, item in enumerate(json.loads(Path("records/30/print.json").read_text()), 1):
        path = folder / item["file"]
        if sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("PDF digest mismatch")
        with pdf.open(path) as doc:
            for page in doc:
                for idx, word in enumerate(page.get_text("words")):
                    y = number(word[4])
                    if "," not in word[4] or not 4 <= len(y) <= 8:
                        continue
                    counts["tokens"] += 1
                    rect = pdf.Rect(word[:4]) + (-1.5, -1.5, 1.5, 1.5)
                    pix = page.get_pixmap(
                        matrix=pdf.Matrix(4, 4), colorspace=pdf.csGRAY, clip=rect
                    )
                    im = np.frombuffer(pix.samples, np.uint8).reshape(
                        pix.height, pix.width
                    )
                    key = fingerprint(im)
                    if key in seen:
                        if seen[key] != y:
                            raise ValueError("conflicting label")
                        counts["duplicates"] += 1
                        continue
                    seen[key] = y
                    counts[item["file"]] += 1
                    values = compare(im, y, nets, policy)
                    rows.append(
                        dict(
                            doc=n,
                            page=page.number + 1,
                            word=idx,
                            digits=len(y),
                            **values,
                        )
                    )
    dump(out, "inventory", counts)
    report(out, "printed", rows, [*nets, "review", "print"])


def inventory(folder, suffixes):
    root = folder.resolve(strict=True)
    files = {}
    for p in root.rglob("*"):
        if p.suffix.lower() not in suffixes:
            continue
        name = re.sub(r"\.(?:jpe?g|png)$", "", p.stem, flags=re.IGNORECASE)
        k = unicodedata.normalize("NFC", name).casefold()
        if not k or k in files:
            raise ValueError("ambiguous basename")
        files[k] = path_in(root, p.relative_to(root))
    if not files:
        raise ValueError("empty inventory")
    return files


def private_eval(folder, source, reader):
    """Expects one official Validation pair. No filenames or predictions in results."""
    folder = folder.resolve(strict=True)
    for sub in ("images", "labels"):
        if not (folder / sub).resolve(strict=True).is_relative_to(folder):
            raise ValueError("outside private folder")
    images = inventory(folder / "images", {".jpg", ".jpeg", ".png"})
    labels = inventory(folder / "labels", {".json"})
    if images.keys() != labels.keys():
        raise ValueError("unpaired image or label")
    cfg = {}
    if (folder / "styles.json").exists():
        cfg = json.loads(path_in(folder, "styles.json").read_text(encoding="utf-8-sig"))
    types = defaultdict(lambda: "unspecified", cfg.get("type_map", {}))
    reviewed = cfg.get("reviewed", {})
    if not set(reviewed) <= images.keys() or (source == "71301" and types):
        raise ValueError("unexpected style metadata")
    seen = set()
    counts = Counter()
    groups = defaultdict(list)
    for key, path in sorted(images.items()):
        label = json.loads(labels[key].read_text(encoding="utf-8-sig"))
        with Image.open(path, formats=["PNG", "JPEG"]) as im:
            if im.width * im.height > 32_000_000 or im.n_frames != 1:
                raise ValueError("unsupported page")
            page = im.convert("L")
        if (
            source == "71301"
            and "identifier" in label["Images"]
            and (
                unicodedata.normalize("NFC", label["Images"]["identifier"]).casefold()
                != key
            )
        ):
            raise ValueError("unexpected image identifier")
        digest = fingerprint(np.asarray(page))
        if digest in seen:
            raise ValueError("duplicate page")
        seen.add(digest)
        counts["pages"] += 1
        boxes = set()
        overrides = dict(reviewed.get(key, {}))
        for i, (meta, _, raw, style, box, pts) in enumerate(
            unpack(label, source, types)
        ):
            if page.size != (meta["width"], meta["height"]) or box in boxes:
                raise ValueError("page/annotation mismatch")
            check_box(box, pts, *page.size)
            boxes.add(box)
            checked = overrides.pop(str(i), style)
            if checked not in ("print", "hand", "unspecified") or (
                style != "unspecified" and checked != style
            ):
                raise ValueError("inconsistent style")
            counts["boxes"] += 1
            if not isinstance(raw, str) or not raw.strip() or "*" in raw:
                counts["masked_or_empty"] += 1
                continue
            y = number(raw)
            if not 2 <= len(y) <= 8:
                counts["out_of_scope"] += 1
                continue
            counts["scored"] += 1
            metrics = reader(np.asarray(page.crop(box)), y)
            groups[checked].append(dict(digits=len(y), **metrics))
        if overrides or not boxes:
            raise ValueError("annotation index mismatch")
    metrics = {
        style: {k: summary(rows, k) for k in rows[0] if k != "digits"}
        for style, rows in groups.items()
    }
    return {
        "source": source,
        "counts": counts,
        "metrics": metrics,
        "eligible_for_registration": False,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", choices=["print", "632", "71301"])
    p.add_argument("folder", type=Path)
    p.add_argument("cache", type=Path, nargs="?")
    p.add_argument("reports", type=Path, nargs="?")
    p.add_argument("--check-only", action="store_true")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.check_only:
        if args.source == "print":
            p.error("--check-only is for AI Hub folders")
    elif args.cache is None or args.reports is None:
        p.error("provide private model and report folders or --check-only")
    else:
        policy, nets = frozen(args.cache, args.reports)
    if args.source == "print":
        if args.out is None:
            p.error("--out required for public print benchmark")
        args.out.mkdir(exist_ok=True)
        print_eval(args.folder, nets, policy, args.out)
    else:
        if args.out is not None:
            p.error("private mode writes aggregates to stdout only")
        try:
            print(
                json.dumps(
                    private_eval(
                        args.folder,
                        args.source,
                        lambda im, y: (
                            {} if args.check_only else compare(im, y, nets, policy)
                        ),
                    ),
                    indent=2,
                )
            )
        except Exception:  # noqa: BLE001 - keep local paths and label values private
            sys.exit(
                "Stopped. Check pairing, geometry, styles, duplicate pages and OCR installation."
            )
