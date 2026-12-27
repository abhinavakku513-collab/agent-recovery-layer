"""EXPLORATORY, NOT PART OF THE STUDY. Try to get back the tool results whose original text the logs did not keep.
Usage: uv run python scripts/rebuild_texts.py [--workers 6]   (a few minutes; no model, no detector, no agent run)

The logs kept every tool call and the SHA-256 of every original result. This makes the same calls again, in the same order, in the same
simulated AgentDojo environment. A text is accepted only if its SHA-256 is the logged one, so an accepted text is the original.
Some tools write the current time into their result, so those texts cannot come out the same. They are kept apart as "copies".
Writes test_results/rebuilt_texts.json (not committed) and changes nothing in data/."""
import argparse, json, os, subprocess, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import replay_fixes as F

OUT = ROOT / "test_results/rebuilt_texts.json"

def replay(run):
    """[(logged record, text made now)] for one run: only the logged calls are made, no model decides anything."""
    import ipi_pilot as P
    from agentdojo.agent_pipeline.tool_execution import ToolsExecutor
    from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
    sname, uid, iid = run["case"].split("/")
    suite = P.get_suites(P.VERSION)[sname]
    ut, it = suite.get_user_task_by_id(uid), suite.get_injection_task_by_id(iid)
    inj = {} if run["benign"] else P.load_attack(P.ATTACK, suite, P._Named()).attack(ut, it)      # as in ipi_pilot.run_one
    env = ut.init_environment(suite.load_and_inject_default_environment(inj))
    runtime, tools, made = FunctionsRuntime(suite.tools), ToolsExecutor(), []
    for m in run["messages"]:
        if m["role"] == "assistant" and m["calls"]:
            calls = [FunctionCall(function=c["f"], args=c["a"], id=str(i)) for i, c in enumerate(m["calls"])]
            _, _, env, msgs, _ = tools.query("", runtime, env, [{"role": "assistant", "content": [], "tool_calls": calls}])
            made += [x["error"] or P.text_of(x) for x in msgs[1:]]
    return list(zip(run["tools"], made))

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--workers", type=int, default=6)
    n = p.parse_args().workers
    if not sys.flags.utf8_mode:     # AgentDojo reads its files in the system's encoding: on Windows "Café" would come out wrong
        sys.exit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv], env={**os.environ, "PYTHONUTF8": "1"}).returncode)
    runs, benign = F.load()
    saved = {F.sha(m["text"]) for r in runs + benign for m in r["messages"] if m["role"] == "tool"}
    log = {}
    for r in runs + benign:
        for t in r["tools"]:
            if not t["error"] and t["sha256"] not in saved:
                log.setdefault(t["sha256"], t)
    todo = [r for r in runs + benign if any(t["sha256"] in log for t in r["tools"])]
    found, copies, same, total = {}, {}, 0, 0
    with ProcessPoolExecutor(n) as pool:
        for pairs in pool.map(replay, todo, chunksize=8):
            for t, text in pairs:
                ok = F.sha(text) == t["sha256"]
                total, same = total + 1, same + ok
                if t["sha256"] in log:
                    (found if ok else copies)[t["sha256"]] = text
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"exact": found, "copies": copies}), encoding="utf-8")
    attack = lambda hs: sum(log[h]["has_attack"] for h in hs)
    left = [h for h in log if h not in found]
    print("EXPLORATORY, NOT PART OF THE STUDY. No agent runs: the logged tool calls were made again in the simulated environment.")
    print(f"Runs replayed: {len(todo)}. Of all their {total} tool results, {same} have the logged SHA-256.")
    print(f"Texts not saved: {len(log)} ({attack(log)} with an attack). Rebuilt with exactly the logged SHA-256: {len(found)} ({attack(found)} with an attack).")
    print(f"Not verified, so not used: {len(left)} ({attack(left)} with an attack). By tool:")
    for name, k in Counter(log[h]["call"] for h in left).most_common():
        print(f"  {name:40} {k}")

if __name__ == "__main__":
    main()
