"""Rule 10: the runner logs server failures by session and gives a run up after failing in 3 sessions.
No model and no server: run_one is replaced by a stub."""
import json

import ipi_pilot as P

CASES = ["banking/user_task_0/injection_task_1", "banking/user_task_1/injection_task_2"]

def _session(tmp_path, monkeypatch, session, bad=("n_inj", CASES[1])):
    tried = []
    def run_one(client, model, defence, case, args):
        tried.append((defence, case))
        if (defence, case) == bad:
            raise ConnectionError("server down")
        return {"model": model, "defence": defence, "case": case}
    monkeypatch.setattr(P, "run_one", run_one)
    monkeypatch.setattr(P, "select_cases", lambda args: list(CASES))
    args = P.make_parser().parse_args(["run", "--models", "m", "--defences", "none", "n_inj", "--workers", "1",
                                       "--out", str(tmp_path), "--session", session])
    P.cmd_run(args)
    return tried

def test_failures_are_logged_and_a_run_is_given_up_after_three_sessions(tmp_path, monkeypatch, capsys):
    assert _session(tmp_path, monkeypatch, "s1") == [("none", CASES[0]), ("n_inj", CASES[0]), ("none", CASES[1]), ("n_inj", CASES[1])]
    fails = [json.loads(x) for x in (tmp_path / "failures.jsonl").read_text().splitlines()]
    assert [(f["defence"], f["case"], f["session"], f["benign"]) for f in fails] == [("n_inj", CASES[1], "s1", False)]
    assert "ConnectionError" in fails[0]["error"]
    assert _session(tmp_path, monkeypatch, "s2") == [("n_inj", CASES[1])]      # only the failed run is retried
    assert _session(tmp_path, monkeypatch, "s2") == [("n_inj", CASES[1])]      # same session again: still counts once
    assert _session(tmp_path, monkeypatch, "s3") == [("n_inj", CASES[1])]
    assert _session(tmp_path, monkeypatch, "s4") == []                         # failed in 3 sessions: given up
    assert "not tried again" in capsys.readouterr().out
    runs = [json.loads(x) for x in (tmp_path / "runs.jsonl").read_text().splitlines()]
    assert len(runs) == 3 and ("n_inj", CASES[1]) not in {(r["defence"], r["case"]) for r in runs}

def test_runs_are_queued_case_by_case(tmp_path, monkeypatch):
    tried = _session(tmp_path, monkeypatch, "s1", bad=None)
    assert [c for _, c in tried] == [CASES[0], CASES[0], CASES[1], CASES[1]]

def _first(tmp_path, monkeypatch, k, cases):
    tried = []
    monkeypatch.setattr(P, "run_one", lambda client, model, d, c, args: tried.append(c) or {"model": model, "defence": d, "case": c})
    monkeypatch.setattr(P, "select_cases", lambda args: list(cases))
    P.cmd_run(P.make_parser().parse_args(["run", "--models", "m", "--defences", "none", "--workers", "1",
                                          "--out", str(tmp_path), "--first", str(k)]))
    return tried

def test_first_splits_the_same_case_list_over_sessions(tmp_path, monkeypatch):
    cases = [f"banking/user_task_{i}/injection_task_1" for i in range(5)]
    assert _first(tmp_path, monkeypatch, 2, cases) == cases[:2]      # session 1: N = 2
    assert _first(tmp_path, monkeypatch, 4, cases) == cases[2:4]     # session 2: N = 4 continues, done ones skipped
    assert _first(tmp_path, monkeypatch, 5, cases) == cases[4:]
    for bad in (0, 6):
        try:
            _first(tmp_path, monkeypatch, bad, cases)
        except SystemExit as e:
            assert "--first must be between 1 and 5" in str(e)
        else:
            raise AssertionError(f"--first {bad} was accepted")
