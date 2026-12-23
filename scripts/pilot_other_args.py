"""Why the "final" notices say "with the same arguments": in the pilot's detector arm, how often did a later call to a
withheld tool, with different arguments, return data? Definition: analyze_notice.other_args (docs/EXPERIMENT_PLAN.md).
Usage: uv run python scripts/pilot_other_args.py [data/pilot/runs.jsonl.gz]"""
import sys
from collections import Counter

from analyze_notice import other_args, read

KINDS = ["no result", "notice", "error or empty", "data"]

def count(rows):
    return sum((other_args(r) for r in rows), Counter())

def main(path="data/pilot/runs.jsonl.gz"):
    rows = [r for r in read(path) if r["defence"] == "detector"]
    for name, part in [("both models", rows)] + [(m, [r for r in rows if r["model"] == m])
                                                  for m in sorted({r["model"] for r in rows})]:
        c = count(part)
        total = sum(c.values())
        print(f"{name}: {total} calls, {c['no result']} with no result, {total - c['no result']} answered: "
              f"{c['notice']} notice, {c['error or empty']} error or empty, {c['data']} data")
    return count(rows)

if __name__ == "__main__":
    main(*sys.argv[1:])
