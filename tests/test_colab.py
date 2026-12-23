"""The Colab zip and notebook. The last test unzips a real build and runs the notebook's case check on it
(about 3 minutes, only with RUN_SLOW=1)."""
import json, os, re, subprocess, sys, zipfile
from pathlib import Path

import pytest
import make_zip

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks/main_colab.ipynb"

def cells(kind="code"):
    nb = json.loads(NB.read_text(encoding="utf-8"))
    return ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == kind]

def setting(name):
    return re.search(rf"^{name} = '([^']*)'", cells()[0], re.M).group(1)

def test_zip_holds_committed_files_only(tmp_path):
    commit, n = make_zip.build(tmp_path / "p.zip")
    committed = make_zip.git("ls-tree", "-r", "--name-only", "HEAD").split()
    with zipfile.ZipFile(tmp_path / "p.zip") as z:
        assert sorted(x for x in z.namelist() if not x.endswith("/")) == sorted(committed)
        assert z.comment.decode() == commit
    assert n == len(committed) and "data/pilot/runs.jsonl.gz" in committed

def test_zip_can_pack_an_older_commit(tmp_path):
    first = make_zip.git("rev-list", "--max-parents=0", "HEAD").split()[0]
    commit, _ = make_zip.build(tmp_path / "old.zip", ref=first)
    with zipfile.ZipFile(tmp_path / "old.zip") as z:
        assert commit == first and z.comment.decode() == first
        assert sorted(x for x in z.namelist() if not x.endswith("/")) == sorted(make_zip.git("ls-tree", "-r", "--name-only", first).split())

def test_notebook_runs_the_planned_arms_without_cloning():
    code = "\n".join(cells())
    plan = (ROOT / "docs/EXPERIMENT_PLAN.md").read_text(encoding="utf-8")
    arms = re.findall(r"^\| `(\w+)` \|", plan, re.M)
    assert setting("ARMS").split() == arms
    assert setting("CLEAN_ARMS").split() == ["none", "n_inj", "sanitizer"]
    assert "run --cases main" in code and "run --cases trial" in code and "--benign --cases main" in code
    assert "git clone" not in code and "%%writefile" not in code
    assert "/content/drive/MyDrive/" in setting("DRIVE_DIR")
    for flag in ("RUN_TRIAL", "RUN_MAIN", "RUN_CLEAN"):   # nothing runs until the owner switches it on
        assert re.search(rf"^{flag} = False", cells()[0], re.M)

@pytest.mark.skipif(not os.environ.get("RUN_SLOW"), reason="about 3 minutes; set RUN_SLOW=1")
def test_case_check_cell_on_an_unzipped_build(tmp_path):
    # Real zips come from HEAD. Here a snapshot commit of the tracked files (`git stash create`, which leaves the working
    # folder alone) lets the check run on code that is not committed yet. New, untracked files are not in it.
    snapshot = make_zip.git("stash", "create").strip() or "HEAD"
    make_zip.build(tmp_path / "p.zip", ref=snapshot)
    with zipfile.ZipFile(tmp_path / "p.zip") as z:
        z.extractall(tmp_path / "project")
    check = next(c for c in cells() if "overlap with pilot cases" in c)
    prelude = f"PROJECT = {str(tmp_path / 'project')!r}\nARMS = {setting('ARMS')!r}\nCLEAN_ARMS = {setting('CLEAN_ARMS')!r}\n"
    r = subprocess.run([sys.executable, "-c", prelude + check], cwd=tmp_path, capture_output=True, text=True)
    print(r.stdout)
    assert "main cases: 200 | overlap with pilot cases: 0" in r.stdout
    assert "trial cases: 20 | all are pilot cases: True" in r.stdout
    # until the main arms exist in the runner (docs/PROMPTS.md, prompt 2) the cell must stop with this message
    assert r.returncode == 0 or "are not in src/ipi_pilot.py yet" in r.stderr, r.stderr[-2000:]

def _guard():
    return next(c for c in cells() if "Never split the work by arm" in c)

def test_notebook_refuses_to_split_the_work_by_arm():
    ok = {"ARMS": setting("ARMS"), "CLEAN_ARMS": setting("CLEAN_ARMS"), "MODELS": "qwen3.5:4b"}   # one model: allowed
    exec(_guard(), dict(ok))
    for bad in ({"ARMS": "n_inj n_inj_final"}, {"ARMS": " ".join(reversed(setting("ARMS").split()))},
                {"CLEAN_ARMS": "none n_inj"}, {"MODELS": ""}):
        with pytest.raises(RuntimeError):
            exec(_guard(), {**ok, **bad})
    code = cells()
    assert code.index(_guard()) == 1                      # right after the settings, before anything runs

def test_notebook_logs_failures_by_session():
    code = "\n".join(cells())
    assert "SESSION_FILE = '/content/session_id.txt'" in code
    runs = [c for c in cells() if "python src/ipi_pilot.py run" in c]
    assert len(runs) == 3 and all("--session {SESSION}" in c for c in runs)
    assert all("--defences {ARMS}" in c or "--defences {CLEAN_ARMS}" in c for c in runs)
