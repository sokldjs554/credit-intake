"""Preparation of private, deterministic ORAND partitions. No images in reports."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

SEED = b"credit29-fixed-1/"


def partition(value):
    bucket = (
        int.from_bytes(hashlib.sha256(SEED + value.encode()).digest()[:8], "big") % 100
    )
    return (
        "train"
        if bucket < 70
        else "dev"
        if bucket < 80
        else "cal"
        if bucket < 85
        else "lock"
    )


def rows(root, part, bank):
    base = root / ("CAR-" + bank.upper())
    names = set()
    folder = base / (bank + "_" + part + "_images")
    for i, line in enumerate(
        (base / (bank + "_" + part + "_gt.txt")).read_text().splitlines()
    ):
        name, y = line.split()
        if name in names or Path(name).name != name or not re.fullmatch("[0-9]+", y):
            raise ValueError("invalid annotation")
        names.add(name)
        with Image.open(folder / name) as im:
            gray = np.asarray(im.convert("L"))
        yield bank, i, gray, y
    if names != {p.name for p in folder.glob("*.png")}:
        raise ValueError("image inventory mismatch")


def vector(image):
    x = (
        cv2.resize(image, (32, 12), interpolation=cv2.INTER_AREA)
        .astype(np.float32)
        .ravel()
    )
    x -= x.mean()
    return x / max(np.linalg.norm(x), 1.0e-6)


def prepare(root, dest):
    dest.mkdir(parents=True, exist_ok=True)
    vectors, digests, ids, train = [], [], [], []
    for part in ("test", "train"):
        for bank in "ab":
            for b, i, image, y in rows(root, part, bank):
                vectors.append(vector(image))
                digests.append(
                    hashlib.sha256(str(image.shape).encode() + image.tobytes()).digest()
                )
                ids.append((part, b, i))
                if part == "train":
                    train.append((b, i, image, y))
    n = len(ids) - len(train)
    if (n, len(train)) != (6710, 5009):
        raise ValueError("expected official inventory")
    mat = np.stack(vectors)
    seen = set(digests[:n])
    flags, groups = Counter(), Counter()
    fingerprint = hashlib.sha256()
    keep = []
    for start in range(n, len(ids), 128):
        sim = mat[start : start + 128] @ mat.T
        for j, scores in enumerate(sim, start):
            b, i, im, y = train[j - n]
            if digests[j] in seen:
                reason = "exact"
            elif scores[:n].max() >= 0.97:
                reason = "near_test"
            elif j > n and scores[n:j].max() >= 0.97:
                reason = "near_train"
            else:
                reason = partition(y)
                groups[reason + "_" + b] += 1
                keep.append((reason, b, i, im, y))
            flags[reason] += 1
            seen.add(digests[j])
            fingerprint.update(digests[j] + reason.encode() + y.encode())
    for split in ("train", "dev", "cal", "lock"):
        sub = [r for r in keep if r[0] == split]
        # Avoid object arrays and pickle. Only local original row numbers are cached.
        np.savez(
            dest / (split + ".npz"), bank=[x[1] for x in sub], idx=[x[2] for x in sub]
        )
    return {
        "counts": flags,
        "by_source": groups,
        "fingerprint": fingerprint.hexdigest(),
        "threshold": 0.97,
        "official_test": n,
    }


def load(root, cache, split, source="ab"):
    if split == "test":
        return [x for b in source for x in rows(root, "test", b)]
    with np.load(cache / (split + ".npz"), allow_pickle=False) as d:
        keys = set(zip(d["bank"].tolist(), d["idx"].tolist()))
    return [x for b in source for x in rows(root, "train", b) if x[:2] in keys]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("cache", type=Path)
    args = p.parse_args()
    print(json.dumps(prepare(args.root, args.cache), indent=2))
