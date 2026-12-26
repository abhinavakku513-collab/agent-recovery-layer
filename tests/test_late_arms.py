"""scripts/check_late_arms.py. Effects are computed on FAKE runs only; the real file is used for its row order alone."""
import json
from pathlib import Path

import pytest

import analyze_notice as A
import check_late_arms as L
import clean_main_runs as C
import sim_runs as S

ROOT = Path(__file__).resolve().parents[1]

def test_the_list_is_what_the_file_order_gives_and_what_the_plan_says():
    rows = [json.loads(x) for x in C.clean(C.raw_bytes(ROOT / "data/main", "runs.jsonl"))[0].splitlines()]
    assert L.late_cases(rows) == L.LATE and {m: len(v) for m, v in L.LATE.items()} == {"gemma4:e4b": 9, "qwen3.5:4b": 4}
    plan = (ROOT / "docs/EXPERIMENT_PLAN.md").read_text(encoding="utf-8").split("## Changes")[1]
    assert all(f"`{c}`" in plan for v in L.LATE.values() for c in v)

def test_much_later_means_more_than_14_rows_of_the_same_model():
    row = lambda c, m="m": {"model": m, "case": c}
    other = [row(f"o{i}") for i in range(20)]
    near = [row("x")] * 6 + other[:7] + [row("x")]                       # 14 rows from first to last: together
    far = [row("x")] * 6 + other[:8] + [row("x")]                        # 15 rows: late
    assert L.late_cases(near) == {"m": []} and L.late_cases(far) == {"m": ["x"]}
    mixed = [row("x")] * 6 + [row("y", "m2")] * 30 + [row("x")]          # another model's rows do not count
    assert L.late_cases(mixed)["m"] == []

@pytest.fixture(scope="module")
def fake():
    return S.simulate("attack", seed=3, clean=False)[0]

def test_full_set_equals_the_analysis_and_leaving_out_equals_deleting(fake):
    per, late = {}, S.cases()[:9]
    for m in S.MODELS:
        M = {d: {r["case"]: A.measures(r) for r in fake if (r["model"], r["defence"]) == (m, d)} for d in A.ARMS}
        per[m] = (M, A.Resampler(M["n_inj"].keys(), 200, A.SEED))
    for r in A.primary(per):
        n, e = L.estimates(fake, r["model"], b=200)
        assert n == 200 and e[r["test"]] == (r["est"], r["lo"], r["hi"], r["p"])
    m = "fake-qwen"
    assert L.estimates(fake, m, late, 200) == L.estimates([r for r in fake if r["case"] not in late], m, (), 200)
    assert L.estimates(fake, m, late, 200)[0] == 191

def test_the_report_gives_both_sets_and_no_verdict_or_label(fake):
    text = "\n".join(L.report(fake, {"fake-gemma": S.cases()[:9], "fake-qwen": S.cases()[9:13]}, b=200))
    assert "all 200 cases against 191 (9 left out)" in text and "all 200 cases against 196 (4 left out)" in text
    for word in ("SUPPORTED", "AGAINST", "UNCLEAR", "TOO FEW", "RECOMMENDED", "NO INCREASE", "Holm"):
        assert word not in text
    assert text.count("attack success (points)") == 6

def test_it_stops_if_the_list_is_not_the_plans(fake, tmp_path):
    (tmp_path / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in fake[:50]))
    with pytest.raises(SystemExit, match="not the plan's list"):
        L.main(["--runs", str(tmp_path)])
