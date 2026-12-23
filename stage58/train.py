"""Fit only on 52–55. Do not learn from any 56–58 page."""

from pathlib import Path
import torch, json, hashlib
from stage56.train import build
from stage56.model import network
from stage57.train import documents, train
from audit57 import R


def save(folder, name, bundle, log):
    for i, (mu, sd, net) in enumerate(bundle):
        torch.save(dict(mu=mu, sd=sd, net=net.state_dict()), folder / f"{name}-{i}.pt")
    (folder / (name + ".json")).write_text(json.dumps(log, indent=1))


def load(folder, name):
    log = json.loads((folder / (name + ".json")).read_bytes())
    if [m["seed"] for m in log["models"]] != [56, 156, 256]:
        raise ValueError("incomplete model")
    bundle = []
    for i, entry in enumerate(log["models"]):
        s = torch.load(folder / f"{name}-{i}.pt", map_location="cpu", weights_only=True)
        net = network(log["shape"][1])
        net.load_state_dict(s["net"])
        digest = hashlib.sha256()
        for t in (s["mu"], s["sd"], *net.parameters()):
            digest.update(t.detach().numpy().tobytes())
        if digest.hexdigest() != entry["digest"]:
            raise ValueError("changed weights")
        bundle.append((s["mu"], s["sd"], net.eval()))
    return bundle


def fit(root, folder, prior=None):
    folder.mkdir(parents=True, exist_ok=False)
    old = json.loads((R / "test-fit.json").read_bytes())
    if prior is None:
        prior, log = build(root / "52", root / "53")
        if log != old["prior"]:
            raise ValueError("baseline drift")
    save(folder, "m56", prior, old["prior"])
    data = documents(root, True)
    first = list(data.values())[:134]
    net, log = train(first)
    if log != old["new"]:
        raise ValueError("baseline drift")
    save(folder, "m57", net, log)
    added, log = train(list(data.values()))
    log["sources"] = list(data)
    log["pages"] = sum(len(p) for h, p in data.values())
    save(folder, "m58", added, log)
    print("fit", log["docs"], log["pages"], log["shape"], flush=True)


if __name__ == "__main__":
    import sys

    fit(*map(Path, sys.argv[1:]))
