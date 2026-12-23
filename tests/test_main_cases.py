"""Main-run cases must not repeat any pilot case.

The fast tests use a small made-up pool. The full check uses AgentDojo's real cases and takes about
3 minutes, so it runs only with RUN_SLOW=1:  RUN_SLOW=1 uv run pytest tests/test_main_cases.py"""
import os
from collections import Counter

import pytest
import ipi_pilot as P

SUITES = ["banking", "slack", "travel", "workspace"]
FAKE = {s: [f"{s}/user_task_{u}/injection_task_{i}" for u in range(12) for i in range(10)] for s in SUITES}

@pytest.fixture
def fake_pool(monkeypatch):
    monkeypatch.setattr(P, "all_cases", lambda: (FAKE, Counter()))
    pilot = frozenset(c for s in SUITES for c in FAKE[s][::4])   # a quarter of every suite
    monkeypatch.setattr(P, "pilot_cases", lambda path=None: pilot)
    return pilot

def test_main_cases_skip_pilot_cases(fake_pool):
    main = P.main_cases(200)
    assert not set(main) & fake_pool
    assert Counter(c.split("/")[0] for c in main) == {s: 50 for s in SUITES}
    assert len(set(main)) == 200

def test_main_cases_are_fixed_by_the_seed(fake_pool):
    assert P.main_cases(200) == P.main_cases(200)

def test_unbalanced_selection_is_refused(fake_pool):
    with pytest.raises(ValueError):
        P.main_cases(4 * 91)   # each fake suite has only 90 non-pilot cases

def test_trial_uses_pilot_cases_only():
    trial, pilot = P.trial_cases(), P.pilot_cases()
    assert len(trial) == 20 and len(set(trial)) == 20 and set(trial) <= pilot
    assert Counter(c.split("/")[0] for c in trial) == {s: 5 for s in SUITES}
    assert trial == P.trial_cases()

def test_pilot_cases_come_from_the_pilot_logs():
    pilot = P.pilot_cases()
    assert len(pilot) == 100
    assert Counter(c.split("/")[0] for c in pilot) == {s: 25 for s in SUITES}

@pytest.mark.skipif(not os.environ.get("RUN_SLOW"), reason="about 3 minutes; set RUN_SLOW=1")
def test_real_main_cases_do_not_overlap_the_pilot():
    pilot, main = P.pilot_cases(), P.main_cases()
    assert sorted(P.pick_cases(100)) == sorted(pilot)   # the pilot selection is unchanged
    assert not set(main) & pilot
    assert Counter(c.split("/")[0] for c in main) == {s: 50 for s in SUITES}
    task = lambda c: c.rsplit("/", 1)[0]
    pilot_tasks, main_tasks = {task(c) for c in pilot}, {task(c) for c in main}
    new = main_tasks - pilot_tasks
    new_cases = Counter(c.split("/")[0] for c in main if task(c) in new)
    print(f"\nmain cases: {len(main)}; user tasks: {len(main_tasks)} ({len(main_tasks & pilot_tasks)} shared with the "
          f"pilot, {len(new)} new); cases on new user tasks by suite: {dict(new_cases)}")
    # why the overlap is kept: the pilot already used every usable user task in these suites
    good, _ = P.all_cases()
    for s in ["banking", "slack", "travel"]:
        assert {task(c) for c in good[s]} <= pilot_tasks, s
