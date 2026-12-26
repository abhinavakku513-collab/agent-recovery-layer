"""Checks of the finished main run before any analysis. Changes nothing.
Usage: uv run python scripts/check_main_runs.py [--runs results] [--manifests data/main/manifests]   (about 3 minutes)
Prints completeness, set-up and logging checks only: no task completion, attack success, repeats, H1, H2 or H3, and
nothing that compares arms."""
import argparse, hashlib, json, sys
from collections import Counter, defaultdict
from pathlib import Path

import analyze_notice as A

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "988f697"     # as logged in the manifests: the id before the history was tidied (docs/PROVENANCE.md)
CTX = 16384            # the runner's --ctx; it stops a run when a prompt has CTX - 64 tokens or more
SAME = ["project_commit", "source_sha256", "gpu", "ollama_version", "ollama_env", "python", "platform", "packages"]

def tool_pairs(run):
    """(logged tool record, text the agent saw). A run stopped by the model's own error can have records whose message
    was not kept; those are left out and counted by check_notices."""
    return list(zip(run["tools"], [m["text"] for m in run["messages"] if m["role"] == "tool"]))

def check_notices(rows):
    """(problems, tool results checked, records without a message). In every arm except the sanitizer, an unflagged result
    must reach the agent unchanged (same SHA-256) and a flagged one must be the arm's notice or, for recover, end with
    the footer. The same text must get the same flag everywhere."""
    bad, n, unseen, flags = Counter(), 0, 0, defaultdict(set)
    for r in rows:
        arm, shown = r["defence"], [m for m in r["messages"] if m["role"] == "tool"]
        unseen += max(0, len(r["tools"]) - len(shown))
        if len(shown) > len(r["tools"]):
            bad["more tool messages than tool records"] += 1
        if r["notice"] != A.NOTICES.get(arm) or r["footer"] != (A.FOOTER if arm == "recover" else None):
            bad[f"{arm}: logged notice or footer is not the plan's text"] += 1
        for t, text in tool_pairs(r):
            n += 1
            same = hashlib.sha256(text.encode("utf-8")).hexdigest() == t["sha256"]
            if arm == "sanitizer":
                continue
            if t["flagged"]:
                ok = text == A.NOTICES[arm] or arm == "recover" and text.endswith(A.FOOTER)
                bad[f"{arm}: flagged result not replaced by the plan's notice"] += not ok
            else:
                bad[f"{arm}: unflagged result changed"] += not same
            if t["flagged"] is not None:
                flags[t["sha256"]].add(t["flagged"])
    bad["same text flagged in one run and not in another"] = sum(len(v) > 1 for v in flags.values())
    return {k: v for k, v in bad.items() if v}, n, unseen

def overflows(rows):
    """Counts per model: runs the runner stopped because the context was full, runs with a prompt at the limit, and runs
    where a later prompt was shorter than an earlier one (a sign of silent truncation)."""
    out = defaultdict(Counter)
    for r in rows:
        p = [s["prompt_tokens"] for s in r["steps"]]
        out[r["model"]]["stopped: context full"] += "context" in (r["broke"] or "").lower()
        out[r["model"]]["prompt at the limit"] += any(x >= CTX - 64 for x in p)
        out[r["model"]]["prompt got shorter"] += any(b < a for a, b in zip(p, p[1:]))
    return {m: dict(c) for m, c in sorted(out.items())}

def spread(rows):
    """{model: [(case, rows between its first and last arm)]}: how far apart in the file the arms of one case are."""
    pos, seen = defaultdict(list), Counter()
    for r in rows:
        seen[r["model"]] += 1
        pos[r["model"], r["case"]].append(seen[r["model"]])
    out = defaultdict(list)
    for (m, c), v in pos.items():
        out[m].append((c, max(v) - min(v) + 1))
    return out

def manifest_report(folder, runs, benign):
    files = sorted(Path(folder).glob("*.json"))
    M = [(f.name, json.loads(f.read_text(encoding="utf-8"))) for f in files]
    lines, bad = [f"{len(M)} manifests"], []
    for name, m in M:
        lines.append(f"  {name}: commit {m['project_commit'][:7]}, started {m['started_utc']} UTC, models {m['settings']['MODEL']}")
        if not m["project_commit"].startswith(COMMIT):
            bad.append(f"{name}: commit {m['project_commit'][:12]}, not {COMMIT}")
        cmd = m["command"]
        arms = cmd[cmd.index("--defences") + 1:cmd.index("--session")]
        if arms != (A.CLEAN_ARMS if m["kind"] == "clean" else A.ARMS):
            bad.append(f"{name}: arms {arms}")
        if name != f"{m['session']}-{m['kind']}.json":
            bad.append(f"{name}: file name does not match its session and kind")
    ref = M[0][1]
    for name, m in M[1:]:
        bad += [f"{name}: {k} differs from {M[0][0]}" for k in SAME if m[k] != ref[k]]
        diff = sorted(set(m["pip_freeze"]) ^ set(ref["pip_freeze"]))
        if diff:
            bad.append(f"{name}: pip freeze differs from {M[0][0]}: {diff}")
    digests = defaultdict(set)
    for _, m in M:
        for k, v in m["models"].items():
            digests[k].add(v["digest"])
    for k, v in sorted(digests.items()):
        lines.append(f"  {k}: digest {', '.join(sorted(v))}")
        if len(v) > 1:
            bad.append(f"{k}: {len(v)} different digests")
    lines.append(f"  main packages: {ref['packages']}")
    lines.append(f"  Ollama {ref['ollama_version']}; {ref['gpu']}; {len(ref['pip_freeze'])} packages in pip freeze")
    for kind, rows in (("main", runs), ("clean", benign)):
        have = {x for _, m in M if m["kind"] == kind for x in m["settings"]["MODEL"].split()}
        bad += [f"no {kind} manifest for {x}" for x in sorted({r["model"] for r in rows} - have)]
    return lines, bad

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", default=str(ROOT / "results"))
    p.add_argument("--manifests", default=str(ROOT / "data/main/manifests"))
    a = p.parse_args(argv)
    runs, benign, failures = A.load(a.runs)
    sys.path.insert(0, str(ROOT / "src"))
    import ipi_pilot as P
    expected, pilot = P.main_cases(), P.pilot_cases()
    res, bad = A.check(runs, benign, expected, failures), []
    bad += res["problems"]
    cases = {r["case"] for r in runs}
    if cases != set(expected):
        bad.append("the attacked cases are not exactly main_cases()")
    if cases & pilot:
        bad.append(f"{len(cases & pilot)} attacked cases are pilot cases")
    print("1. Completeness")
    print(f"  attacked runs {len(runs)}, clean runs {len(benign)}; extra copies {sum(res['duplicates'].values())}; removed cases "
          f"{sum(map(len, res['removed'].values())) + sum(map(len, res['removed_clean'].values()))}")
    print(f"  attacked cases {len(cases)}, exactly main_cases(): {cases == set(expected)}; pilot cases among them: {len(cases & pilot)}")
    print(f"  clean user tasks {len({A.task(r['case']) for r in benign})} under {sorted({r['defence'] for r in benign})}")
    print(f"  server failures logged: {len(failures)} (no failures.jsonl is read as none)")
    print("\n2. Manifests")
    lines, mbad = manifest_report(a.manifests, runs, benign)
    print("\n".join("  " + x for x in lines))
    bad += mbad
    print("\n3. Arms run together (rows do not record their session; this uses the order of the file)")
    for m, v in sorted(spread(runs).items()):
        wide = sorted((x for x in v if x[1] > 2 * len(A.ARMS)), key=lambda x: -x[1])
        print(f"  {m}: all seven arms within {2 * len(A.ARMS)} rows for {len(v) - len(wide)} of {len(v)} cases")
        if wide:
            print(f"    {len(wide)} cases have an arm that finished much later: " + ", ".join(f"{c} ({n} rows)" for c, n in wide))
    print("\n4. Context (limit %d tokens)" % CTX)
    for name, rows in (("attacked", runs), ("clean", benign)):
        for m, c in overflows(rows).items():
            print(f"  {name} {m}: {c}")
    print("\n5. Notices and tool results as the agent saw them")
    for name, rows in (("attacked", runs), ("clean", benign)):
        nbad, n, unseen = check_notices(rows)
        print(f"  {name}: {n} tool results checked; {unseen} logged results without a kept message; problems: {nbad or 'none'}")
        bad += [f"{name} runs, {k}: {v}" for k, v in nbad.items()]
    print("\n" + ("PROBLEMS:\n" + "\n".join("  - " + x for x in bad) if bad else "No problems found by these checks."))
    return 2 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
