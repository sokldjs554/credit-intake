import random
import platform
import json
import runpy
import zipfile
from pathlib import Path
from collections import Counter
from hashlib import sha256


def verify_sampling(pairs_module, student, groups):
    unique, sample = student["unique_train"], student["sample_batch"]
    raw = [p for group in groups for p in pairs_module["make_pairs"](group)]
    assert len(raw) == 130 and len(pairs_module["count_pairs"](raw)) == 44
    expected = list(dict.fromkeys(raw))
    before = raw.copy()
    a = ("a", "b", 1, "same_type")
    b = ("b", "a", 1, "same_type")
    pool = expected.copy()
    rng_state = random.getstate()

    def rejects(fn, *args):
        try:
            fn(*args)
        except ValueError:
            return True
        return False

    def valid(batch, n):
        return (isinstance(batch, list) and len(batch) == len(set(batch)) == n
                and set(batch).issubset(expected)
                and Counter(x[3] for x in batch) ==
                {"continue": n//2, "same_type": n//4, "cross_type": n//4})

    tests = [
        ("빈 목록", lambda: unique([]) == []),
        ("순서와 방향", lambda: unique([b,a,b,a]) == [b,a]),
        ("경계 충돌", lambda: rejects(unique, [a,b,("a","b",0,"same_type")])),
        ("유형 충돌", lambda: rejects(unique, [a,b,("a","b",1,"cross_type")])),
        ("가상 묶음 중복 제거", lambda: unique(raw) == expected and raw == before),
        ("잘못된 배치 크기", lambda: all(rejects(sample, pool, n, 5) for n in [0,-4,5,True,4.0])),
        ("표본 부족", lambda: rejects(sample, pool, 20, 5) and rejects(sample, [], 4, 5)),
        ("중복 없는 2대1대1", lambda: all(valid(sample(pool,n,7),n) for n in [4,8,12,16])),
        ("같은 시드 재현", lambda: sample(pool,12,3) == sample(pool,12,3)),
        ("다른 시드와 섞기", lambda: len({tuple(p[3] for p in sample(pool,12,i)) for i in range(8)})>1),
        ("입력 및 전역 난수 보존", lambda: pool == expected and random.getstate() == rng_state),
    ]
    passed, failures = [], []
    for label, test in tests:
        try:
            if test():
                passed.append(label)
            else:
                failures.append(label)
        except Exception as e:
            failures.append(f"{label} · {type(e).__name__} {str(e)[:100]}")
    print(f"검사 {len(passed)}/{len(tests)} 통과")
    if failures:
        raise AssertionError("셀 2 수정 후 2, 3을 다시 실행하세요.\n" + "\n".join(failures))
    cleaned = unique(raw)
    batch = sample(cleaned, 8, 14)
    assert valid(batch,8)
    counts = {}
    for key, rows in [("raw", raw), ("unique", cleaned), ("batch", batch)]:
        counts[key] = dict(Counter(p[3] for p in rows))
        print(key, len(rows), counts[key])
    return passed, counts


def save_sampling(src, prior, pair_digest, groups):
    code = src.read_bytes()
    if any(line.lstrip().startswith(b"raise NotImplementedError") for line in code.splitlines()):
        print("두 함수를 작성하고 셀 2와 3을 다시 실행하세요.")
        return
    tests, counts = verify_sampling(prior, runpy.run_path(str(src)), groups)
    digest = sha256(code).hexdigest()
    record = dict(stage="sampling-v1", python=platform.python_version(), source_sha256=digest,
                  pairs_sha256=pair_digest, tests=tests, synthetic=counts, seed=14)
    dest = src.parent / f"sampling-local-{digest[:8]}.zip"
    with zipfile.ZipFile(dest.with_suffix(".tmp"),"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("data/sampling.py",code)
        z.writestr("validation.json",json.dumps(record,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(dest.with_suffix(".tmp")) as z:
        assert z.testzip() is None and z.read("data/sampling.py")==code
    dest.with_suffix(".tmp").replace(dest)
    print("이번 실행에서 나온 파일",dest)
    from IPython.display import FileLink, display
    display(FileLink(dest.name))
