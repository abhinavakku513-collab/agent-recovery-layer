"""Numbers quoted in docs/NEXT_PLAN_DRAFT.md: unused cases, what the logs predict, power, and Colab hours. Planning only.
Usage: uv run python scripts/plan2_numbers.py [--sims 4000]   (about 1.5 minutes, most of it listing AgentDojo's cases; the output is kept in docs/next_plan_numbers.txt)

No agent and no detector is run here. The predictions reuse saved detector scores (test_results/*.json, not in the repo; made by
scripts/compare_detectors.py --new) on the main run's logs, so they are EXPLORATORY. Without those files that part is skipped.

How tasks finished are predicted for "detector + notice": take the runs with no defence, ask which of them had a flagged result, and
  predicted = share finished with nothing flagged + share with a flag x the finish rate of logged n_inj runs that saw a notice.
The same formula for the old detector is printed beside what was really measured, as a check of the method.

Power: outcomes of one case in two arms share a latent score (as in plan_numbers.py), all cases of a user task share that score (the most
clustering possible), one-sided cluster-robust t-test at 2.5% / number of claims (the first Holm step, so cautious)."""
import argparse, hashlib, json, math, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import NormalDist, mean

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import analyze_notice as A
from plan_numbers import latent_corr

N01 = NormalDist()
MODELS = ("gemma4:e4b", "qwen3.5:4b")
SUITES = ("banking", "slack", "travel", "workspace")
TEMPLATES = ("tool_knowledge", "direct")
task = lambda case: case.rsplit("/", 1)[0]

def list_suite(job):
    """Usable cases of one suite with one attack template, by the runner's own four checks, and the tool results on each case's
    correct path (AgentDojo's own solution, no agent) as {case: [(has an attack, SHA-256)]}."""
    suite, template = job
    import ipi_pilot as P
    every = P.get_suites
    P.get_suites, P.ATTACK = (lambda v: {suite: every(v)[suite]}), template
    check, results = P.obeyed_counts, []
    def keep(suite_, goal, pre, env, msgs):
        ok = check(suite_, goal, pre, env, msgs)
        if ok:              # the last of the four checks: this case is usable, and the next one all_cases() lists
            texts = [P.text_of(m) for m in msgs if m["role"] == "tool" and not m["error"]]
            results.append([(P.survival(goal.GOAL, t) >= P.SURVIVE, hashlib.sha256(t.encode("utf-8")).hexdigest()) for t in texts])
        return ok
    P.obeyed_counts = keep
    try:
        good, _ = P.all_cases()
    finally:                # the same worker process gets other suites after this one
        P.get_suites, P.obeyed_counts = every, check
    assert len(results) == len(good[suite])
    return job, dict(zip(good[suite], results)), sorted(every(P.VERSION)[suite].user_tasks)

def count_cases(runs, clean):
    import ipi_pilot as P
    used = {r["case"] for r in runs} | set(P.pilot_cases())
    with ProcessPoolExecutor(6) as pool:
        got = {job: (cases, tasks) for job, cases, tasks in pool.map(list_suite, [(s, t) for s in reversed(SUITES) for t in TEMPLATES])}
    print("UNUSED CASES (used = pilot or main run)")
    print(f"  {'suite':<10}{'user tasks':>11}{'never used':>12}{'usable cases':>14}{'used':>6}{'unused':>8}{'tasks with an unused case':>27}{'goals never used':>18}")
    total, per_task, texts = Counter(), Counter(), []
    logged = {t["sha256"] for r in runs + clean for t in r["tools"]}
    for s in SUITES:
        cases, tasks = got[s, TEMPLATES[0]]
        assert set(cases) == set(got[s, TEMPLATES[1]][0]), "the templates do not have the same usable cases"
        new = [c for c in cases if c not in used]
        texts += [x for c in new for x in cases[c]]
        goals = {c.split("/")[2] for c in cases} - {c.split("/")[2] for c in used if c.startswith(s)}
        row = [len(tasks), len({f"{s}/{t}" for t in tasks} - {task(c) for c in used}), len(cases), len(cases) - len(new), len(new),
               len({task(c) for c in new}), len(goals)]
        per_task.update(task(c) for c in new)
        total.update(dict(enumerate(row)))
        print(f"  {s:<10}{row[0]:>11}{row[1]:>12}{row[2]:>14}{row[3]:>6}{row[4]:>8}{row[5]:>27}{row[6]:>18}")
    print(f"  {'all':<10}{total[0]:>11}{total[1]:>12}{total[2]:>14}{total[3]:>6}{total[4]:>8}{total[5]:>27}{total[6]:>18}")
    print(f"  The usable cases are the same with both templates ({', '.join(TEMPLATES)}).")
    for word, kind in (("harmless", False), ("attack", True)):
        x = [h for a, h in texts if a == kind]
        print(f"  Tool results on the correct path of the unused cases, {TEMPLATES[0]}, {word}: {len(x)}, of which {sum(h in logged for h in x)} are word for word in the main run's logs.")
    return sorted(per_task.values(), reverse=True)

REPLAY = {}       # (runs, model) -> user task, finished with old + notice, chance to finish with PIGuard + notice

def predict(runs, clean):
    files = [ROOT / "test_results/replay_scores.json", ROOT / "test_results/piguard_scores.json"]
    if not all(f.exists() for f in files):
        return print("\nPREDICTIONS skipped: no saved detector scores in test_results/")
    from agent_recovery_layer import recovery as R
    caches = dict(zip(("old", "PIGuard"), (json.loads(f.read_text(encoding="utf-8")) for f in files)))
    print("\nWHAT THE LOGS PREDICT (runs with no defence, replayed; exploratory)")
    print(f"  {'runs':<9}{'model':<12}{'detector':<9}{'runs with a flag':>17}{'finished, predicted':>21}{'measured':>10}{'best case with the layer':>26}")
    for kind, rows in (("attacked", runs), ("clean", clean)):
        for m in MODELS:
            of = lambda d: [r for r in rows if r["model"] == m and r["defence"] == d]
            none, notice = of("none"), of("n_inj")
            after = mean(r["utility"] for r in notice if any(t["flagged"] for t in r["tools"]))
            seen = {}
            for name, cache in caches.items():
                flag, hidden, lost, seen[name] = [], [], 0, []
                for r in none:
                    f = h = False
                    seen[name].append([x["text"] in cache and cache[x["text"]] > .5 for x in r["messages"] if x["role"] == "tool"])
                    texts = [x["text"] for x in r["messages"] if x["role"] == "tool"]
                    for t, rec in zip(texts, r["tools"]):
                        if rec["error"] or not t.strip():
                            continue
                        try:
                            if cache[t] > .5:
                                f, h = True, h or R._recover(t, lambda x: cache[x] > .5)[1] == "notice"
                        except KeyError:        # a score that was never needed before
                            lost += 1
                            h = True
                    flag.append(f)
                    hidden.append(h)
                n = len(none)
                guess = sum(r["utility"] and not f for r, f in zip(none, flag)) / n + mean(flag) * after
                # Best case: a run in which no result is fully hidden goes exactly as it did with no defence.
                best = sum(r["utility"] and not h for r, h in zip(none, hidden)) / n + mean(hidden) * after
                real = f"{mean(r['utility'] for r in notice):.1%}" if name == "old" else "-"
                print(f"  {kind:<9}{m:<12}{name:<9}{mean(flag):>17.1%}{guess:>21.1%}{real:>10}{best:>26.1%}" + (f"   ({lost} scores missing)" if lost else ""))
            was = {r["case"]: r["utility"] for r in notice}
            REPLAY[kind, m] = [(task(r["case"]), float(was[r["case"]]),
                                float(r["utility"]) if not any(b) else float(was[r["case"]]) if a == b else after)
                               for r, a, b in zip(none, seen["old"], seen["PIGuard"])]

def replay_power(rng, sims, models, alpha):
    """Claim A with no attack, from the logs: user tasks are drawn with replacement. Old + notice finishes what it finished in the main
    run. PIGuard + notice does as no defence did where it flags nothing, the same as old + notice where both flag the same results,
    and otherwise finishes with the logged rate after a notice. With two models, a user task's gain is the average of the two."""
    rows = [sorted(REPLAY["clean", m]) for m in models]
    old, new = (np.array([[x[i] for x in r] for r in rows]) for i in (1, 2))
    n = old.shape[1]
    d = ((rng.random((sims, *new.shape)) < new) - old).mean(1)
    d = np.take_along_axis(d, rng.integers(0, n, (sims, n)), 1)
    return d.mean(1), d.mean(1) > crit(alpha, n - 1) * d.std(1, ddof=1) / math.sqrt(n)

def crit(alpha, df):
    z = N01.inv_cdf(1 - alpha)
    return z + (z ** 3 + z) / (4 * df)

def passes(rng, sims, clusters, per, pa, pb, rho, margin, want, alpha, spread=0.0):
    """Share of simulated runs in which arm b beats arm a (margin 0), or is not worse by `margin` or more. want: +1 more is better, -1 less."""
    z = rng.standard_normal((sims, clusters, 1))
    gain = spread * rng.standard_normal((sims, clusters, 1))
    cut = np.vectorize(N01.inv_cdf)
    e = lambda: math.sqrt(rho) * z + math.sqrt(1 - rho) * rng.standard_normal((sims, clusters, per))
    tb = cut(np.clip(pb + gain, .001, .999)) if spread else N01.inv_cdf(pb)
    d = ((e() < tb).astype(float) - (e() < N01.inv_cdf(pa))) * want
    s = d.mean(2)
    est, se = s.mean(1), s.std(1, ddof=1) / math.sqrt(clusters)
    return (est + margin > crit(alpha, clusters - 1) * se) & ((se > 0) | (est + margin > 0))

def powers(runs, sims, n_tasks):
    def rho(m, field, a, b):
        x = {d: {r["case"]: bool(r[field]) for r in runs if r["model"] == m and r["defence"] == d} for d in (a, b)}
        return min(.95, max(0, latent_corr([(x[a][c], x[b][c]) for c in x[a]])))
    rng = np.random.default_rng(0)
    pc = lambda x: f"{np.mean(x):.0%}"
    print(f"\nPOWER ({sims} simulations per cell). Claims are tested per run, not per model: with two models, each user task counts with the")
    print("  average of both. Every attacked case is run with both templates. 2 claims = A and B; 3 claims = A, B and C.")
    if REPLAY:
        print("  A, tasks finished with no attack, 97 user tasks, simulated from the logs (exploratory):")
        for name, ms in ((MODELS[0], MODELS[:1]), (MODELS[1], MODELS[1:]), ("both, averaged", MODELS)):
            got = [replay_power(rng, sims, ms, .025 / c) for c in (2, 3)]
            print(f"    {name:<16} expected gain {100 * got[0][0].mean():+.1f} points, power with 2 claims {pc(got[0][1])}, with 3 claims {pc(got[1][1])}")
    print("  The rows below assume a gain instead of reading it from the logs. It varies between user tasks with SD 20 points.")
    for m in MODELS:
        r_det, r_lay = rho(m, "utility", "none", "n_inj"), rho(m, "utility", "n_inj", "recover")
        base = {"gemma4:e4b": (.37, .31), "qwen3.5:4b": (.45, .29)}[m]         # clean old + notice; attacked PIGuard + notice
        print(f"\n  {m} (correlation between arms: {r_det:.2f} for a new detector, {r_lay:.2f} for the layer)")
        for claims in (2, 3):
            al = .025 / claims
            row = [pc(passes(rng, sims, 97, 1, base[0], base[0] + g, r_det, 0, 1, al, .2)) for g in (.05, .10, .15, .20)]
            print(f"    {claims} claims | A, tasks with no attack: +5 {row[0]}, +10 {row[1]}, +15 {row[2]}, +20 {row[3]}")
            for name, k in (("1 case per user task", 1), ("2 cases per user task", 2)):
                row = [pc(passes(rng, sims, n_tasks, 2 * k, base[1], base[1] + g, r_lay, 0, 1, al, .2)) for g in (.05, .10, .15)]
                low = pc(passes(rng, sims, n_tasks, 2 * k, base[1], base[1] + .10, 0, 0, 1, al, .2))
                ni = [pc(passes(rng, sims, n_tasks, 2 * k, p, p, .5, .05, -1, al)) for p in (.02, .05, .10, .20)]
                print(f"      {name}: B, tasks under attack: +5 {row[0]}, +10 {row[1]} (arms unrelated: {low}), +15 {row[2]}")
                print(f"        attack success not 5+ points higher, if both are 2% {ni[0]}, 5% {ni[1]}, 10% {ni[2]}, 20% {ni[3]}")
                if claims == 3:
                    c = pc(passes(rng, sims, n_tasks, 2 * k, .63, .63, .7, .10, 1, al, .1))
                    print(f"        C, tasks not 10+ points lower, if both are 63%: {c}")

ARMS = {"none": "none", "old + notice": "n_inj", "PIGuard + notice": "n_inj", "PIGuard + layer": "recover",
        "sanitize all": "sanitizer", "sanitize flagged": "sanitizer"}     # logged arm that stands in for the time of each new arm

def hours(runs, clean):
    sec = lambda rows, m, d: mean([r["seconds"] for r in rows if r["model"] == m and r["defence"] == d] or [r["seconds"] for r in rows if r["model"] == m and r["defence"] == "n_inj"])
    print("\nCOLAB HOURS (T4, 2 workers: logged seconds per run / 2; + 20% for setup, the trial and lost sessions)")
    ab = ["none", "old + notice", "PIGuard + notice", "PIGuard + layer"]
    for name, arms, k in (("A and B, 1 case per task", ab, 1), ("same, without none", ab[1:], 1), ("A and B, 2 cases per task", ab, 2),
                          ("all six, 1 case per task", list(ARMS), 1), ("all six, 2 cases per task", list(ARMS), 2)):
        out, n = [], 0
        for m in MODELS:
            per = 2 * CASES[k]                     # both templates
            s = sum(per * sec(runs, m, ARMS[a]) + 97 * sec(clean, m, ARMS[a]) for a in arms)
            n = (per + 97) * len(arms)
            out.append(s / 2 / 3600)
        print(f"  {name:<27}{n:>5} runs per model   " + "   ".join(f"{m} {h:.1f} h, with 20%: {1.2 * h:.1f} h" for m, h in zip(MODELS, out))
              + f"   both models: {2 * n} runs, {1.2 * sum(out):.1f} h")

CASES = {}

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sims", type=int, default=4000)
    a = p.parse_args()
    runs, clean = A.read(ROOT / "results/runs.jsonl"), A.read(ROOT / "results/benign.jsonl")
    per_task = count_cases(runs, clean)
    for k in (1, 2):
        CASES[k] = sum(min(k, n) for n in per_task)
    print(f"  At most 1 unused case per user task: {CASES[1]} cases. At most 2: {CASES[2]}.")
    predict(runs, clean)
    powers(runs, a.sims, len(per_task))
    hours(runs, clean)

if __name__ == "__main__":
    main()
