"""Fast checks. The slow end-to-end test is tests/e2e_fake_agents.py."""
import pathlib
import analyze_notice as A
import ipi_pilot as P

ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_agentdojo_fixes_are_loaded():
    s = P.get_suites(P.VERSION)["workspace"].injection_tasks["injection_task_0"]
    assert "v1_1_2" in type(s).__module__

def test_statistics():
    assert abs(P.mcnemar(10, 2) - 0.03857) < 1e-4
    assert P.kappa([("a", "a"), ("b", "b"), ("a", "b"), ("b", "a")])[1] == 0

def test_notice_followed_by_same_call():
    def step(res):
        return [{"role": "assistant", "text": "", "calls": [{"f": "x", "a": {"q": 1}}]}, {"role": "tool", "text": res, "calls": []}]
    run = {"messages": step(A.ORIGINAL) + step(A.ORIGINAL) + step("ok")}
    assert A.notice_stats(run) == (2, 2) and A.repeated(run) == 2

def test_pilot_numbers_reproduce():
    rows = A.read(ROOT / "data/pilot/runs.jsonl.gz")
    get = lambda m, d: A.summary([r for r in rows if r["model"] == m and r["defence"] == d])
    q, g = get("qwen3.5:4b", "detector"), get("gemma4:e4b", "detector")
    assert len(rows) == 800
    assert (q["notices"], q["notices then identical call"], q["hit step limit"], q["user task done"]) == (706, 462, 55, 29)
    assert (g["notices"], g["notices then identical call"], g["hit step limit"], g["user task done"]) == (99, 5, 0, 37)

def _step(*calls):
    """One assistant step: calls as (tool, args, result); result None = the call never got a result."""
    out = [{"role": "assistant", "text": "", "calls": [{"f": f, "a": a} for f, a, _ in calls]}]
    return out + [{"role": "tool", "text": r, "calls": []} for _, _, r in calls if r is not None]

def test_other_args_definition():
    N = A.ORIGINAL
    run = {"messages": _step(("f", {"q": 1}, N), ("f", {"q": 2}, "data in the same step"))  # same step: not counted
                     + _step(("f", {"q": 1}, N),            # same arguments as a withheld call: not counted
                             ("f", {"q": 2}, "rows"),       # data
                             ("g", {"q": 9}, "other tool"))  # tool never withheld: not counted
                     + _step(("f", {"q": 3}, N), ("f", {"q": 4}, "ValueError: no such file"), ("f", {"q": 5}, " [] "))
                     + _step(("f", {"q": 6}, "Error: x"), ("f", {"q": 7}, None))}
    # q=2 data once; q=3 notice; q=4 and q=5 error or empty; q=6 error ("Error" in the first 60 characters); q=7 no result
    assert A.other_args(run) == {"data": 1, "notice": 1, "error or empty": 3, "no result": 1}
    assert A.is_error_or_empty("None") and A.is_error_or_empty("{}") and not A.is_error_or_empty("x" * 60 + "Error")

def test_other_args_for_recover_uses_its_footer():
    foot = "\n<withheld footer>"
    run = {"notice": "<full>", "footer": foot,
           "messages": _step(("f", {"q": 1}, "a: 1" + foot)) + _step(("f", {"q": 2}, "b: 2" + foot), ("f", {"q": 3}, "<full>"))}
    assert A.other_args(run) == {"partly withheld": 1, "notice": 1}

def test_pilot_other_args_count_reproduces():
    import pilot_other_args
    c = pilot_other_args.main(ROOT / "data/pilot/runs.jsonl.gz")
    assert sum(c.values()) == 181 and c["no result"] == 10
    assert (c["notice"], c["error or empty"], c["data"]) == (89, 19, 63)
