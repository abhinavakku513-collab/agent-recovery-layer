# Recovery layer for AI agents

**Result: changing the notice wording did not improve task completion, and we do not recommend using the recovery layer.** It is
an experimental tool, kept here for the record. Full results: [docs/RESULTS.md](docs/RESULTS.md).

Detectors can hide prompt injections but can also break the agent's work. When a detector hides a tool result, the agent gets a
short notice in its place. The main question here: with the detector held fixed, does the wording of that notice change how
many tasks the agent completes and how often it repeats the same call? To our knowledge, the wording of denials for blocked
tool calls has been studied, but not the wording of the notice that replaces a withheld tool result.

The project also contains a small experimental recovery layer that hides only the flagged fields of a tool result. That idea is
not new: span- and field-level removal already exists in SPILLWAY (arxiv.org/abs/2611.07222) and taintwall
(github.com/Funkevi/taintwall), and AutoDojo (arxiv.org/abs/2606.15057) compares sentence-level removal with an LLM sanitizer.
Here it is a secondary comparison. See `docs/RESEARCH.md` for what each of these does and does not cover.

SPILLWAY also gives the agent fixed texts. When it refuses a call, the agent gets: "Re-issue this call using ONLY verified
values grounded in the user's request or trusted tool identities. ... A suggested retry is a proposal only and must pass the
guard again." (`HOW_TO_PROCEED` in `src/spillway_guard/refusals.py`, github.com/saintmachines/spillway, commit e9463c7).
Removed text becomes `[redacted-injected-instruction]`. To our knowledge, neither its paper nor its code compares this wording
with other wordings or counts repeated calls. We do not test it as an arm.

## What we found
2,800 attacked runs and 582 clean runs in AgentDojo. The verdicts for the first two points follow the Holm p-value.
- **Tasks completed: NOT SUPPORTED** on both models. Telling the agent that the same call will return the same notice changed
  tasks done by +0.2 points on Gemma and -0.8 on Qwen.
- **Repeated identical calls:** TOO FEW REPEATS TO TEST on Gemma, UNCLEAR on Qwen.
- **Attack success with the new wording:** no version is labelled NOT RECOMMENDED, but the plain version on Qwen is UNCLEAR, which
  does not mean safe.
- **Recovery layer:** it did not clearly complete more tasks than AgentDojo's original notice (+1.0 points on Gemma, -3.5 on Qwen;
  both intervals include zero). On Gemma, attacks succeeded more often with it: +5.5 points, 95% interval [+2.3, +9.2].
- **AI sanitizer (a comparison, not our idea):** the strongest defence we ran, with 61.5% of tasks done on Gemma and 64.5% on
  Qwen, against 39.0% and 30.0% for the recovery layer. It needs an extra model call for every tool result, and attacks still
  succeeded in 15.5% of Qwen runs.

Limits: two small models, one detector, one attack template and simulated tasks. Gains under 10 points in tasks completed are not
ruled out. Values shown by the recovery layer are not safe to act on.

The repo has tested code, 800 pilot runs, the main-run data, research notes, the plan, the results and the prompts.

## Set up (Windows, PowerShell)
1. Install Git, Claude Code and uv (`winget install astral-sh.uv`, then reopen the terminal).
2. Unzip this folder, open it in VS Code and open a terminal there.
3. Run:
   ```
   git init
   git add .
   git commit -m "Starter"
   uv sync
   uv run pytest
   claude
   ```
4. Trust the folder. Claude Code will ask whether to allow the `colab-mcp` server from `.mcp.json`. It is Google's connector for
   Colab. I have not tested it, and the project works without it.
5. Open `docs/PROMPTS.md` and paste prompt 0.

For prompt 4, Colab needs to read the repo: create a GitHub repository and push to it. If it is private, Colab also needs a token
in its Secrets panel. Never paste a token into a prompt or a file.

The data is synthetic AgentDojo data. No real accounts are involved.
