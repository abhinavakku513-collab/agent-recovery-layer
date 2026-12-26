"""The raw main-run files, the cleaning script and the pre-analysis checks. No outcomes are computed or printed here."""
import gzip, hashlib, json
from pathlib import Path

import pytest

import analyze_notice as A
import check_main_runs as K
import clean_main_runs as C

DATA = Path(__file__).resolve().parents[1] / "data/main"

def _line(i, **kw):
    return (json.dumps({"model": "m", "defence": "none", "case": f"c{i}", "benign": False, **kw}) + "\n").encode()

def test_committed_files_match_their_checksums():
    sums = C.sums(DATA)
    assert {"runs.jsonl", "runs.jsonl.gz", "benign.jsonl", "benign.jsonl.gz"} <= set(sums)
    assert {n for n in sums if n.startswith("manifests/")} == {f"manifests/{f.name}" for f in (DATA / "manifests").glob("*")}
    for name, want in sums.items():
        data = gzip.decompress((DATA / f"{name}.gz").read_bytes()) if name.endswith(".jsonl") else (DATA / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == want, name

def test_the_real_file_loses_exactly_the_broken_lines():
    raw = C.raw_bytes(DATA, "runs.jsonl")
    cleaned, bad = C.clean(raw)
    lines, dropped = raw.splitlines(keepends=True), {i for i, _ in bad}
    assert len(dropped) == 12 and cleaned == b"".join(x for i, x in enumerate(lines, 1) if i not in dropped)

def test_cleaning_keeps_good_lines_byte_for_byte():
    data = _line(1) + b'roken"}\n' + b'{"case":  "c2", "model": "m", "defence": "none", "benign": false}\n'
    cleaned, bad = C.clean(data, dropped=1, kept=2)
    assert bad == [(2, 8)] and cleaned == data.replace(b'roken"}\n', b"")

@pytest.mark.parametrize("data", [
    _line(1) + _line(2),                               # nothing to drop
    _line(1) + b"x\n" + b"y\n" + _line(2),             # one broken line too many
    _line(1) + b"x\n",                                 # a run is missing
    _line(1) + b"x\n" + _line(1),                      # the same run twice
    _line(1) + b"x\n" + _line(2, benign=True)])        # a clean run among the attacked runs
def test_cleaning_stops_on_unexpected_counts(data):
    with pytest.raises(SystemExit, match="STOPPED"):
        C.clean(data, dropped=1, kept=2)

def test_a_changed_raw_file_is_refused_and_nothing_is_written(tmp_path):
    (tmp_path / "runs.jsonl").write_bytes(_line(1))
    (tmp_path / "SHA256SUMS").write_text("0" * 64 + " *runs.jsonl\n")
    with pytest.raises(SystemExit, match="does not match its checksum"):
        C.main(["--raw", str(tmp_path), "--out", str(tmp_path / "out")])
    assert not (tmp_path / "out").exists()

def _run(arm, text, flagged, original="data"):
    return {"defence": arm, "notice": A.NOTICES.get(arm), "footer": A.FOOTER if arm == "recover" else None,
            "tools": [{"sha256": hashlib.sha256(original.encode()).hexdigest(), "flagged": flagged}],
            "messages": [{"role": "tool", "text": text}]}

def test_notice_check():
    N = A.NOTICES
    good = [_run("none", "data", None), _run("n_inj", N["n_inj"], True), _run("recover", "part" + A.FOOTER, True)]
    assert K.check_notices(good) == ({}, 3, 0)
    for wrong in (_run("n_plain", N["n_inj"], True), _run("none", "other", None), _run("n_inj", "data", False)):
        assert K.check_notices(good + [wrong])[0]      # wrong notice; changed result; same text flagged differently

def test_manifest_check_lists_every_difference(tmp_path):
    files = sorted((DATA / "manifests").glob("*.json"))
    rows = [{"model": m} for m in A.MODELS]
    for f in files:
        (tmp_path / f.name).write_bytes(f.read_bytes())
    assert K.manifest_report(tmp_path, rows, rows)[1] == []
    m = json.loads(files[-1].read_text(encoding="utf-8"))
    m["project_commit"], m["packages"]["openai"], m["pip_freeze"][0] = "abc", "0", "x==0"
    m["models"]["qwen3.5:4b"]["digest"] = "other"
    (tmp_path / files[-1].name).write_text(json.dumps(m))
    text = "\n".join(K.manifest_report(tmp_path, rows, rows)[1])
    for part in ("not 988f697", "packages differs", "pip freeze differs", "2 different digests"):
        assert part in text
