"""Export pending boundaries only. No answer key required."""
from argparse import ArgumentParser
from pathlib import Path
from audit63 import R, rows, table, review_list


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--input", type=Path, default=R/"predictions.jsonl")
    parser.add_argument("--variant", default="test")
    args = parser.parse_args()
    items = review_list(rows(args.input), args.variant)
    if items:
        print(table(items), end="")
