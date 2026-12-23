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
