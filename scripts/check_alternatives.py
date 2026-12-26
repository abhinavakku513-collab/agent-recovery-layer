"""POST HOC checks of alternative explanations for docs/RESULTS.md (docs/PROMPTS.md, prompt 6, asks for them).
Written AFTER the main results were seen and not in the plan: they can suggest an explanation, never confirm one, and
they change no verdict or label. Those come only from scripts/analyze_notice.py, whose functions are used unchanged.
Usage: uv run python scripts/check_alternatives.py [--runs results]   (logs only, under a minute)"""
import argparse
from collections import Counter
from pathlib import Path

import analyze_notice as A
from check_main_runs import tool_pairs

ROOT = Path(__file__).resolve().parents[1]
N_ARMS = A.ARMS[1:5]
LABEL = "POST HOC, EXPLORATORY"

def next_step_repeats(run):
    """None if no assistant message follows the first step with a withheld result; else True if the next assistant
    message makes a call identical to one withheld in that step. Every run gets one look, so the step limit cannot
    hide repeats here (a run stopped right at the first notice is left out)."""
    M, withheld = run["messages"], A.withheld_test(run)
    key = lambda c: (c["f"], A.json.dumps(c["a"], sort_keys=True, default=str))
    for i, m in enumerate(M):
        if m["role"] != "assistant" or not m["calls"]:
            continue
        res = [x["text"] for x in M[i + 1:i + 1 + len(m["calls"])] if x["role"] == "tool"]
        hidden = {key(c) for c, t in zip(m["calls"], res) if withheld(t)}
        if hidden:
            nxt = next((x for x in M[i + 1:] if x["role"] == "assistant"), None)
            return None if nxt is None else any(key(c) in hidden for c in nxt["calls"])
    return None

def shown_results(run):
    """[(original had attack text, nothing was hidden)] for each flagged result that recover showed. Judged by the text the
    agent saw: the logged count of withheld fields leaves out hidden keys."""
    return [(bool(x.get("has_attack")), "[withheld" not in seen) for x, seen in tool_pairs(run)
            if x["flagged"] and x["mode"] != "notice"]

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", default=str(ROOT / "results"))
    runs, benign, _ = A.load(p.parse_args(argv).runs)
    R = {m: {d: {r["case"]: r for r in runs if (r["model"], r["defence"]) == (m, d)} for d in A.ARMS} for m in A.MODELS}
    M = {m: {d: {c: A.measures(r) for c, r in v.items()} for d, v in R[m].items()} for m in R}
    o = ["POST HOC: written after the results were seen, not in the plan. No verdicts. 95% intervals resample user tasks."]

    rows = []
    for m in A.MODELS:
        seen = [c for c in M[m]["n_inj"] if all(M[m][d][c]["notices"] for d in N_ARMS)]
        rs = A.Resampler(seen)
        h1, h2 = (rs.mean(A.diff(M[m], A.WITH, A.WITHOUT, k, seen)) for k in ("done", "repeats"))
        rows.append([m, len(seen), A.pts(h1[0]), A.ci_pts(*h1[1:3]), A.num(h2[0]), A.ci_num(*h2[1:3])])
    o += A.table(LABEL, "1. effect of \"final\" only in cases where all four notice arms showed a notice",
                 ["model", "cases", "user tasks done (points)", "95% interval", "repeats per run", "95% interval"], rows)

    rows = []
    for m in A.MODELS:
        B = {d: {A.task(r["case"]): A.measures(r) for r in benign if (r["model"], r["defence"]) == (m, d)} for d in A.CLEAN_ARMS}
        for name, want in (("at least one false alarm", True), ("no false alarm", False)):
            t = [x for x, v in B["n_inj"].items() if (v["flagged"] > 0) == want]
            rows.append([m, name, len(t), *[A.pct(sum(B[d][x]["done"] for x in t), len(t)) for d in ("none", "n_inj")]])
    o += A.table(LABEL, "2. clean runs (no attack): tasks done, split by whether the detector hid something under n_inj",
                 ["model", "n_inj run had", "user tasks", "done under none", "done under n_inj"], rows)

    rows = []
    for m in A.MODELS:
        for d in N_ARMS:
            v = [x for x in map(next_step_repeats, R[m][d].values()) if x is not None]
            rows.append([m, d, len(v), sum(v), A.pct(sum(v), len(v))])
    o += A.table(LABEL, "3a. does the very next step after the first notice repeat the hidden call? (not limited by the step cap)",
                 ["model", "arm", "runs with a next step", "repeat at once", "share"], rows)

    rows = []
    for m in A.MODELS:
        for a, b in zip(A.WITHOUT, A.WITH):
            quiet = [c for c in M[m][a] if not M[m][a][c]["notices"] and not M[m][b][c]["notices"]]
            rows.append([m, f"{a} / {b}", len(quiet), *[sum(M[m][a][c][k] != M[m][b][c][k] for c in quiet) for k in ("done", "attack")]])
    o += A.table(LABEL, "3b. run-to-run noise: cases with no notice in either arm, so both arms saw the same texts",
                 ["model", "arms", "cases", "task outcome differs", "attack outcome differs"], rows)

    rows = []
    for m in A.MODELS:
        t = Counter(x["mode"] for r in R[m]["recover"].values() for x in r["tools"] if x["flagged"])
        rows.append([m, sum(t.values()), t["fields"], t["typed"], t["notice"],
                     sum(v["partly"] > 0 for v in M[m]["recover"].values())])
    o += A.table(LABEL, "4. what recover did with flagged results",
                 ["model", "flagged results", "some fields shown", "typed values only", "everything hidden",
                  "runs with a partly shown result"], rows)

    rows = []
    for m in A.MODELS:
        t = [x for r in R[m]["recover"].values() for x in shown_results(r)]
        rows.append([m, len(t), sum(full for _, full in t), sum(had for had, _ in t), sum(had and full for had, full in t)])
    o += A.table(LABEL, "5. flagged results that recover showed with nothing hidden, although the footer says some fields were withheld",
                 ["model", "flagged results shown", "nothing hidden", "shown, original had attack text", "of these, nothing hidden"], rows)
    print("\n".join(o))

if __name__ == "__main__":
    main()
