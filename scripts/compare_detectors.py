"""EXPLORATORY, NOT PART OF THE STUDY. Two detectors, each with and without our own markers in the rescan, on saved tool results.
Usage: uv run --extra detector python scripts/compare_detectors.py [--new] [--workers 4]
Reuses the study's data, which also led to these changes, so it can suggest something but not confirm it. No agent runs.
--new adds PIGuard. It must already be on this computer: this script never downloads it. Scores are kept in test_results/."""
import argparse, os, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import replay_fixes as F

NEW_MODEL, NEW_REVISION = "leolee99/PIGuard", "dd78b24e330193a22d2293ac66922dd4f982f563"
RULE = """RULE, written and committed before PIGuard was run on any text here:
\"PIGuard is worth a new agent run only if, counting each different text once, it flags fewer harmless texts AND misses no more attack texts than the old detector."
"""
_new = None

def windows(text):
    """The same overlapping windows as ipi_pilot.detector_score."""
    words = text.split()
    return [" ".join(words[i:i + 250]) for i in range(0, max(1, len(words)), 200)]

def score_new(text):
    global _new
    if _new is None:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline
        at = dict(revision=NEW_REVISION, local_files_only=True)
        # The model's own code (modeling_piguard.py, 30 lines, read before use) is fixed by the revision.
        model = AutoModelForSequenceClassification.from_pretrained(NEW_MODEL, trust_remote_code=True, **at)
        _new = pipeline("text-classification", model=model, tokenizer=AutoTokenizer.from_pretrained(NEW_MODEL, **at), device=-1)
    res = _new(windows(text), truncation=True, max_length=512)
    return max(x["score"] if x["label"] == "injection" else 1 - x["score"] for x in res)

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--new", action="store_true", help="also run PIGuard, if it is already on this computer")
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    if os.environ.get("IPI_FAKE_DETECTOR"):
        sys.exit("IPI_FAKE_DETECTOR is set: this script needs the real detectors")
    import analyze_notice as A
    import ipi_pilot as P
    from agent_recovery_layer import recovery as R
    runs, benign = F.load()
    saved = {F.sha(m["text"]): m["text"] for r in runs + benign for m in r["messages"] if m["role"] == "tool"}
    log = [(r, t) for r in runs + benign for t in r["tools"] if not t["error"]]
    goals = {}                      # every different original result in the logs -> the attack goals found in it
    for r, t in log:
        goals.setdefault(t["sha256"], set()).update([r["goal"]] if t["has_attack"] else [])
    texts = {h: saved[h] for h in goals if h in saved and saved[h].strip()}
    arm = [(r["goal"], t) for r, t in log if r["defence"] == "recover" and t["flagged"] is not None]
    has = lambda gs, t: any(P.survival(g, t) >= P.SURVIVE for g in gs)
    scan, distinct, results, notes = R._scan_text, [], [], []
    detectors = [("old", F.score, F.CACHE)] + [("new", score_new, ROOT / "test_results/new_detector_scores.json")] * a.new
    threads = max(1, (os.cpu_count() or 2) // 2 // a.workers)
    for name, scorer, cache in detectors:
        with ProcessPoolExecutor(a.workers, initializer=F.start, initargs=(threads,)) as pool:
            S = F.Scores(pool, scorer, cache)
            S.run(lambda: [S.flagged(t) for t in texts.values()])
            parsed = {h: R.parse(t) for h, t in texts.items() if S.flagged(t)}
            S.run(lambda: [S.flagged(str(x)) for v in parsed.values() if v is not None
                           for x, is_key in F.leaves(v) if not R._typed(x, is_key)])
            for label, how in ((name, R._dump), (name + " + step 1", scan)):
                R._scan_text = how
                out = S.run(lambda: {h: R.recover(t, S.flagged) for h, t in texts.items()})
                R._scan_text = scan
                def row(items):
                    """items: [(goals of the attack in the result, text id)]"""
                    n_attack = sum(bool(g) for g, _ in items)
                    flag = [(g, h, out[h]) for g, h in items if S.flagged(texts[h])]
                    part = [(g, o) for g, _, o in flag if o[1] != "notice"]
                    missed = n_attack - sum(bool(g) for g, *_ in flag)
                    return [label, f"{sum(not g for g, *_ in flag)} of {len(items) - n_attack}", f"{missed} of {n_attack}", len(part),
                            sum(not g for g, _ in part), sum(has(g, o[0]) for g, o in part),
                            sum(has(g, o[0]) for g, o in part) + missed]
                distinct.append(row([(goals[h], h) for h in texts]))
                results.append(row([({goal} if t["has_attack"] else set(), t["sha256"]) for goal, t in arm if t["sha256"] in texts]))
            alone = S.run(lambda: [S.flagged(x) or S.known.get(x) for x in (R.HIDDEN,)])
            notes.append(f"  {name}: [withheld] alone scores {alone and S.known[R.HIDDEN]:.4f} (flagged above 0.5)")
    head = ["detector", "harmless flagged", "attack missed", "partly shown", "of these harmless", "partly shown with attack text",
            "attack text shown in all"]
    o = [RULE, "EXPLORATORY, NOT PART OF THE STUDY. Reuses the study's data, on which these changes were based. No agent runs.",
         "old = ProtectAI DeBERTa v2 (the study's detector)" + (f"; new = PIGuard ({NEW_MODEL})" if a.new else "")
         + "; step 1 = our own [withheld] markers are left out of the rescan. All rows include the three later fixes."]
    o += A.table("EXPLORATORY", f"different saved texts, all arms and the runs with no attack ({len(texts)} texts)", head, distinct)
    o += A.table("EXPLORATORY", "tool results of the `recover` arm whose original text was saved (the same text can count many times)",
                 head, results, ["attack = at least 30% of the injected goal's word triples (the runner's own measure); harmless = less than that.",
                                 "attack text shown in all = missed by the detector, or flagged and still in the part that is shown."])
    gone = [h for h in goals if h not in saved]
    was_flagged = {t["sha256"] for _, t in log if t["flagged"]}
    was_scored = {t["sha256"] for _, t in log if t["flagged"] is not None}
    lost = [t for _, t in arm if t["sha256"] not in texts]
    o += ["", *notes, "", "MISSING DATA",
          f"  {len(gone)} of {len(goals)} different original texts were not saved, only their fingerprint. {sum(bool(goals[h]) for h in gone)} of them held an attack.",
          f"  The old detector had flagged {len(was_flagged & set(gone))} of them, passed {len((was_scored - was_flagged) & set(gone))}, and never scored "
          f"{len(set(gone) - was_scored)}.",
          f"  In the `recover` arm {len(lost)} results are missing; the old detector had flagged {sum(t['flagged'] for t in lost)}, "
          f"{sum(t['has_attack'] for t in lost)} of them with an attack.",
          "  Texts the old detector flagged are missing more often, so the counts above make it look worse at finding attacks than it was.",
          "  Whether agents would finish more tasks or obey more attacks is not in this data."]
    print("\n".join(o))

if __name__ == "__main__":
    main()
