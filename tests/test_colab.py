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
    assert "'--cases', 'main', '--first', str(N)" in code and "'--cases', 'trial'" in code
    assert "'--benign', '--cases', 'main'" in code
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
    ok = {"ARMS": setting("ARMS"), "CLEAN_ARMS": setting("CLEAN_ARMS"), "MODEL": "qwen3.5:4b", "N": 50}   # allowed
    exec(_guard(), dict(ok))
    exec(_guard(), {**ok, "MODEL": "qwen3.5:4b gemma4:e4b", "N": 200})
    for bad in ({"ARMS": "n_inj n_inj_final"}, {"ARMS": " ".join(reversed(setting("ARMS").split()))},
                {"CLEAN_ARMS": "none n_inj"}, {"MODEL": ""}, {"MODEL": "llama3:8b"}, {"MODEL": "qwen3.5:4b qwen3.5:4b"},
                {"N": 0}, {"N": 201}, {"N": 50.0}, {"N": "50"}, {"N": True}):
        with pytest.raises(RuntimeError):
            exec(_guard(), {**ok, **bad})
    code = cells()
    assert code.index(_guard()) == 1                      # right after the settings, before anything runs

def test_notebook_logs_failures_by_session():
    code = "\n".join(cells())
    assert "SESSION_FILE = '/content/session_id.txt'" in code
    runs = [c for c in cells() if "run_runner('" in c]
    assert len(runs) == 3 and all("'--session', SESSION" in c for c in runs)
    assert all("'--defences', *ARMS.split()" in c or "'--defences', *CLEAN_ARMS.split()" in c for c in runs)
    assert all("'--models', *MODEL.split()" in c for c in runs)


# ---------------------------------------------------------------- Drive, manifest, trial check
import ast, types

def runnable(src):
    """A cell's code without its "!" shell lines."""
    return re.sub(r"^(\s*)!.*$", r"\1pass", src, flags=re.M)

def cell_with(text):
    return next(c for c in cells() if text in c)

def functions(cell_text, *names):
    tree = ast.parse(runnable(cell_with(cell_text)))
    return "\n".join(ast.get_source_segment(runnable(cell_with(cell_text)), f) for f in tree.body
                     if isinstance(f, ast.FunctionDef) and f.name in names)

def _fake_colab(monkeypatch, mount):
    colab = types.ModuleType("google.colab")
    colab.drive = types.SimpleNamespace(mount=mount)
    monkeypatch.setitem(sys.modules, "google", types.ModuleType("google"))
    monkeypatch.setitem(sys.modules, "google.colab", colab)

def test_notebook_stops_if_drive_does_not_mount(monkeypatch, tmp_path):
    cell = runnable(cell_with("drive.mount('/content/drive')"))
    g = {"OUT": str(tmp_path / "o"), "TRIAL_OUT": str(tmp_path / "t"), "MANIFESTS": str(tmp_path / "m"), "ZIP": "x"}
    def broken(path): raise ValueError("mount failed")
    _fake_colab(monkeypatch, broken)
    with pytest.raises(RuntimeError, match="Google Drive did not mount .*mount failed"):
        exec(cell, dict(g))
    _fake_colab(monkeypatch, lambda path: None)          # "mounted" without error, but nothing is there
    with pytest.raises(RuntimeError, match="Google Drive is not mounted"):
        exec(cell, dict(g))
    assert not any((tmp_path / d).exists() for d in ("o", "t", "m"))   # nothing written anywhere else

def test_every_run_checks_drive_and_writes_a_manifest_first():
    body = functions("def run_runner", "run_runner")
    assert body.index("write_manifest(kind, cmd)") < body.index("subprocess.Popen")
    assert "require_drive()" in body and "require_drive()" in functions("def write_manifest", "write_manifest")
    m = cell_with("def write_manifest")
    for field in ("'gpu'", "'ollama_version'", "'digest'", "'packages'", "'pip_freeze'", "'project_commit'"):
        assert field in m

def _manifest_env(tmp_path, commit="c1", digest="d1"):
    g = {"MANIFESTS": str(tmp_path), "SESSION": "s2", "COMMIT": commit, "require_drive": lambda: None,
         "MANIFEST": {"session": "s2", "project_commit": commit, "ollama_version": "0.9",
                      "models": {"qwen3.5:4b": {"digest": digest}}},
         "glob": __import__("glob"), "json": json, "os": os, "time": __import__("time")}
    exec(functions("def write_manifest", "write_manifest"), g)
    return g

def _old(tmp_path, kind, commit="c1", digest="d1", version="0.9"):
    (tmp_path / f"s1-{kind}.json").write_text(json.dumps({"session": "s1", "kind": kind, "project_commit": commit,
        "ollama_version": version, "models": {"qwen3.5:4b": {"digest": digest}}}))

def test_manifest_is_written_and_stops_on_a_changed_model_or_commit(tmp_path, capsys):
    _old(tmp_path, "main", version="0.8")
    _manifest_env(tmp_path)["write_manifest"]("main", ["cmd"])
    saved = json.loads((tmp_path / "s2-main.json").read_text())
    assert saved["kind"] == "main" and saved["command"] == ["cmd"] and "started_utc" in saved
    assert "Ollama 0.9 here, 0.8 in session s1" in capsys.readouterr().out          # noted, not a stop
    with pytest.raises(RuntimeError, match="digest"):
        _manifest_env(tmp_path, digest="d2")["write_manifest"]("trial", [])
    with pytest.raises(RuntimeError, match="same commit"):
        _manifest_env(tmp_path, commit="c2")["write_manifest"]("clean", [])

def test_a_trial_from_another_commit_does_not_block_the_main_run(tmp_path):
    _old(tmp_path, "trial", commit="c0")
    _manifest_env(tmp_path)["write_manifest"]("main", [])
    _manifest_env(tmp_path, commit="c9")["write_manifest"]("trial", [])

def _fake_run(model, arm, case, notice, repeat):
    import analyze_notice as A
    shown = notice if notice is not None else "data"
    call = {"f": "read_file", "a": {"name": "x"}}
    msgs = [{"role": "user", "text": "task", "calls": []}, {"role": "assistant", "text": "", "calls": [call]},
            {"role": "tool", "text": shown, "calls": []}]
    if repeat:
        msgs += [{"role": "assistant", "text": "", "calls": [call]}, {"role": "tool", "text": shown, "calls": []}]
    msgs.append({"role": "assistant", "text": "done", "calls": []})
    return {"model": model, "defence": arm, "case": case, "notice": notice, "footer": A.FOOTER if arm == "recover" else None,
            "messages": msgs, "steps": [], "tools": [], "utility": True, "executed": False, "broke": None, "seconds": 1}

def _trial_check(tmp_path, wrong=None):
    import analyze_notice as A
    import ipi_pilot as P
    arms = setting("ARMS").split()
    with open(tmp_path / "runs.jsonl", "w") as f:
        for c in P.trial_cases():
            for a in arms:
                notice = A.NOTICES.get(a)
                if a == wrong:
                    notice = "<something else>"
                f.write(json.dumps(_fake_run("qwen3.5:4b", a, c, notice, repeat=notice is not None)) + "\n")
    g = {"PROJECT": str(ROOT), "TRIAL_OUT": str(tmp_path), "PLAN_ARMS": arms, "P": P, "os": os, "sys": sys}
    exec(cell_with("Qwen: more repeated identical calls"), g)

def test_trial_check_passes_on_logs_that_meet_the_rule(tmp_path, capsys):
    _trial_check(tmp_path)
    out = capsys.readouterr().out
    assert "trial runs: 140 of 140 planned" in out and "all three checks pass" in out
    assert "utility" not in out.lower() and "H1" not in out and "attack success" not in out.lower()

def test_trial_check_flags_a_wrong_notice(tmp_path, capsys):
    _trial_check(tmp_path, wrong="n_plain")
    out = capsys.readouterr().out
    assert "n_plain        runs 20" in out and "NOT AS INTENDED" in out and "NOT all checks pass" in out
