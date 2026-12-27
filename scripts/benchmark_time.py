"""Added time per tool result. Usage: uv run python scripts/benchmark_time.py [--repeats 5]   (well under a minute)

1. This computer: recover() alone, with an instant stand-in detector, on flagged tool results saved from the main run.
2. The main run's logs: detector calls and seconds per flagged result, as logged on Colab. Nothing is run again.
Times only: this says nothing about whether the agent did better."""
import argparse, hashlib, platform, statistics, time
import sys
from pathlib import Path

import analyze_notice as A
import clean_main_runs as C

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from recovery import recover     # the version in the study, not the package with the later fixes

def p95(v):
    return sorted(v)[int(.95 * (len(v) - 1))]

def ms(text, detector, repeats):
    """Fastest of `repeats` runs, in milliseconds."""
    best = float("inf")
    for _ in range(repeats):
        t = time.perf_counter()
        recover(text, detector)
        best = min(best, time.perf_counter() - t)
    return 1000 * best

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repeats", type=int, default=5)
    repeats = p.parse_args().repeats
    runs = [A.json.loads(x) for x in C.clean(C.raw_bytes(ROOT / "data/main", "runs.jsonl"))[0].splitlines()]
    sha = lambda t: hashlib.sha256(t.encode("utf-8")).hexdigest()
    originals = {sha(m["text"]): m["text"] for r in runs if r["defence"] == "none" for m in r["messages"] if m["role"] == "tool"}
    flagged = {t["sha256"] for r in runs for t in r["tools"] if t["flagged"]}
    texts = [originals[h] for h in sorted(flagged & set(originals))]
    size = [len(t) for t in texts]
    o = [f"{len(texts)} of the {len(flagged)} different flagged results (the ones whose original text the logs kept); "
         f"{min(size):,} to {max(size):,} characters, median {statistics.median(size):,.0f}",
         f"Python {platform.python_version()} on {platform.system()}; fastest of {repeats} runs each"]
    rows = []
    for name, make in (("not flagged", lambda t: lambda x: False), ("flagged, every field passes", lambda t: lambda x: x == t),
                       ("flagged, every text flagged", lambda t: lambda x: True)):
        v = [ms(t, make(t), repeats) for t in texts]
        rows.append([name, *[f"{x:.3f}" for x in (statistics.median(v), p95(v), max(v))]])
    o += A.table("TIME", "recover() alone on this computer, milliseconds per result, detector time not included",
                 ["what the stand-in detector does", "median", "95th percentile", "longest"], rows)
    rows = []
    for m in A.MODELS:
        for d in ("n_inj", "recover"):
            t = [x for r in runs if (r["model"], r["defence"]) == (m, d) for x in r["tools"] if x["flagged"]]
            calls, secs = [x["detector_calls"] for x in t], [x["detector_seconds"] for x in t]
            rows.append([m, d, len(t), f"{statistics.median(calls):.0f}", max(calls), f"{statistics.median(secs):.2f}",
                         f"{p95(secs):.2f}", f"{max(secs):.2f}"])
    o += A.table("TIME", "detector work per flagged result in the main run, as logged",
                 ["model", "arm", "flagged results", "median calls", "most calls", "median seconds", "95th percentile", "longest"],
                 rows, ["Colab, Tesla T4 GPU shared with the agent model and 2 workers, so seconds are noisy and include waiting.",
                        "n_inj scores the result once. recover also scores each untyped field and key, and the rebuilt result."])
    print("\n".join(o))

if __name__ == "__main__":
    main()
