"""Prepare a public packet locally. Human starts are frozen before replay is opened."""

import hashlib, json, sys
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import quote
from audit55 import spec, R, rows


def source(d, cache):
    if cache is not None:
        return cache.read_bytes()
    target = quote(d["url"], safe=":/%?&=()_-.")
    with urlopen(target, timeout=35) as r:
        return r.read(12000001)


def prepare(i, dest, cache=None):
    import fitz

    s = spec()
    with fitz.open() as pdf:
        for key in s["packets"][i - 1]:
            d = s["docs"][key]
            raw = source(d, cache / key if cache else None)
            if hashlib.sha256(raw).hexdigest() != d["sha256"]:
                raise ValueError("source changed")
            with fitz.open(stream=raw, filetype="pdf") as f:
                if f.page_count != d["pages"]:
                    raise ValueError("page count")
                for p in f:
                    # Render only. No source bookmarks, form widgets or active links.
                    box = p.rect
                    scale = min(1600 / box.width, 2100 / box.height)
                    img = p.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY)
                    pdf.new_page(width=box.width, height=box.height).insert_image(
                        box, stream=img.tobytes("jpg", jpg_quality=83)
                    )
        data = pdf.tobytes()
    with dest.open("xb") as f:
        f.write(data)
    return len(data)


def compare(i, starts, folder):
    s = spec()
    p = 1
    gold = []
    for key in s["packets"][i - 1]:
        if p != 1:
            gold.append(p)
        p += s["docs"][key]["pages"]
    if any(type(n) != int or not 2 <= n < p for n in starts) or starts != sorted(set(starts)):
        raise ValueError("올림차순으로 2쪽부터 마지막 쪽 사이의 번호만 입력하세요.")
    path = folder / f"answer-{i}.json"
    with path.open("x", encoding="utf8") as f:
        json.dump(dict(packet=i, starts=starts), f)
    rec = rows(R / "repeat.jsonl")[i - 1]
    return {
        "내 판단": starts,
        "기준": gold,
        **{
            v: [j for j, d in enumerate(rec[m], 2) if d["split"]]
            for m, v in [("before", "53.1"), ("middle", "54"), ("after", "55")]
        },
    }


if __name__ == "__main__":
    if (
        len(sys.argv) != 3
        or sys.argv[1] not in ("prepare", "compare")
        or sys.argv[2] not in ("2", "3", "4")
    ):
        raise SystemExit("manual55.py prepare|compare 2|3|4")
    i = int(sys.argv[2])
    folder = Path("local/manual")
    folder.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "prepare":
        dest = folder / f"packet-{i}.pdf"
        prepare(i, dest)
        print(dest)
    else:
        starts = list(
            map(
                int,
                input(
                    "1쪽을 제외하고 새 문서가 시작하는 쪽을 공백으로 구분하세요. 없으면 Enter > "
                ).split(),
            )
        )
        for k, v in compare(i, starts, folder).items():
            print(k, v)
