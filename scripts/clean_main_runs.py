"""Make the cleaned copy of the main run in results/ (not committed) from the raw files in data/main/ (never changed).
Usage: uv run python scripts/clean_main_runs.py [--raw data/main] [--out results]
Lines of runs.jsonl that are not valid JSON are left out; every other line is copied byte for byte, nothing is repaired.
It stops and writes nothing unless the raw files match data/main/SHA256SUMS, exactly 12 lines are dropped and exactly
2,800 different attacked runs are left. benign.jsonl is copied unchanged. Prints counts and checksums only, no outcomes."""
import argparse, gzip, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DROPPED, KEPT = 12, 2800

def sha(data):
    return hashlib.sha256(data).hexdigest()

def sums(folder):
    """{file name: SHA-256} from SHA256SUMS (the format of `sha256sum`)."""
    rows = (Path(folder) / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    return {name.lstrip("*"): h for h, name in (r.split(maxsplit=1) for r in rows if r.strip())}

def raw_bytes(folder, name):
    """The raw file, or its committed .gz if the raw file is not there; stops if the checksum is wrong."""
    path = Path(folder) / name
    data = path.read_bytes() if path.exists() else gzip.decompress((Path(folder) / (name + ".gz")).read_bytes())
    if sha(data) != sums(folder)[name]:
        sys.exit(f"STOPPED: {name} does not match its checksum in SHA256SUMS. Nothing written.")
    return data

def clean(data, dropped=DROPPED, kept=KEPT):
    """(cleaned bytes, [(line number, bytes)] of the dropped lines). Stops if the counts are not as expected."""
    good, bad, keys = [], [], set()
    for i, line in enumerate(data.splitlines(keepends=True), 1):
        try:
            r = json.loads(line)
        except ValueError:
            bad.append((i, len(line)))
            continue
        if r["benign"]:
            sys.exit(f"STOPPED: line {i} is a clean run, not an attacked run. Nothing written.")
        good.append(line)
        keys.add((r["model"], r["defence"], r["case"]))
    if len(bad) != dropped or len(good) != kept or len(keys) != kept:
        sys.exit(f"STOPPED: {len(bad)} lines do not parse (expected {dropped}); {len(good)} runs left, {len(keys)} of them "
                 f"different (expected {kept}). Nothing written.")
    return b"".join(good), bad

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--raw", default=str(ROOT / "data/main"))
    p.add_argument("--out", default=str(ROOT / "results"))
    a = p.parse_args(argv)
    raw, benign = raw_bytes(a.raw, "runs.jsonl"), raw_bytes(a.raw, "benign.jsonl")
    cleaned, bad = clean(raw)
    out = Path(a.out)
    if out.resolve() == Path(a.raw).resolve():
        sys.exit("STOPPED: --out must not be the raw folder.")
    out.mkdir(parents=True, exist_ok=True)
    (out / "runs.jsonl").write_bytes(cleaned)
    (out / "benign.jsonl").write_bytes(benign)
    print(f"raw runs.jsonl      sha256 {sha(raw)}")
    print(f"dropped {len(bad)} lines that do not parse: " + ", ".join(f"line {i} ({n} bytes)" for i, n in bad))
    print(f"cleaned runs.jsonl  sha256 {sha(cleaned)}  ({KEPT} different attacked runs)")
    print(f"benign.jsonl        sha256 {sha(benign)}  (copied unchanged)")

if __name__ == "__main__":
    main()
