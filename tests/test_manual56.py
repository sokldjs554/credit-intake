import sys
import pytest
import fitz
import manual55 as m


def test_reuse_without_network(tmp_path, monkeypatch):
    path = tmp_path / "packet-3.pdf"
    with fitz.open() as f:
        for _ in range(16):
            page = f.new_page()
            page.insert_image(page.rect, stream=b"P5\n2 2\n255\n" + bytes((0, 255, 177, 91)))
        f.save(path)
    before = path.read_bytes()
    monkeypatch.setattr(m, "source", lambda *_: pytest.fail("network"))
    for _ in range(3):
        assert m.prepare(3, path) == len(before)
        assert path.read_bytes() == before
    with pytest.raises(ValueError):
        m.prepare(2, path)
    path.write_bytes(b"broken")
    with pytest.raises(ValueError):
        m.prepare(3, path)
    assert path.read_bytes() == b"broken"


def test_compare_reuse(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "__file__", str(tmp_path / "manual55.py"))
    monkeypatch.setattr(sys, "argv", ["manual55.py", "compare", "3"])
    answers = iter(["2 4"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    m.main()
    answer = tmp_path / "local/manual/answer-3.json"
    first = answer.read_bytes()
    m.main()
    assert answer.read_bytes() == first
    assert m.compare(3, None, answer.parent)["내 판단"] == [2, 4]
