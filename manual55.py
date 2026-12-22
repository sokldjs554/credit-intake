"""Prepare a public packet locally. Human starts are frozen before replay is opened."""

import hashlib, json, sys, tempfile, os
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


def reuse(i, dest):
    import fitz

    s = spec()
    count = sum(s["docs"][key]["pages"] for key in s["packets"][i - 1])
    if dest.is_symlink() or not dest.is_file():
        raise ValueError("일반 PDF 파일인지 확인하세요.")
    try:
        with fitz.open(dest) as pdf:
            if not pdf.is_pdf or pdf.needs_pass or pdf.is_repaired or len(pdf) != count:
                raise ValueError
            for page in pdf:
                if not page.get_images() or page.get_links():
                    raise ValueError
                page.get_pixmap(matrix=fitz.Matrix(0.1, 0.1))
    except Exception as exc:
        raise ValueError(
            f"기존 파일의 구조 또는 쪽수가 다릅니다. 원본을 보존했습니다. {dest.name}을 다른 이름으로 옮긴 뒤 다시 실행하세요."
        ) from exc
    print(f"기존 PDF 재사용 · {count}쪽 · 구조 검사만 완료 · 다운로드 없음")
    return dest.stat().st_size


def prepare(i, dest, cache=None):
    import fitz

    if dest.exists() or dest.is_symlink():
        return reuse(i, dest)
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
    # Publish a fully written file without clobbering a concurrent run.
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
        temp = Path(f.name)
    try:
        temp.write_bytes(data)
        try:
            os.link(temp, dest)
        except FileExistsError:
            return reuse(i, dest)
    finally:
        temp.unlink(missing_ok=True)
    print("새 PDF 생성 완료")
    return len(data)


def compare(i, starts, folder):
    s = spec()
    p = 1
    gold = []
    for key in s["packets"][i - 1]:
        if p != 1:
            gold.append(p)
        p += s["docs"][key]["pages"]
    path = folder / f"answer-{i}.json"
    saved = starts is None
    if saved:
        answer = json.loads(path.read_bytes())
        if type(answer) != dict or answer.get("packet") != i or type(answer.get("starts")) != list:
            raise ValueError("기존 답안 형식이 다릅니다. 첫 답을 보존했습니다.")
        starts = answer["starts"]
    if any(type(n) != int or not 2 <= n < p for n in starts) or starts != sorted(set(starts)):
        raise ValueError("올림차순으로 2쪽부터 마지막 쪽 사이의 번호만 입력하세요.")
    if not saved:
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


def main():
    if (
        len(sys.argv) != 3
        or sys.argv[1] not in ("prepare", "compare")
        or sys.argv[2] not in ("2", "3", "4")
    ):
        raise SystemExit("manual55.py prepare|compare 2|3|4")
    i = int(sys.argv[2])
    folder = Path(__file__).resolve().parent / "local/manual"
    folder.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "prepare":
        dest = folder / f"packet-{i}.pdf"
        prepare(i, dest)
        print(dest)
    else:
        if (folder / f"answer-{i}.json").exists():
            print("첫 답안 재사용 · 새 입력 없음")
            starts = None
        else:
            starts = list(
                map(
                    int,
                    input(
                        "1쪽을 제외하고 새 문서가 시작하는 쪽을 공백으로 구분하세요. 없으면 Enter > "
                    ).split(),
                )
            )
        try:
            results = compare(i, starts, folder)
        except FileExistsError:
            results = compare(i, None, folder)
        for k, v in results.items():
            print(k, v)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, EOFError, ImportError) as exc:
        raise SystemExit(f"확인 필요 · {exc}") from None
