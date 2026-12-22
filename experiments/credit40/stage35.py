"""Development only, no network or row export. Run with the stage 33 interpreter."""
import hashlib, json, io, os, sys, time, statistics
from pathlib import Path
from collections import Counter, defaultdict
from contextlib import ExitStack
from time import perf_counter

import numpy as np
from PIL import Image
import credit33 as src
from compare_local import frozen, read_pair, sha
from credit29.reader import sequence_score
from my_policy32 import choose, measure, accept, candidates

M, L = Path("run/models"), Path("run/logs")
N, CAP, BP = 200, 55, 100
METHODS = ("noise","res","review","pad","vote","policy35")
RULE = "v1.0|noise original + gray p95 border h*.08 and h*.16|vote 2/3 else original|second CTC score|strict >"
def select(reads):
    """Never calculate a new number. When split three ways preserve the original."""
    group = defaultdict(list)
    for s, score in reads:
        if s:
            group[s].append(score)
    for s, values in group.items():
        if len(values) >= 2:
            return s, True, sorted(values, reverse=True)[1]
    return reads[0][0], False, -1.

def infer(nets, threshold, gray):
    t = perf_counter()
    first = nets["noise"].read(gray)
    base_ms = (perf_counter()-t)*1000
    ink = int(np.percentile(gray,95))
    reads = [(first[0],sequence_score(first[2],first[0]))]
    for ratio in [.08,.16]:
        border = max(1,round(gray.shape[0]*ratio))
        if len(reads)==2:
            border = max(prev+1,border)
        prev = border
        start = perf_counter()
        padded = np.pad(gray,border,constant_values=ink)
        x = nets["noise"].read(padded)
        if len(reads)==1:
            pad_ms = (perf_counter()-start)*1000
        reads.append((x[0],sequence_score(x[2],x[0])))
    value,same,score = select(reads)
    vote_ms = (perf_counter()-t)*1000
    a,b,q,agreed,ms = read_pair(nets,gray)
    result = {"noise":(first[0],base_ms),"pad":(reads[1][0],pad_ms),
              "res":(a[0],a[3]),"review":(a[0] if accept(agreed,q,threshold) else "",ms),
              "vote":(value,vote_ms)}
    return result,same,score

def pages(paths):
    seen = set()
    with ExitStack() as stack:
        ims,read = src.inventory(paths[0],"image",stack)
        labs,label = src.inventory(paths[1],"label",stack)
        src.require(ims and ims.keys()==labs.keys(),"VS와 VL 쌍을 확인하세요.")
        keys = sorted(ims,key=lambda k:hashlib.sha256(("credit35-v1/"+k).encode()).digest())
        for i,k in enumerate(keys,1):
            raw = read(ims[k])
            wh = src.size(raw)
            boxes = list(src.regions(json.loads(label(labs[k]).decode("utf-8-sig")),"71301",k,wh,{}))
            with Image.open(io.BytesIO(raw),formats=["PNG","JPEG"]) as im:
                src.require(im.size==wh and im.n_frames==1,"크기 또는 프레임 오류")
                page = im.convert("L")
            digest = hashlib.sha256(str(wh).encode()+page.tobytes()).digest()
            src.require(digest not in seen,"중복 페이지가 있습니다.")
            seen.add(digest)
            if i==1 or i%100==0:
                print("페이지",i,"/",len(ims),flush=True)
            yield page,[(box,y) for box,txt,_ in boxes if 2<=len(y:=src.number(txt))<=8]

def state(s,y):
    return "hold" if not s else "correct" if s==y else "wrong"

def report(count,ms):
    passed = count["correct"]+count["wrong"]
    n = passed+count["hold"]
    return dict(n=n,correct=count["correct"],wrong=count["wrong"],hold=count["hold"],
                risk=count["wrong"]/passed if passed else None,cer=count["edits"]/count["chars"],
                p50_ms=round(statistics.median(ms),4))

def run(stream,nets,review):
    cal,dev = [],[]
    split,all_counts = Counter(),defaultdict(Counter)
    t = None
    for page,boxes in stream:
        if not boxes:
            continue
        calibration = len(cal)<N
        split["cal_pages" if calibration else "dev_pages"]+=1
        for box,y in boxes:
            out,same,score = infer(nets,review,np.asarray(page.crop(box)))
            for name,(s,_) in out.items():
                all_counts[name][state(s,y)] += 1
            v,ms = out["vote"]
            if calibration:
                if len(cal)<N:
                    cal.append(dict(same=same,score=score,exact=v==y))
                else:
                    split["excluded_boundary_cells"]+=1
                continue
            start = perf_counter()
            s = v if accept(same,score,t) else ""
            out["policy35"]=(s,ms+(perf_counter()-start)*1000)
            # Only outcomes and costs survive this call. Never store recognition strings.
            dev.append(("2-3" if len(y)<=3 else "4-5" if len(y)<=5 else "6-8",
                        len(y),{k:(state(h,y),src.edits(y,h),cost) for k,(h,cost) in out.items()}))
        if calibration and len(cal)==N:
            t = choose(cal,BP,CAP)
            print("보정 200칸 고정 · 정책 가능",t is not None,flush=True)
    src.require(len(cal)==N and dev,"보정 또는 별도 개발 페이지가 부족합니다.")
    timings,totals,changes = defaultdict(list),defaultdict(Counter),defaultdict(Counter)
    for bucket,length,row in dev:
        for k,(decision,edits,ms) in row.items():
            for group in ["all",bucket]:
                key = group+"/"+k
                totals[key].update([decision])
                totals[key]["chars"]+=length
                totals[key]["edits"]+=edits
                timings[key].append(ms)
        for before,after in [("noise","vote"),("vote","policy35"),("noise","policy35"),("res","noise")]:
            changes[before+"_to_"+after][row[before][0]+"_"+row[after][0]]+=1
    metrics = {k:report(v,timings[k]) for k,v in totals.items()}
    a,b = (metrics["all/"+k] for k in ("noise","vote"))
    gate = metrics["all/policy35"]
    risk_ok = gate["risk"] is not None and gate["wrong"]*10000<=BP*(gate["n"]-gate["hold"])
    cap_ok = gate["hold"]*N<=CAP*gate["n"]
    u = choose(cal,BP,N)
    return dict(scope="71301 development only",registration=False,independent=False,
        cal=dict(n=N,cap=CAP,bp=BP,threshold=t,feasible=t is not None,at_threshold=measure(cal,t),
                 min_holds_at_1pct=measure(cal,u)["hold"] if u is not None else None),
        split=split,dev_n=len(dev),metrics=metrics,transitions=changes,all_before_gate=all_counts,
        vote_improved=b["correct"]>a["correct"] and b["wrong"]<=a["wrong"],
        dev_limits_met=risk_ok and cap_ok)

def main():
    os.umask(0o077)
    src.require(sha(Path("my_policy32.py"))=="ccb15a82dae42b2ff57f7e058834acb7269b7383b0dfc821117c38eaf4b54508","32단계 코드 확인 필요")
    pin = sha(L/"freeze.json")
    src.require(json.loads((L/"paired.json").read_text())["freeze"]==pin,"33단계 모델 기록 확인 필요")
    policy,nets = frozen(M,L)
    src.require(policy["models"]["noise"]["sha256"]=="02d207d89b6512fd243f01fa58192734aa6209e120d8b0e97db70e236c65d0d6","noise 모델 확인 필요")
    paths = src.find_pair(Path.home()/"Downloads","71301",pick="--auto" not in sys.argv)
    r = run(pages(paths),nets,policy["threshold"])
    src.require(sha(L/"freeze.json")==pin,"33단계 기록이 변경됐습니다.")
    r.update(rule=RULE,model_freeze_sha=pin,code_sha=sha(Path(__file__)),stage=35)
    dest = Path.home()/"credit33-results"
    dest.mkdir(mode=0o700,parents=True,exist_ok=True)
    path = dest/("development-35-"+str(time.time_ns())+".json")
    with path.open("x") as f:
        json.dump(r,f,indent=2,allow_nan=False)
    print("35단계 · 개발용 · 보정 200칸 제외",r["dev_n"],"칸",dict(r["split"]))
    print("보정 가능",r["cal"]["feasible"],"· 1% 이내 최소 보류",r["cal"]["min_holds_at_1pct"])
    for k in METHODS:
        v = r["metrics"]["all/"+k]
        risk = "미정의" if v["risk"] is None else format(v["risk"],".2%")
        print(k,"정답",v["correct"],"오기입",v["wrong"],"보류",v["hold"],"통과 중 오류",risk,
              "CER",format(v["cer"],".2%"),"p50 ms",v["p50_ms"])
    print("noise → vote",dict(r["transitions"]["noise_to_vote"]))
    print("원시 판독 개선",r["vote_improved"],"· 검수 조건 충족",r["dev_limits_met"])
    print("전체 noise 대조",dict(r["all_before_gate"]["noise"]))
    print("로컬 집계 · ~/credit33-results/"+path.name)

if __name__=="__main__":
    try:
        main()
    except src.Stop as e:
        sys.exit("검사 중단 · "+str(e))
    except Exception as e:
        sys.exit("검사 미완료 · "+type(e).__name__+" · 원본, 개인 경로 및 키는 공유하지 마세요.")
