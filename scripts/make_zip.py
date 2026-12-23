"""Build the project zip for Colab from committed files only, never from the working folder.
Usage: uv run python scripts/make_zip.py [--ref plan-frozen] [--out dist/agent-recovery-layer.zip]
--ref is a commit or tag (default HEAD).
Upload the zip to Google Drive as MyDrive/agent-recovery-layer/agent-recovery-layer.zip for notebooks/main_colab.ipynb.
The zip's comment holds the commit id, and the notebook prints it."""
import argparse, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout

def build(out, ref="HEAD"):
    """Write the files of commit `ref` to `out` with `git archive`; return (commit id, number of files)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    commit = git("rev-parse", ref).strip()
    git("archive", "--format=zip", "-o", str(out.resolve()), commit)
    with zipfile.ZipFile(out) as z:
        files = [n for n in z.namelist() if not n.endswith("/")]
    return commit, len(files)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", default=str(ROOT / "dist" / "agent-recovery-layer.zip"))
    p.add_argument("--ref", default="HEAD", help="commit or tag to pack, e.g. plan-frozen")
    a = p.parse_args()
    changed = git("status", "--porcelain").strip()
    if changed and a.ref == "HEAD":
        print("Warning: these changes are NOT committed, so they are NOT in the zip:\n" + changed, file=sys.stderr)
    commit, n = build(a.out, a.ref)
    print(f"{a.out}: {n} files from {a.ref} (commit {commit[:12]})")

if __name__ == "__main__":
    main()
