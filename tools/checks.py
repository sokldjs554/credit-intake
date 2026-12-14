from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import csv, io, json, platform, runpy, zipfile

REV = "730cea152f4f9bff64771cd9986d697372fdfb7c"
SHA = {
    "mono/train": "e7ba8663cd0e108f761481beaf4f656bbf59bf85cd279731a6b97360bab50f3c",
    "poly/train": "c9be53a170a5476e17f32041799794a69985dcd52a229600c89028d9bf55a8e8",
    "mono/validation": "8f97397734e9df4be141aa0464af42297b80d648309a41c4e43ce8d7b0cbefa1",
    "poly/validation": "22ac7d9f7bb8c7bce1396f4dc5e60b8f4c0910a783b9dc3c3626f58b2553c441",
}

def digest(b):
    return sha256(b).hexdigest()

def example(items):
    # items 원소는 (원본 문서 ID, 종류, 쪽수)
    out = []
    for doc, kind, length in items:
        for ordinal in range(1, length+1):
            out.append(dict(pos=len(out)+1, key=digest(f"{doc}|{ordinal}".encode())[:16],
                            doc=doc, kind=kind))
    return out

DEMO = example([("A","letter",1),("B","letter",4),("C","letter",3)])

def raises_value(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return True
    return False

def check(user):
    make, count, guard = [user[k] for k in ("make_pairs","count_pairs","check_split")]
    a = deepcopy(DEMO)
    m = example([("P","application",2),("Q","tax",1)])
    expected = [(a[i]["key"],a[i+1]["key"],v,"same_type" if v else "continue")
                for i,v in enumerate([1,0,0,0,1,0,0])]
    mixed = [(m[0]["key"],m[1]["key"],0,"continue"),
             (m[1]["key"],m[2]["key"],1,"cross_type")]
    unsorted = a[3:] + a[:3]
    before = deepcopy(unsorted)
    repeated = [("x","y",0,"continue"),("y","x",1,"same_type"),("x","y",0,"continue")]
    tests = [
        ("빈 입력", lambda: make([])==[]),
        ("한 쪽", lambda: make(a[:1])==[]),
        ("8쪽 · 같은 종류의 새 문서", lambda: make(deepcopy(a))==expected),
        ("종류 변경과 이어짐 구분", lambda: make(deepcopy(m))==mixed),
        ("순서 복원과 원본 보존", lambda: make(unsorted)==expected and unsorted==before),
        ("중복 쪽 번호 거부", lambda: raises_value(make, [a[0],a[0]])),
        ("중간 쪽 번호 누락 거부", lambda: raises_value(make, [a[0],a[2]])),
        ("시작 쪽 번호 검사", lambda: raises_value(make, [a[1]])),
        ("방향별 중복 집계", lambda: count(repeated.copy())=={("x","y"):2,("y","x"):1}),
        ("빈 집계", lambda: count([])=={}),
        ("원본 ID 교집합 거부", lambda: raises_value(guard, ["a","b"],["b","c"])),
        ("집합 내부 반복 허용", lambda: guard(["a","a"],["b"]) is None),
        ("묶음 간 경계 생성 금지", lambda: count(make(a)+make(m))=={x[:2]:1 for x in expected+mixed}),
    ]
    passed, problems = [], []
    for name, fn in tests:
        try:
            if fn():
                passed.append(name)
            else:
                problems.append(f"{name} · 반환값을 확인하세요.")
        except Exception as e:
            problems.append(f"{name} · {type(e).__name__} {str(e)[:125]}")
    print(f"검사 {len(passed)}/{len(tests)} 통과")
    if problems:
        raise AssertionError("셀 2를 수정해 다시 실행한 뒤 셀 3을 실행하세요.\n"+"\n".join(problems))
    print("8쪽 예제의 새 문서 시작 쪽", [i for i,x in enumerate(make(a),2) if x[2]])
    return passed

def fixtures():
    # 모두 가상 묶음. 실제 PDF 분석이나 전산 검증이 아니다.
    normal=[("A","application",3),("B","business",1),("C","financial",4),
            ("D","tax",1),("E","account",4)]
    cases=[]
    for prefix in ("r1","r2"):
        variants=[normal,normal[:1]+[("F","application",2)]+normal[1:],
                  normal[:3]+normal[4:],normal[:3]+[("G","tax",1)]+normal[3:],
                  normal[2:3],normal[::-1]]
        for variant in variants:
            cases.append(example([(prefix+n,k,c) for n,k,c in variant]))
    return cases

def summarize(user, groups):
    pairs=[]
    checks=Counter()
    for pages in groups:
        output=user["make_pairs"](pages)
        if len(output)!=len(pages)-1:
            raise AssertionError("한 묶음에서 N-1개의 인접 쌍이 필요합니다.")
        for i,x in enumerate(output,1):
            l,r=pages[i-1],pages[i]
            if x[:2]!=(l["key"],r["key"]) or x[2]!=int(l["doc"]!=r["doc"]):
                raise AssertionError(f"묶음 내 {i}쪽과 다음 쪽의 키 또는 라벨 오류")
            checks[x[3]]+=1
        pairs.extend(output)
    counts=user["count_pairs"](pairs.copy())
    if counts!=Counter(p[:2] for p in pairs):
        raise AssertionError("고유 쌍과 등장 횟수를 다시 확인하세요.")
    return dict(packets=len(groups), pairs=len(pairs), unique=len(counts),
                max_repeat=max(counts.values()), labels=dict(checks))

def public_data(user):
    by_split=defaultdict(list)
    detail={}
    for name,expected in SHA.items():
        strategy,split=name.split("/")
        url=f"https://huggingface.co/datasets/amazon/doc_split/resolve/{REV}/datasets/{strategy}_seq/small/{split}.csv"
        print("목록 확인 중", name, flush=True)
        with urlopen(url,timeout=90) as f:
            buf=f.read()
        if digest(buf)!=expected:
            raise ValueError("DocSplit 목록이 변경됐습니다. 이전 해시와 다른 파일로는 진행하지 않습니다.")
        packets=defaultdict(list)
        for row in csv.DictReader(io.StringIO(buf.decode("utf-8"))):
            doc=digest(row["original_doc_name"].encode())
            ordinal=int(row["local_doc_id_page_ordinal"])
            key=digest(f"{doc}|{ordinal}".encode())
            packets[row["parent_doc_name"]].append(dict(pos=int(row["page"]),key=key,
                doc=doc,kind=row["doc_type"],ordinal=ordinal))
        for pages in packets.values():
            pages.sort(key=lambda x:x["pos"])
            for i,x in enumerate(pages):
                if (x["ordinal"]==1)!=(i==0 or x["doc"]!=pages[i-1]["doc"]):
                    raise ValueError("원본의 페이지 순서와 경계가 맞지 않습니다.")
        detail[name]=summarize(user, list(packets.values()))
        by_split[split].extend(packets.values())
    ids={k:{p["doc"] for g in v for p in g} for k,v in by_split.items()}
    user["check_split"](list(ids["train"]),list(ids["validation"]))
    if ids["train"] & ids["validation"]:
        raise ValueError("학습과 검증 사이에 원본 이름 중복이 있습니다.")
    for k,gs in by_split.items():
        detail[k]=summarize(user,gs)
        detail[k]["source_names"]=len(ids[k])
    for k,expected in {"train":(519,33811),"validation":(191,6637)}.items():
        if (detail[k]["source_names"],detail[k]["unique"])!=expected:
            raise AssertionError(f"{k} 집계가 예상과 다릅니다. {detail[k]}")
    return detail

def run_stage(use_public=False):
    root=Path.cwd()
    src=root/"pairs_stage01.py"
    if not src.is_file():
        raise FileNotFoundError("셀 2를 먼저 실행하세요. 세션을 초기화했다면 편집한 노트북에서 셀 1부터 실행하세요.")
    code=src.read_bytes()
    if any(line.lstrip().startswith(b"raise NotImplementedError") for line in code.splitlines()):
        print("아직 빈 함수가 있습니다. 셀 2에서 세 함수의 본문을 작성하고 셀 2와 3을 다시 실행하세요.")
        return
    user=runpy.run_path(str(src))
    passed=check(user)
    generated=summarize(user,fixtures())
    print("가상 묶음",generated)
    record=dict(stage="page-pairs-v1",python=platform.python_version(),source_sha256=digest(code),
                tests=passed,synthetic=generated,docsplit=None)
    if use_public:
        record["docsplit"]=dict(revision=REV,sha256=SHA,counts=public_data(user))
        for k in ("train","validation"):
            print(k,record["docsplit"]["counts"][k])
    if src.read_bytes()!=code:
        raise ValueError("실행 중 작성 파일이 변경됐습니다. 다시 실행하세요.")
    tag="docsplit" if use_public else "local"
    location=root/"stage01"/"data"
    location.mkdir(exist_ok=True,parents=True)
    (location/"pairs.py").write_bytes(code)
    dest=root/f"page-pairs-{tag}-{digest(code)[:8]}.zip"
    with zipfile.ZipFile(dest.with_suffix(".tmp"),"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("data/pairs.py",code)
        z.writestr("validation.json",json.dumps(record,ensure_ascii=False,indent=2))
    dest.with_suffix(".tmp").replace(dest)
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None and digest(z.read("data/pairs.py"))==record['source_sha256']
    print("완료 · 이번 실행에서 나온 파일",dest)
    print("직접 작성한 코드와 검사 결과만 포함합니다. 업로드 전 코드에 개인 정보나 토큰이 없는지 확인하세요.")
    try:
        from IPython.display import FileLink, display
        display(FileLink(dest.name))
    except ImportError:
        pass
    return dest
