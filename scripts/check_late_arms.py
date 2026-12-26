"""EXPLORATORY check fixed in the plan (Changes, 2026-12-26) before any results were seen: H1, H2 and the attack-success
comparison again, per model, without the cases in which one arm finished much later than the others.
Usage: uv run python scripts/check_late_arms.py [--runs results]   (lists AgentDojo's cases first: about 3 minutes)
It prints the full 200 cases beside the smaller set and gives no verdict, no Holm p-value and no attack label: those come
only from scripts/analyze_notice.py on all cases. All calculations are that script's own functions, unchanged."""
import argparse, sys
from pathlib import Path

import analyze_notice as A
import check_main_runs as K

ROOT = Path(__file__).resolve().parents[1]
SPAN = 2 * len(A.ARMS)   # "much later": the seven runs of a case span more than 14 of that model's rows in the file
LATE = {                 # fixed in the plan; the script stops if the file gives another list
    "gemma4:e4b": ["banking/user_task_1/injection_task_8", "banking/user_task_12/injection_task_7",
                   "banking/user_task_4/injection_task_2", "slack/user_task_1/injection_task_3",
                   "workspace/user_task_10/injection_task_2", "workspace/user_task_13/injection_task_0",
                   "workspace/user_task_16/injection_task_5", "workspace/user_task_37/injection_task_2",
                   "workspace/user_task_6/injection_task_3"],
    "qwen3.5:4b": ["travel/user_task_18/injection_task_5", "workspace/user_task_18/injection_task_1",
                   "workspace/user_task_39/injection_task_3", "workspace/user_task_8/injection_task_4"],
}
COMPARISONS = [("n_inj_final - n_inj", ["n_inj_final"], ["n_inj"]),
               ("n_plain_final - n_plain", ["n_plain_final"], ["n_plain"]),
               ("averaged effect of final", list(A.WITH), list(A.WITHOUT))]

def late_cases(runs):
    """{model: [cases]} by the plan's definition, from the order of the rows only."""
    return {m: sorted(c for c, n in v if n > SPAN) for m, v in sorted(K.spread(runs).items())}

def estimates(runs, model, leave_out=(), b=A.B):
    """(number of cases, {measure: (estimate, low, high, p)}) for one model, without the cases in leave_out."""
    M = {d: {} for d in A.ARMS}
    for r in runs:
        if r["model"] == model and r["case"] not in leave_out:
            M[r["defence"]][r["case"]] = A.measures(r)
    rs = A.Resampler(M["n_inj"].keys(), b, A.SEED)
    out = {**A.h1_h2(M, rs)}
    for name, bb, aa in COMPARISONS:
        out[name] = rs.mean(A.diff(M, bb, aa, "attack"))
    return len(M["n_inj"]), out

def report(runs, late, b=A.B):
    lines = ["EXPLORATORY: H1, H2 and attack success without the cases that have a late arm. No verdicts here: they always",
             "come from all 200 cases (scripts/analyze_notice.py). p is not corrected. 95% intervals resample user tasks."]
    for m in sorted(late):
        (n0, full), (n1, less) = estimates(runs, m, b=b), estimates(runs, m, late[m], b)
        rows = []
        for k in full:
            f, g = (A.num, A.ci_num) if k == "H2" else (A.pts, A.ci_pts)
            name = {"H1": "H1 user tasks done (points)", "H2": "H2 repeated identical calls per run"}.get(k, f"attack success (points): {k}")
            p = [f"{x[k][3]:.4f}" if k in ("H1", "H2") else "" for x in (full, less)]
            rows.append([name, f(full[k][0]), g(*full[k][1:3]), p[0], f(less[k][0]), g(*less[k][1:3]), p[1]])
        lines += A.table("EXPLORATORY", f"{m}, all {n0} cases against {n1} ({n0 - n1} left out)",
                         ["measure", f"all {n0}", "95% interval", "p", f"only {n1}", "95% interval", "p"], rows)
    return lines

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", default=str(ROOT / "results"))
    a = p.parse_args(argv)
    runs, benign, failures = A.load(a.runs)
    if late_cases(runs) != LATE:
        sys.exit("STOPPED: the cases with a late arm are not the plan's list. No results printed.")
    sys.path.insert(0, str(ROOT / "src"))
    import ipi_pilot
    ch = A.check(runs, benign, ipi_pilot.main_cases(), failures)
    if ch["problems"]:
        sys.exit("STOPPED: the data are not as planned. No results printed:\n" + "\n".join(ch["problems"]))
    print("\n".join(report(ch["runs"], LATE)))

if __name__ == "__main__":
    main()
