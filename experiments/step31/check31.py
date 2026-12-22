# 3. 실행만 하세요 · 마지막으로 저장된 my_split.py를 매번 새로 읽습니다.
import copy
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import sys
import types
import zipfile


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def page(i, w, t, f):
    return dict(id=i, writer=w, transaction=t, template=f, amount=30000)


def sample():
    return [page("A","W01","T01","F01"), page("B"," ｗ01 ","T02","F02"),
            page("C","W03","t02","F03"), page("D",None,"T04","Ｆ03"),
            page("E","F01","W01","T01"), page("F","W06","T06","F06")]


def check_groups(m, rows, expected):
    before = copy.deepcopy(rows)
    out = m.components(rows)
    require(rows == before, "입력을 수정했습니다.")
    require(isinstance(out,list) and all(isinstance(g,set) and g for g in out),
            "list 안에 비어 있지 않은 set을 넣으세요.")
    actual = [sorted(g) for g in out]
    require(sorted(actual) == sorted(sorted(g) for g in expected),
            "기대 그룹과 다릅니다. 실제 그룹 앞부분 " + str(actual[:5]))


def corpus():
    """고정된 합성 묶음을 먼저 만들고, 순서를 섞어 입력합니다."""
    rng = random.Random(3107)
    rows, bundles = [], []
    for n in range(160):
        k = f"{n:03}"
        ids = [f"unit-{k}-{j}" for j in range(4)]
        block = [page(ids[0],"a"+k,"t"+k,"f"+k), page(ids[1],"A"+k,"s"+k,"b"+k),
                 page(ids[2],"c"+k,"S"+k,"x"+k),page(ids[3],"d"+k,"v"+k,"X"+k)]
        if n % 10 == 0:
            del block[3]["writer"]
        rows.extend(block)
        bundles.append((ids, n % 10 == 0))
    rng.shuffle(rows)
    return rows, bundles


def exercise(m, ok):
    def step(title, fn):
        try:
            fn()
        except Exception as e:
            raise RuntimeError(f"{title}  →  {type(e).__name__}  {e}") from e
        ok.append(title)
        print("✓", title)

    def anchor_check():
        for i in range(160):
            key=f"unit-{i:03}-0"
            n=int(sha256(("credit31/v1/"+key).encode()).hexdigest()[:16],16)%100
            require(m.bucket(key)==("train" if n<70 else "dev" if n<80 else "cal" if n<85 else "lock"),"제공된 bucket 함수를 확인하세요.")
    def norm(pairs):
        for arg, expected in pairs:
            actual = m.normalize(arg)
            require(actual == expected, f"{arg!r}의 기대값은 {expected!r}, 실제값은 {actual!r}")
    step("A1 · 전각·대소문자·공백",lambda: norm([(" Ｗ０３ ","w03"),("Ab C","ab c"),("001","001"),("0","0"),("가","가")]))
    step("A2 · 결측·가짜 ID",lambda: norm([(x,None) for x in (None,False,12,[],{}, " ", " - ","미상","Ｎ／Ａ","NULL","unKnown","None")]))
    for field in ["writer","transaction","template"]:
        def direct():
            a,b = page("a","1","2","3"), page("b","4","5","6")
            a[field],b[field] = " Z ","ｚ"
            check_groups(m, [a,b], [{"a","b"}])
        step("B · 단일 연결 "+field,direct)
    step("B · 필드 간 동명 코드 및 동일 금액",lambda:check_groups(m,[sample()[0],sample()[4],sample()[5]],["A","E","F"]))
    step("B · A—B—C—D 연쇄와 단독 페이지",lambda:check_groups(m,sample()[::-1],["ABCD","E","F"]))
    step("B · 미상끼리 연결 금지",lambda:check_groups(m,[page("A",None,"1","2"),page("B","unknown","3","4"),{"id":"C"}],["A","B","C"]))
    def invalid():
        for rows in [[{"id":"P"},{"id":"P"}], [{}], [{"id":""}], [{"id":"  "}], [{"id":31}], [{"id":" a"}]]:
            try:
                m.split_pages(rows)
            except ValueError:
                continue
            raise AssertionError("중복·잘못된 ID는 ValueError로 거부하세요.")
    step("C · 비어 있는 입력",lambda:require(m.split_pages([])=={}, "빈 목록의 결과는 {}입니다."))
    step("C · 중복·누락 ID",invalid)
    def missing():
        for field in ["writer","transaction","template"]:
            for missing_value in ["missing-key",None,"Ｎ／Ａ","   "]:
                rows = [page("p","1","2","3"),page("q","1","2","3"),page("r","4","5","6")]
                if missing_value == "missing-key":
                    del rows[1][field]
                else:
                    rows[1][field] = missing_value
                actual=m.split_pages(rows)
                require(actual == {"p":"quarantine","q":"quarantine","r":m.bucket("r")},f"{field}이 미상인 경우, 해당 그룹만 격리하세요.")
    step("C · 결측 그룹 격리",missing)
    def chain():
        rows = sample()
        d = m.split_pages(rows)
        require(d == dict(A="quarantine",B="quarantine",C="quarantine",D="quarantine",E=m.bucket("E"),F=m.bucket("F")), "D와 연결된 A·B·C까지 격리하세요.")
        rows[3]["writer"]="W04"
        d=m.split_pages(rows)
        require(all(d[i]==m.bucket("A") for i in "ABCD"),"그룹의 최소 페이지 ID를 기준으로 배정하세요.")
    step("C · 간접 연결 전체의 격리·복구",chain)
    def giant():
        same=[page(str(i),str(i),str(i),"form") for i in range(1200)]
        require(m.split_pages(same)=={str(i):m.bucket("0") for i in range(1200)}, "같은 양식이면 비율을 맞추려고 나누지 마세요.")
    step("C · 양식 하나에 연결된 1,200장",giant)
    step("제공 코드 · 고정 배정 기준",anchor_check)
    rows, bundles=corpus()
    before=copy.deepcopy(rows)
    step("통합 · 섞인 160묶음 복원",lambda:check_groups(m,rows,[ids for ids,_ in bundles]))
    expected={i:("quarantine" if hold else m.bucket(ids[0])) for ids,hold in bundles for i in ids}
    def audit():
        actual = m.split_pages(rows)
        require(rows==before,"원본을 변경했습니다.")
        require(isinstance(actual,dict) and actual.keys()==expected.keys(),"페이지가 누락되거나 추가됐습니다.")
        for i in expected:
            require(actual[i]==expected[i],f"{i} 배정 오류. 기대 {expected[i]}, 실제 {actual[i]}")
    step("통합 · 640장 배정 및 원본 보존",audit)
    def permute():
        for seed in (0,31,2026):
            mixed=copy.deepcopy(rows)
            random.Random(seed).shuffle(mixed)
            require(m.split_pages(mixed)==expected,"입력 순서에 따라 배정이 달라졌습니다.")
    step("통합 · 서로 다른 세 순서에서 같은 결과",permute)
    assigned=m.split_pages(copy.deepcopy(rows))
    require(assigned==expected,"반복 실행 결과가 달라졌습니다.")
    leakage=sum(len({assigned[i] for i in ids})>1 for ids,_ in bundles)
    require(leakage==0,"같은 그룹이 여러 구간에 걸쳐 있습니다.")
    return dict(pages=len(rows), groups=len(bundles), crossed_groups=leakage,
                pages_by_split=dict(sorted(Counter(assigned.values()).items())),
                groups_by_split=dict(sorted(Counter(assigned[ids[0]] for ids,_ in bundles).items())))


def run31():
    root=Path.cwd() if "__file__" not in globals() else Path(__file__).resolve().parent
    file=root/"my_split.py"
    if not file.is_file():
        file=root/"credit31"/"my_split.py"
    if not file.is_file():
        print("2번 셀의 %%writefile 줄부터 실행하세요. Mac에서는 my_split.py 위치를 확인하세요.")
        return False
    code=file.read_bytes()
    digest=sha256(code).hexdigest()
    print("검사 파일",file,"· 코드",digest[:8])
    m=types.ModuleType("my_split")
    ok=[]
    try:
        exec(compile(code,str(file),"exec"),m.__dict__)
        summary=exercise(m,ok)
    except Exception as e:
        print(f"\n{len(ok)}개 통과 후 중단 · {e}")
        print("해당 함수를 고치고 2번 → 3번을 다시 실행하세요. 이번 실행에서는 ZIP을 만들지 않았습니다.")
        return False
    report=dict(stage=31,base="9060f18",synthetic=True,source_sha256=digest,checks=ok,**summary)
    dest=root/("split31-local-"+digest[:8]+".zip")
    tmp=dest.with_suffix(".tmp")
    checker=Path(__file__).read_bytes() if "__file__" in globals() else _checker31.encode("utf-8")
    with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("credit31/my_split.py",code)
        z.writestr("validation.json",json.dumps(report,ensure_ascii=False,indent=2))
        z.writestr("check31.py",checker)
    with zipfile.ZipFile(tmp) as z:
        require(z.testzip() is None and z.read("credit31/my_split.py")==code,"압축 검사 실패")
    tmp.replace(dest)
    print(f"\n{len(ok)}개 검사 통과 · 640장 · 160그룹 · 분할 경계를 넘은 그룹 {summary['crossed_groups']}개")
    print("페이지별 배정",summary["pages_by_split"])
    print("합성 메타데이터 검사입니다. 국내 금융 문서 OCR 성능을 측정하지 않았습니다.")
    print("제출할 ZIP",dest)
    if "__file__" not in globals():
        from IPython.display import FileLink, display
        display(FileLink(dest.name))
    return True


if __name__=="__main__":
    passed31=run31()
    if "__file__" in globals() and not passed31:
        sys.exit(1)
