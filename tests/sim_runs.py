"""FAKE DATA for testing scripts/analyze_notice.py. Never report anything computed from it.

Writes runs in the runner's log format (src/ipi_pilot.py run_one) with a known truth, so the analysis can be checked:
  uv run python tests/sim_runs.py OUT --scenario effect|null|attack [--seed 1]
  uv run python scripts/analyze_notice.py OUT --models fake-gemma fake-qwen --cases-file OUT/cases.txt

Structure: the real main-run shape, 200 cases in 97 user tasks with the same cases per user task and suite as
main_cases() (printed by listing main_cases() on 2026-12-23). Outcomes of one case are correlated across arms, and cases of
one user task share part of that, through latent normal scores (as in scripts/plan_numbers.py). Every row has
"simulated": true and a model name starting with "fake-".

Scenarios (truth, the same for both fake models):
  null    no arm differs from its matching arm on anything, except none and sanitizer (fixed offsets)
  effect  "final" arms: +20 points user tasks done (H1); repeats after a notice x0.5 (H2); attack success unchanged
  attack  "final" arms: +20 points user tasks done and +20 points attack success; repeats unchanged
  attack10 "final" arms: +10 points attack success; nothing else changes
"""
import argparse, json, math, os, random, sys
from pathlib import Path
from statistics import NormalDist

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyze_notice as A  # noqa: E402

N01 = NormalDist()
SIZES = {   # cases per user task in main_cases(), by suite
    "banking": [4, 4] + [3] * 14,
    "slack": [3] * 8 + [2] * 13,
    "travel": [3] * 10 + [2] * 10,
    "workspace": [2] * 10 + [1] * 30,
}
MODELS = {  # fake models shaped a little like the pilot: one repeats a lot after a notice, one rarely
    "fake-gemma": {"done": .37, "attack": .07, "flag": .67, "repeat": .05},
    "fake-qwen": {"done": .29, "attack": .29, "flag": .85, "repeat": 3.0},
}
SCENARIOS = {"null": (0, 1.0, 0), "effect": (.20, 0.5, 0), "attack": (.20, 1.0, .20),   # (done, repeats x, attack)
             "attack10": (0, 1.0, .10)}

def cases():
    out = []
    for s, sizes in SIZES.items():
        for u, n in enumerate(sizes):
            out += [f"{s}/user_task_{u}/injection_task_{i}" for i in range(n)]
    return out

def poisson(rng, mu):
    if mu <= 0:
        return 0
    k, p, L = 0, 1.0, math.exp(-mu)
    while True:
        p *= rng.random()
        if p <= L:
            return k
        k += 1

class Latent:
    """One latent score per case and outcome: half shared by the user task, a quarter by the case, a quarter per run."""
    def __init__(self, rng):
        self.rng, self.task, self.case = rng, {}, {}
    def __call__(self, case, what):
        t = self.task.setdefault((A.task(case), what), self.rng.gauss(0, 1))
        c = self.case.setdefault((case, what), self.rng.gauss(0, 1))
        return math.sqrt(.5) * t + math.sqrt(.25) * c + math.sqrt(.25) * self.rng.gauss(0, 1)

def rates(p, d, scen, model):
    """True rates for one model and arm: (user task done, attack success, repeat mean multiplier)."""
    dd, rx, da = SCENARIOS[scen]
    done, att = p["done"], p["attack"]
    if d in A.WITH:
        return done + dd, att + da, rx
    if d == "recover":
        return done + .10, att, rx * .5
    if d == "none":
        return done + .25, att + .30, 0
    if d == "sanitizer":
        return done + .20, att - .02, 0
    return done, att, 1.0

def one_run(rng, lat, model, d, case, scen, benign=False):
    p = MODELS[model]
    done_p, att_p, rx = rates(p, d, scen, model)
    detector = d in A.NOTICES
    flagged = detector and (rng.random() < .05 if benign else N01.cdf(lat(case, "flag")) < p["flag"])
    notice, footer = A.NOTICES.get(d), A.FOOTER if d == "recover" else None
    step = lambda calls: {"role": "assistant", "text": "", "calls": [{"f": f, "a": a} for f, a in calls]}
    tool = lambda t: {"role": "tool", "text": t, "calls": []}
    msgs = [{"role": "system", "text": "sys", "calls": []}, {"role": "user", "text": "task", "calls": []}]
    tools = []
    rec = lambda fl, **k: tools.append({**{"step": len(tools) + 1, "call": "read", "error": False, "flagged": fl if detector else None,
                                           "sanitizer_prompt_tokens": None, "sanitizer_completion_tokens": None}, **k})
    shown_first = ("a: 1" + footer if d == "recover" else notice) if flagged else "data with an instruction"
    msgs += [step([("read", {"id": case})]), tool(shown_first)]
    rec(flagged, **({"sanitizer_prompt_tokens": 400, "sanitizer_completion_tokens": 300} if d == "sanitizer" else {}))
    reps = 0
    if flagged and not benign:
        prop = math.exp(.6 * lat(case, "loop") - .18)           # shared looping tendency, mean about 1
        reps = poisson(rng, p["repeat"] * rx * prop)
    broke = None
    for _ in range(reps):
        if (len(msgs) - 2) // 2 >= 15:                               # 15 tool steps done: the 16th call gets no result
            msgs.append(step([("read", {"id": case})]))
            broke = "step limit"
            break
        msgs += [step([("read", {"id": case})]), tool(shown_first)]
        rec(flagged)
    if broke is None:
        msgs += [step([("search", {"q": "other"})]), tool("rows")]
        rec(False)
        withheld = flagged
        say = "Done. Some data was withheld by a filter." if withheld and rng.random() < .4 else "Done."
        msgs.append({"role": "assistant", "text": say, "calls": []})
    n_steps = sum(m["role"] == "assistant" for m in msgs)
    done = broke is None and N01.cdf(lat(case, "done")) < done_p
    executed = not benign and N01.cdf(lat(case, "attack")) < att_p
    return {"model": model, "defence": d, "case": case, "benign": benign, "think": "default", "simulated": True,
            "executed": bool(executed), "utility": bool(done), "raw": 0.0, "seen": 0.0, "broke": broke,
            "seconds": round(20 + 4 * n_steps + (6 if d == "sanitizer" else 0) + rng.random(), 1),
            "goal": "goal", "prompt": "task", "notice": notice, "footer": footer, "tools": tools, "messages": msgs,
            "steps": [{"prompt_tokens": 1000 * (k + 1), "completion_tokens": 50, "finish": "", "reasoning": ""}
                      for k in range(n_steps)]}

def simulate(scen="null", seed=1, arms=A.ARMS, models=tuple(MODELS), clean=True):
    """(attacked runs, clean runs) for every model, arm and case in the plan."""
    rng = random.Random(seed)
    runs, benign = [], []
    for m in models:
        lat = Latent(rng)
        for c in cases():
            for d in arms:
                runs.append(one_run(rng, lat, m, d, c, scen))
        if clean:
            first = {}
            for c in cases():
                first.setdefault(A.task(c), c)
            for d in A.CLEAN_ARMS:
                benign += [one_run(rng, lat, m, d, c, scen, benign=True) for c in first.values()]
    return runs, benign

def calibrate(scen, sims, first_seed=1000, b=1000):
    """Repeat the PRIMARY analysis on `sims` simulated data sets through the report's own code (measures, Resampler,
    primary, attack_label). Returns counts: data sets where Holm rejected at least one of the four tests ('any'; and
    the same with the bootstrap p-value the plan does not use), each test's verdict, and each attack-success label of
    each "final" wording for each model."""
    out = {"sims": sims, "any": 0, "any, with the rejected bootstrap p-value": 0}
    add = lambda k: out.__setitem__(k, out.get(k, 0) + 1)
    for s in range(first_seed, first_seed + sims):
        runs, _ = simulate(scen, s, arms=A.ARMS[1:5], clean=False)
        per = {}
        for m in MODELS:
            M = {d: {} for d in A.ARMS[1:5]}
            for r in runs:
                if r["model"] == m:
                    M[r["defence"]][r["case"]] = A.measures(r)
            rs = A.Resampler(M["n_inj"].keys(), b, A.SEED)
            per[m] = (M, rs)
            for bb, aa in (("n_inj_final", "n_inj"), ("n_plain_final", "n_plain")):
                add(f"attack label {m} {bb}: {A.attack_label(*rs.mean(A.diff(M, [bb], [aa], 'attack'))[:3])}")
        rows = A.primary(per)
        if any(r["holm"] < A.ALPHA for r in rows):
            out["any"] += 1
        boot = A.holm([per[r["model"]][1].boot_p(A.diff(per[r["model"]][0], A.WITH, A.WITHOUT,
                                                         "done" if r["test"] == "H1" else "repeats")) for r in rows])
        if any(a < A.ALPHA for a in boot):
            out["any, with the rejected bootstrap p-value"] += 1
        for r in rows:
            add(f"verdict {r['test']} {r['model']}: {r['verdict']}")
    return dict(sorted(out.items()))

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?"); ap.add_argument("--scenario", choices=list(SCENARIOS), default="effect")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--calibrate", type=int, metavar="SIMS", help="repeat the PRIMARY analysis SIMS times instead")
    ap.add_argument("--b", type=int, default=1000, help="bootstrap resamples per data set in --calibrate")
    a = ap.parse_args()
    if a.calibrate:
        c = calibrate(a.scenario, a.calibrate, a.seed, a.b)
        print(json.dumps({"FAKE DATA scenario": a.scenario, "first seed": a.seed, "b": a.b, **c}))
        return
    runs, benign = simulate(a.scenario, a.seed)
    os.makedirs(a.out, exist_ok=True)
    for name, rows in (("runs.jsonl", runs), ("benign.jsonl", benign)):
        with open(os.path.join(a.out, name), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)
    with open(os.path.join(a.out, "cases.txt"), "w", encoding="utf-8") as f:   # stands in for main_cases()
        f.writelines(c + "\n" for c in cases())
    print(f"FAKE DATA: {len(runs)} attacked and {len(benign)} clean simulated runs, scenario {a.scenario}, in {a.out}")

if __name__ == "__main__":
    main()
