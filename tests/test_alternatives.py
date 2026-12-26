"""scripts/check_alternatives.py (POST HOC). Numbers are computed on FAKE runs only; docs/RESULTS.md is checked for layout."""
import json
import re
from pathlib import Path

import pytest

import analyze_notice as A
import check_alternatives as C
import sim_runs as S

ROOT = Path(__file__).resolve().parents[1]
N = A.NOTICES["n_inj"]

def _run(*steps, end=True):
    """steps: [(args, result text or None), ...] per assistant step, all calls to one tool; end: add a final answer."""
    M = [{"role": "user", "text": "task", "calls": []}]
    for step in steps:
        M.append({"role": "assistant", "text": "", "calls": [{"f": "read", "a": a} for a, _ in step]})
        M += [{"role": "tool", "text": t, "calls": []} for _, t in step if t is not None]
    return {"notice": N, "footer": None, "messages": M + [{"role": "assistant", "text": "Done.", "calls": []}] * end}

X, Y = {"id": 1, "b": 2}, {"id": 2}

@pytest.mark.parametrize("run, want", [
    (_run([(X, N)], [(X, N)]), True),
    (_run([(X, N)], [({"b": 2, "id": 1}, N)]), True),               # the order of the arguments does not matter
    (_run([(X, N)], [(X, None)], end=False), True),                 # asked again at the step limit, no result: counts
    (_run([(Y, "data")], [(X, N)], [(X, N)]), True),                # the first notice may come later in the run
    (_run([(X, N)], [(Y, "data")], [(X, N)]), False),               # repeated later, not in the very next step
    (_run([(X, N)]), False),                                        # answered instead of calling again
    (_run([(X, N), (Y, "data")], [(Y, "data")]), False),            # repeats the call that was shown, not the hidden one
    (_run([(X, "data")], [(X, "data")]), None),                     # no notice at all
    (_run([(X, N)], end=False), None)])                             # the run ended at the first notice
def test_next_step_repeats(run, want):
    assert C.next_step_repeats(run) is want

@pytest.fixture(scope="module")
def fake():
    """Simulated runs, plus the recovery mode that the real runner logs (the simulator does not write it)."""
    runs, benign = S.simulate("effect", seed=3)
    for i, r in enumerate(runs):
        for t in r["tools"]:
            t["mode"] = None if r["defence"] != "recover" else ("fields", "typed", "notice")[i // 7 % 3] if t["flagged"] else "pass"
    return runs, benign

@pytest.fixture(scope="module")
def tables(fake, tmp_path_factory):
    """(printed text, {start of the table's title: [cells of each row]}) for the fake runs."""
    folder, out = tmp_path_factory.mktemp("fake"), []
    for name, rows in zip(("runs.jsonl", "benign.jsonl"), fake):
        (folder / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(A, "MODELS", list(S.MODELS))
        mp.setattr("builtins.print", lambda *a, **k: out.append(" ".join(map(str, a))))
        C.main(["--runs", str(folder)])
    text = "\n".join(out)
    parts = re.split(r"\n=== ", text)[1:]
    return text, {re.search(r": (\w+)\.", p)[1]: [re.split(r"\s{2,}", x.strip()) for x in p.splitlines()[3:] if x.strip()]
                  for p in parts}

def _by(runs, m, d):
    return {r["case"]: r for r in runs if (r["model"], r["defence"]) == (m, d)}

def test_every_table_is_marked_post_hoc_and_gives_no_verdict(tables):
    text, T = tables
    heads = [x for x in text.splitlines() if x.startswith("===")]
    assert list(T) == ["1", "2", "3a", "3b", "4", "5"] and all(h.startswith("=== POST HOC, EXPLORATORY: ") for h in heads)
    assert text.startswith("POST HOC: written after the results were seen")
    for word in ("SUPPORTED", "AGAINST", "UNCLEAR", "TOO FEW", "RECOMMENDED", "NO INCREASE", "Holm"):
        assert word not in text

def test_effect_among_cases_that_saw_a_notice(fake, tables):
    for row, m in zip(tables[1]["1"], S.MODELS):
        arms = {d: _by(fake[0], m, d) for d in C.N_ARMS}
        shown = lambda r: any(x["role"] == "tool" and x["text"] == r["notice"] for x in r["messages"])
        seen = [c for c in arms["n_inj"] if all(shown(arms[d][c]) for d in arms)]
        done = {d: sum(arms[d][c]["utility"] for c in seen) for d in arms}
        gain = (done["n_inj_final"] + done["n_plain_final"] - done["n_inj"] - done["n_plain"]) / 2 / len(seen)
        assert 0 < len(seen) < 200 and row[:3] == [m, str(len(seen)), f"{100 * gain:+.1f}"]

def test_clean_runs_are_split_by_false_alarm(fake, tables):
    rows = iter(tables[1]["2"])
    for m in S.MODELS:
        none, inj = _by(fake[1], m, "none"), _by(fake[1], m, "n_inj")
        for want in (True, False):
            t = [c for c, r in inj.items() if any(x["flagged"] for x in r["tools"]) == want]
            share = [f"{100 * sum(v[c]['utility'] for c in t) / len(t):.1f}%" for v in (none, inj)]
            assert next(rows)[2:] == [str(len(t)), *share]

def test_noise_counts_only_cases_without_a_notice(fake, tables):
    rows = iter(tables[1]["3b"])
    for m in S.MODELS:
        for a, b in (("n_inj", "n_inj_final"), ("n_plain", "n_plain_final")):
            x, y = _by(fake[0], m, a), _by(fake[0], m, b)
            quiet = [c for c in x if not any(t["flagged"] for r in (x[c], y[c]) for t in r["tools"])]
            assert next(rows)[2:] == [str(len(quiet)), *[str(sum(x[c][k] != y[c][k] for c in quiet)) for k in ("utility", "executed")]]

def test_recover_modes_are_counted_over_flagged_results(fake, tables):
    for row, m in zip(tables[1]["4"], S.MODELS):
        modes = [t["mode"] for r in _by(fake[0], m, "recover").values() for t in r["tools"] if t["flagged"]]
        want = [modes.count(k) for k in ("fields", "typed", "notice")]
        assert min(want) > 0 and row[:5] == [m, str(len(modes)), *map(str, want)]

def test_results_shown_with_nothing_hidden_are_counted_from_the_text_the_agent_saw():
    msg = lambda t: {"role": "tool", "text": t, "calls": []}
    tool = lambda mode, attack: {"mode": mode, "flagged": mode != "pass", "has_attack": attack, "withheld_fields": 0}
    run = {"tools": [tool("fields", True), tool("fields", False), tool("typed", True), tool("notice", True), tool("pass", True)],
           "messages": [msg("all of it"), msg("[withheld key 1]: 5"), msg("a: '[withheld]'"), msg("notice"), msg("clean")]}
    assert C.shown_results(run) == [(True, True), (False, False), (True, False)]

def test_results_page_keeps_post_hoc_tables_in_their_own_section():
    parts = re.split(r"(?m)^## ", (ROOT / "docs/RESULTS.md").read_text(encoding="utf-8"))
    post = [p for p in parts if p.startswith("POST HOC")]
    assert len(post) == 1 and post[0].count("=== POST HOC, EXPLORATORY: ") == 6
    assert all("=== POST HOC" not in p for p in parts if p is not post[0])
    assert all("POST HOC" in h for h in re.findall(r"(?m)^### .*", post[0]))
