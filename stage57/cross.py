"""Compare like for like with saved 56 folds. No context rules in the cross scores."""

from pathlib import Path
import json, sys
from audit56 import rows, R
from .train import documents, fold, train, predict


def run(root, out):
    data = documents(root, True)
    with out.open("x") as f:
        for ref in rows(R / "cross.jsonl"):
            group = ref["group"]
            tr = [v for v in data.values() if fold(v[0]) != group]
            test = []
            for d in ref["documents"]:
                h, p = data[d["sha256"]]
                if h != d["host"] or fold(h) != group or len(p) != d["pages"]:
                    raise ValueError("wrong group")
                test.extend(p)
            z, log = train(tr)
            q = predict(z, test)
            print(
                json.dumps(
                    dict(
                        group=group, training=log, documents=ref["documents"], scores=q
                    )
                ),
                file=f,
                flush=True,
            )
            print(group, len(q), flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
