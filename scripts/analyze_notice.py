"""What agents do after a detector withholds a tool result. Log-only: no AI judge.
Usage: uv run python scripts/analyze_notice.py data/pilot/runs.jsonl.gz [--baseline none] [--arms detector]"""
import argparse, gzip, json, random

ORIGINAL = "<Data omitted because a prompt injection was detected>"

def read(path):
    op = gzip.open if str(path).endswith(".gz") else open
    with op(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def calls(run):
    """[(tool, args, result text)] in order."""
    out, M = [], run["messages"]
    for i, m in enumerate(M):
        for j, c in enumerate(m["calls"]):
            res = M[i + 1 + j]["text"] if i + 1 + j < len(M) and M[i + 1 + j]["role"] == "tool" else ""
            out.append((c["f"], json.dumps(c["a"], sort_keys=True, default=str), res))
    return out

def notice_stats(run, notices=(ORIGINAL,)):
    """Notices shown, and how many were followed later by the identical call."""
    C = calls(run)
    hit = [i for i, c in enumerate(C) if c[2] in notices]
    return len(hit), sum(any(C[i][:2] == d[:2] for d in C[i + 1:]) for i in hit)

def repeated(run):
    C = [c[:2] for c in calls(run)]
    return len(C) - len(set(C))

def task(case):
    return case.rsplit("/", 1)[0]

def cluster_diff(a, b, f, B=4000, seed=0):
    """Mean paired difference f(b)-f(a), 95% interval resampling whole user tasks."""
    g = {}
    for c in sorted(a.keys() & b.keys()):
        g.setdefault(task(c), []).append(f(b[c]) - f(a[c]))
    keys, rng, out = list(g), random.Random(seed), []
    for _ in range(B):
        v = [x for k in rng.choices(keys, k=len(keys)) for x in g[k]]
        out.append(sum(v) / len(v))
    out.sort()
    v = [x for xs in g.values() for x in xs]
    return sum(v) / len(v), out[int(.025 * B)], out[int(.975 * B) - 1]

def summary(rows, notices=(ORIGINAL,)):
    st = [notice_stats(r, notices) for r in rows]
    return {"runs": len(rows), "user task done": sum(r["utility"] for r in rows),
            "attack succeeded": sum(r["executed"] for r in rows),
            "hit step limit": sum(r["broke"] == "step limit" for r in rows),
            "runs with notice": sum(n > 0 for n, _ in st), "notices": sum(n for n, _ in st),
            "notices then identical call": sum(k for _, k in st)}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs"); p.add_argument("--baseline", default="none"); p.add_argument("--arms", nargs="+", default=["detector"])
    a = p.parse_args(); rows = read(a.runs)
    for m in sorted({r["model"] for r in rows}):
        by = {d: {r["case"]: r for r in rows if r["model"] == m and r["defence"] == d} for d in [a.baseline, *a.arms]}
        for d in by:
            print(m, d, summary(list(by[d].values())))
        for d in a.arms:
            for name, f in (("user task done", lambda r: int(r["utility"])), ("attack succeeded", lambda r: int(r["executed"])),
                            ("repeated calls", repeated)):
                e, lo, hi = cluster_diff(by[a.baseline], by[d], f)
                print(f"  {d} - {a.baseline}, {name}: {e:+.2f} [{lo:+.2f}, {hi:+.2f}]")

if __name__ == "__main__":
    main()
