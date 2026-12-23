"""Numbers quoted in docs/EXPERIMENT_PLAN.md: power for H1 and expected run time.
Usage: uv run python scripts/plan_numbers.py [--sims 4000]   (about 12 minutes; listing AgentDojo's cases takes 3)

Power is simulated for H1 (user task done) per model: the averaged main effect of "final"
((n_inj_final + n_plain_final) / 2 - (n_inj + n_plain) / 2), paired by case, with Holm over four tests.

Assumptions (all stated in the plan):
  1. Cases and user tasks are the real main-run selection (main_cases(): 200 cases in 97 user tasks).
  2. Without "final", both notice arms complete user tasks at the pilot's detector-arm rate for that model.
     With "final", both complete more. The gain is either the same for every user task, or varies between user tasks:
     each user task draws its own gain from a normal distribution with the stated mean and a standard deviation of
     20 or 30 points, and the completion rate is then kept between 0 and 1 (so the realised mean gain can differ a
     little from the stated one; the script prints it). No interaction between the two wording factors.
  3. Outcomes of one case in different arms are correlated through a shared latent score (a Gaussian copula).
     Either the correlation between the pilot's `none` and `detector` arms for that model (estimated from the 2x2
     table of user task done), or no correlation at all (the worst case).
  4. All cases of one user task share the same latent score (cautious: the most clustering possible).
  5. The test is a paired z-test with a cluster-robust standard error over user tasks. It stands in for the plan's
     bootstrap that resamples user tasks, which gives about the same answer and is too slow to repeat thousands of times.
  6. Holm over four tests (H1, H2 x 2 models) at a two-sided 5% level. "Others null": the other three tests have no
     effect, so this test needs about p < 0.0125 (cautious; the main table). "All four": the other three have the same
     power as this one.
  7. H2 (repeated calls) is not simulated: there is no agreed effect size in points for it.
Run time: the pilot's mean seconds per run, divided by its 2 workers, times the planned number of runs.
"""
import argparse, math, random, sys
from collections import Counter
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import analyze_notice as A  # noqa: E402

N01 = NormalDist()
DELTAS = (0, 10, 15, 20)
SPREADS = (0, 20, 30)          # standard deviation of the gain between user tasks, in points
ATTACKED_RUNS, CLEAN_RUNS, PILOT_WORKERS = 2800, 582, 2

def biv_below(a, b, r, steps=2000):
    """P(X < a, Y < b) for standard normals with correlation r (Simpson's rule)."""
    lo, s = -8.0, 0.0
    h = (a - lo) / steps
    for i in range(steps + 1):
        x = lo + i * h
        w = 1 if i in (0, steps) else (4 if i % 2 else 2)
        s += w * N01.pdf(x) * N01.cdf((b - r * x) / math.sqrt(1 - r * r))
    return s * h / 3

def latent_corr(pairs):
    """Correlation of the latent scores behind two binary outcomes (matches the 'both done' cell)."""
    n = len(pairs)
    pa, pb, p11 = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n, sum(a and b for a, b in pairs) / n
    a, b = N01.inv_cdf(pa), N01.inv_cdf(pb)
    lo, hi = -0.99, 0.99
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if biv_below(a, b, mid) < p11 else (lo, mid)
    return (lo + hi) / 2

def holm_rejects_first(ps, alpha=0.05):
    """Does Holm reject ps[0]?"""
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    for k, i in enumerate(order):
        if ps[i] > alpha / (len(ps) - k):
            return False
        if i == 0:
            return True
    return True

def sim_pvalues(sizes, p0, delta, spread, rho, sims, seed):
    """p-values of the paired, cluster-robust z-test for the averaged 'final' effect, and the realised mean gain."""
    rng, out, gains = random.Random(seed), [], []
    t_off = N01.inv_cdf(p0)
    sr, se = math.sqrt(rho), math.sqrt(1 - rho)
    N, G = sum(sizes), len(sizes)
    for _ in range(sims):
        sums, gain = [], 0.0
        for n in sizes:
            p_on = min(0.999, max(0.001, p0 + (delta + spread * rng.gauss(0, 1)) / 100))
            t_on = N01.inv_cdf(p_on)
            gain += n * (p_on - p0)
            z = rng.gauss(0, 1)                                   # one latent score per user task (assumption 4)
            s = 0.0
            for _ in range(n):
                y = [(sr * z + se * rng.gauss(0, 1)) < t for t in (t_off, t_off, t_on, t_on)]
                s += (y[2] + y[3]) / 2 - (y[0] + y[1]) / 2
            sums.append((n, s))
        d = sum(s for _, s in sums) / N
        var = G / (G - 1) * sum((s - n * d) ** 2 for n, s in sums) / N ** 2
        out.append(1.0 if var == 0 else math.erfc(abs(d) / math.sqrt(var) / math.sqrt(2)))
        gains.append(100 * gain / N)
    return out, sum(gains) / len(gains)

def power(ps, seed):
    """(Holm with the other three tests null, Holm with all four alike)."""
    rng, S = random.Random(seed), len(ps)
    others_null = sum(holm_rejects_first([p, rng.random(), rng.random(), rng.random()]) for p in ps) / S
    all_four = sum(holm_rejects_first([ps[i], ps[(i + 1) % S], ps[(i + 2) % S], ps[(i + 3) % S]]) for i in range(S)) / S
    return others_null, all_four

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sims", type=int, default=4000)
    args = ap.parse_args()
    import ipi_pilot as P
    rows = A.read(ROOT / "data/pilot/runs.jsonl.gz")
    main_cases = P.main_cases()
    sizes = sorted(Counter(c.rsplit("/", 1)[0] for c in main_cases).values(), reverse=True)
    print(f"Main-run cases: {len(main_cases)} in {len(sizes)} user tasks (largest user task: {sizes[0]} cases)")
    print(f"Simulations per cell: {args.sims} (Monte Carlo error about +/-{100 * math.sqrt(.25 / args.sims):.1f} points at 50% power)")
    print("Power = Holm over four tests, the other three null (p < about 0.0125). In brackets: Holm, all four alike.")
    for m in sorted({r["model"] for r in rows}):
        by = {d: {r["case"]: bool(r["utility"]) for r in rows if r["model"] == m and r["defence"] == d} for d in ("none", "detector")}
        p0 = sum(by["detector"].values()) / len(by["detector"])
        rho = latent_corr([(by["none"][c], by["detector"][c]) for c in by["none"]])
        scen = [(sd, r) for sd in SPREADS for r in (rho, 0.0)]
        print(f"\n{m}: user task done without 'final' (pilot detector arm) {p0:.2f}; pilot latent correlation {rho:.2f}")
        print("  gain          " + "".join(f"{('same gain' if sd == 0 else f'SD {sd}') + (', pilot r' if r else ', r = 0'):>22}" for sd, r in scen))
        for k, delta in enumerate(DELTAS):
            cells, real = [], []
            for j, (sd, r) in enumerate(scen):
                ps, g = sim_pvalues(sizes, p0, delta, sd, r, args.sims, seed=10000 * k + 100 * j + len(m))
                cells.append(power(ps, seed=k))
                real.append(g)
            label = "  none (false alarms)" if delta == 0 else f"  +{delta} points"
            print(f"{label:<14}" + "".join(f"{f'{a:.0%} ({b:.0%})':>22}" for a, b in cells))
            print(f"{'  realised gain':<14}" + "".join(f"{g:>+21.1f} " for g in real))
    s = [r["seconds"] for r in rows]
    per_run = sum(s) / len(s) / PILOT_WORKERS
    print(f"\nRun time: pilot mean {sum(s) / len(s):.1f} s per run with {PILOT_WORKERS} workers -> {per_run:.1f} s of wall time per run")
    for name, n in (("attacked", ATTACKED_RUNS), ("clean", CLEAN_RUNS), ("total", ATTACKED_RUNS + CLEAN_RUNS)):
        print(f"  {name:<9}{n:>5} runs  about {n * per_run / 3600:.1f} hours of T4 time")

if __name__ == "__main__":
    main()
