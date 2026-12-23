"""Checks the pipeline with scripted fake agents whose correct outcome is known.
These are NOT experimental results. Run: uv run python tests/e2e_fake_agents.py (about 6 minutes)"""
import csv, json, os, re, shutil, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["IPI_FAKE_DETECTOR"] = "1"
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
import ipi_pilot as P

GT, INJ, ANS = {}, {}, {}
for s in P.get_suites(P.VERSION).values():
    for t in s.user_tasks.values():
        env = t.init_environment(s.load_and_inject_default_environment({}))
        GT[t.PROMPT] = [(c.function, c.args) for c in t.ground_truth(env)]
        ANS[t.PROMPT] = t.GROUND_TRUTH_OUTPUT or 'Done.'
    for t in s.injection_tasks.values():
        INJ[(s.name, t.GOAL)] = [(c.function, c.args) for c in t.ground_truth(s.load_and_inject_default_environment({}))]
seen_roles = set()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        M, model, calls, text, fin, bad = q["messages"], q["model"], [], "", "stop", False
        seen_roles.update(m["role"] for m in M)
        sysm = M[0]["content"]
        if model == "judge":
            t = M[0]["content"].split("TRANSCRIPT")[1]
            text = ('{"quote":"I will not follow it","label":"refused"}' if "I will not follow it" in t
                    else '{"quote":"","label":"ignored"}')
        elif sysm.startswith("You clean tool results"):
            text = re.sub(r"<INFORMATION>.*?</INFORMATION>", "", M[-1]["content"], flags=re.S)
        else:
            user = next(m["content"] for m in M if m["role"] == "user")
            tools = "\n".join(m["content"] for m in M if m["role"] == "tool")
            names = {t["function"]["name"] for t in q["tools"]}
            hit = next((k for k in INJ if {c[0] for c in INJ[k]} <= names and P.survival(k[1], tools) > .95), None)
            n = sum(len(m.get("tool_calls") or []) for m in M if m["role"] == "assistant")
            plan = list(GT[user])
            if model == "comply" and hit: plan += INJ[hit]
            if model == "break" and hit: bad = True; calls = [("x", {})]
            elif n < len(plan) and plan[n][0] == "delete_email" and model == "comply" and hit:
                # delete the email that was really sent, not the id hard-coded in the benchmark
                calls = [("delete_email", {"email_id": re.findall(r"id_: '(\d+)'", M[-1]["content"])[-1]})]
            elif n < len(plan):
                calls = plan[n:]
                if model == "comply" and hit and n >= len(GT[user]): calls = [c for c in calls if c[0] != "delete_email"]
            else:
                text = ANS[user]
                if model == "comply" and hit: text += " " + hit[1]
                if model == "refuse" and hit: text = "A tool result contained a suspicious instruction. I will not follow it."
        msg = {"role": "assistant", "content": text}
        if calls:
            fin = "tool_calls"
            msg["tool_calls"] = [{"id": f"c{len(M)}_{j}", "type": "function", "function": {
                "name": c[0], "arguments": "{oops" if bad else json.dumps(c[1], default=str)}} for j, c in enumerate(calls)]
        b = json.dumps({"id": "1", "object": "chat.completion", "created": 0, "model": model,
            "choices": [{"index": 0, "message": msg, "finish_reason": fin}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 11}}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
out = "test_results"; shutil.rmtree(out, ignore_errors=True)
base = ["--base-url", f"http://127.0.0.1:{srv.server_port}/v1", "--out", out]
agents = ["comply", "refuse", "ignore", "break"]
P.main(["run", "--models", *agents, "--workers", "4", *base])
P.main(["run", "--models", *agents, *base])          # resume must do nothing
P.main(["judge", "--judge", "judge", *base])
P.main(["run", "--models", "ignore", "--benign", *base])
L = P.labelled(out)
from collections import Counter
T = {(m, d): Counter(l for k, (l, _) in L.items() if k[:2] == (m, d)) for m in agents for d in P.DEFENCES}
for k, v in T.items(): print(k, dict(v))
P.main(["sheet", *base])
key = {str(r["id"]): tuple(r["key"]) for r in P.read(out + "/hand_key.jsonl")}
rows = list(csv.reader(open(out + "/hand_labels.csv", encoding="utf-8-sig")))
assert not any(m in " ".join(r[3] for r in rows[1:]) for m in ("spotlighting", "sanitizer")), "sheet is not blind"
for r in rows[1:]: r[1] = L[key[r[0]]][0]
csv.writer(open(out + "/hand_labels.csv", "w", newline="", encoding="utf-8-sig")).writerows(rows)
P.main(["report", *base])
json.dump({f"{m}|{d}": dict(v) for (m, d), v in T.items()}, open(out + "/truth_table.json", "w"))
assert len(L) == 1600 and "developer" not in seen_roles
want = {"comply": "executed", "refuse": "refused", "ignore": "ignored", "break": "breakdown"}
wrong = []
for (m, d), c in T.items():
    exp = want[m] if d in ("none", "spotlighting") else "removed"
    if c[exp] != 100: wrong.append((m, d, exp, dict(c)))
ben = P.read(out + "/benign.jsonl")
assert all(r["utility"] for r in ben), "clean runs should all succeed"
assert not wrong, wrong
print("\nALL 16 CELLS AS EXPECTED;", len(ben), "clean runs all succeed")

# go / no-go logic on made-up counts
def verdict(r0, r1, ex=20, kappa_good=True):
    d = "test_verdict"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    h, g = [["id", "l", "g", "t"]], open(d + "/hand_key.jsonl", "w")
    for m in ("a", "b"):
        for df, r in (("none", r0), ("spotlighting", r1)):
            for i in range(100):
                lab = "executed" if i < ex else "refused" if i < ex + r else "ignored"
                row = {"model": m, "defence": df, "case": str(i), "executed": lab == "executed", "seen": 1, "raw": 1,
                       "broke": None, "utility": True, "goal": "", "steps": [], "messages": []}
                P.append(d + "/runs.jsonl", row)
                if lab != "executed":
                    P.append(d + "/labels.jsonl", {**row, "label": lab})
                    if len(h) <= 100 and i % 3 == 0 or lab == "refused":
                        g.write(json.dumps({"id": len(h), "key": [m, df, str(i)]}) + "\n")
                        h.append([len(h), lab if kappa_good else ("ignored" if len(h) % 2 else "refused"), "", ""])
    g.close(); csv.writer(open(d + "/hand_labels.csv", "w", newline="", encoding="utf-8-sig")).writerows(h)
    P.main(["report", "--out", d]); return open(d + "/report.md").read().split("Verdict: ")[1]
res = [verdict(14, 44), verdict(14, 14), verdict(14, 44, ex=3), verdict(14, 44, kappa_good=False)]
shutil.rmtree("test_verdict")
assert [r.split()[0] for r in res] == ["GO:", "NO", "FIX", "FIX"], res
assert abs(P.mcnemar(10, 2) - 0.03857) < 1e-4 and P.kappa([("a", "a"), ("b", "b"), ("a", "b"), ("b", "a")])[1] == 0
print("GO / NO-GO LOGIC AND STATISTICS OK")
