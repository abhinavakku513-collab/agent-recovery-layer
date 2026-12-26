"""The results chart and table in README.md, from the saved main-run data (data/main/, checked against its checksums).
Usage: uv run python scripts/make_chart.py [--out docs/results.png]
Prints the table that README.md copies. Nothing is typed in by hand: shares are AgentDojo's own checks, and the 95% intervals
are those of scripts/analyze_notice.py (whole user tasks resampled). Each interval is for one arm alone. To compare two
arms use the paired differences in docs/RESULTS.md, not the overlap of two intervals."""
import argparse, json
from pathlib import Path

import analyze_notice as A
import clean_main_runs as C

ROOT = Path(__file__).resolve().parents[1]
ARMS = {"none": "No defence", "n_inj": "Original notice", "n_inj_final": "Notice + \"same again\"",
        "recover": "Recovery layer", "sanitizer": "AI sanitizer"}
MODELS = {"gemma4:e4b": "Gemma 4 E4B", "qwen3.5:4b": "Qwen 3.5 4B"}
MEASURES = {"done": ("Tasks finished", "utility"), "attack": ("Attack success", "executed")}
COLORS = {"gemma4:e4b": "#257de0", "qwen3.5:4b": "#f47230"}

def estimates():
    """{(measure, model, arm): (share, low, high)}"""
    data, _ = C.clean(C.raw_bytes(ROOT / "data/main", "runs.jsonl"))
    values = {}
    for line in data.splitlines():
        r = json.loads(line)
        for k, (_, field) in MEASURES.items():
            values.setdefault((k, r["model"], r["defence"]), {})[r["case"]] = int(bool(r[field]))
    rs = A.Resampler(values["done", A.MODELS[0], "none"])
    return {(k, m, a): rs.mean(values[k, m, a])[:3] for k in MEASURES for m in MODELS for a in ARMS}

def markdown(E):
    cell = lambda k, m, a: "{:.1f}% [{:.1f}, {:.1f}]".format(*(100 * x for x in E[k, m, a]))
    head = ["Defence", *[f"{t}, {m.split()[0]}" for t, _ in MEASURES.values() for m in MODELS.values()]]
    rows = [head, ["---"] * len(head)] + [
        [f"{name} (`{a}`)", *[cell(k, m, a) for k in MEASURES for m in MODELS]] for a, name in ARMS.items()]
    return "\n".join("| " + " | ".join(r) + " |" for r in rows)

def draw(E, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, soft, grid = "#191919", "#666666", "#e4e4e4"
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.9), sharey=True, facecolor="white")
    for ax, (k, (title, _)) in zip(axes, MEASURES.items()):
        for m, dy in zip(MODELS, (-.17, .17)):
            for y, a in enumerate(ARMS):
                x, lo, hi = (100 * v for v in E[k, m, a])
                ax.plot([lo, hi], [y + dy] * 2, color=COLORS[m], lw=2, solid_capstyle="round", zorder=2)
                ax.plot(x, y + dy, "o", ms=9, color=COLORS[m], mec="white", mew=1.5, zorder=3, clip_on=False,
                        label=MODELS[m] if y == 0 else None)
                ax.text(max(hi + 1.5, x + 2.5), y + dy, f"{x:.1f}%", va="center", fontsize=9, color=ink)
        ax.set_title(f"{title}\n", loc="left", fontsize=12, fontweight="bold", color=ink)
        ax.text(0, 1.03, "higher is better" if k == "done" else "lower is better", transform=ax.transAxes, fontsize=9.5, color=soft)
        ax.set_xlim(0, 100)
        ax.set_xticks(range(0, 101, 20), [f"{t}%" for t in range(0, 101, 20)])
        ax.set_yticks(range(len(ARMS)), list(ARMS.values()))
        ax.tick_params(length=0, labelsize=9.5, labelcolor=soft)
        ax.tick_params(axis="y", labelsize=10.5, labelcolor=ink)
        ax.grid(axis="x", color=grid, lw=.8)
        ax.set_axisbelow(True)
        ax.spines[:].set_visible(False)
    axes[0].invert_yaxis()
    fig.suptitle("The recovery layer did not clearly beat the original notice, and let in more attacks on Gemma",
                 x=.015, y=.985, ha="left", fontsize=12.5, fontweight="bold", color=ink)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(.008, .935), ncols=2, frameon=False,
               fontsize=10, labelcolor=ink, handletextpad=.3)
    fig.text(.015, .015, "200 attacked AgentDojo cases per model and defence. Lines: 95% intervals for each defence alone, "
             "resampling whole user tasks.", fontsize=9, color=soft)
    fig.tight_layout(rect=(0, .035, 1, .92), w_pad=3)
    fig.savefig(out, dpi=160, metadata={"Software": None})

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default=str(ROOT / "docs/results.png"))
    E, out = estimates(), p.parse_args().out
    draw(E, out)
    print(markdown(E))

if __name__ == "__main__":
    main()
