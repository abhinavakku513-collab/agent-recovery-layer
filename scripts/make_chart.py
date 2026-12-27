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
PAPER, INK, RED = "#faf7ef", "#111111", "#8b1a1a"     # opaque paper, so the black ink stays readable on a dark page
MARKS = {"gemma4:e4b": dict(marker="o", ms=7.5, color=INK, mfc=INK, mec=INK),          # filled black circle
         "qwen3.5:4b": dict(marker="s", ms=7, color=RED, mfc=PAPER, mec=RED, mew=1.5)}  # hollow dark red square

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
    plt.rcParams.update({"font.family": "STIXGeneral", "text.color": INK, "axes.edgecolor": INK, "axes.labelcolor": INK,
                         "xtick.color": INK, "ytick.color": INK})      # a serif font that comes with matplotlib
    fig, axes = plt.subplots(1, 2, figsize=(10, 5.2), sharey=True, facecolor=PAPER)
    for ax, (k, (title, _)) in zip(axes, MEASURES.items()):
        ax.set_facecolor(PAPER)
        for m, dy in zip(MODELS, (-.18, .18)):
            for y, a in enumerate(ARMS):
                x, lo, hi = (100 * v for v in E[k, m, a])
                ax.errorbar(x, y + dy, xerr=[[x - lo], [hi - x]], elinewidth=1.1, capsize=3, capthick=1.1, zorder=3,
                            label=MODELS[m] if y == 0 else None, **MARKS[m])
                ax.text(max(hi + 1.5, x + 2.8), y + dy, f"{x:.1f}%", va="center", fontsize=11)
        ax.set_title(f"{title} ({'higher' if k == 'done' else 'lower'} is better)", fontsize=13, pad=8)
        ax.set_xlim(-3, 100)
        ax.set_xticks(range(0, 101, 20), [f"{t}%" for t in range(0, 101, 20)])
        ax.set_yticks(range(len(ARMS)), list(ARMS.values()))
        ax.tick_params(direction="in", labelsize=11, top=True, right=True)
        ax.tick_params(axis="y", labelsize=12)
    axes[0].set_ylim(len(ARMS) - .5, -.5)
    fig.suptitle("The recovery layer did not clearly beat the original notice, and let in more attacks on Gemma",
                 y=.975, fontsize=15, fontweight="bold")
    bars, names = axes[0].get_legend_handles_labels()
    fig.legend([b[0] for b in bars], names, loc="upper center", bbox_to_anchor=(.5, .935), ncols=2, frameon=False,
               fontsize=12, handletextpad=.6)
    fig.text(.5, .02, "200 attacked AgentDojo cases per model and defence. Lines: 95% intervals for each defence alone, "
             "resampling whole user tasks.", ha="center", fontsize=11, style="italic")
    fig.tight_layout(rect=(0, .05, 1, .9), w_pad=2.5)
    fig.savefig(out, dpi=160, facecolor=PAPER, metadata={"Software": None})

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default=str(ROOT / "docs/results.png"))
    E, out = estimates(), p.parse_args().out
    draw(E, out)
    print(markdown(E))

if __name__ == "__main__":
    main()
