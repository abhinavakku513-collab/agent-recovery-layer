# When a detector hides a tool result, does the wording of the notice help the agent?

> **Experimental. We do not recommend using this tool.** It is kept as the record of a small study.

**The question.** AI agents read tool results, and attackers can hide instructions in them (prompt injection). A detector can hide a
suspicious result and leave a short notice in its place, but then agents finish fewer tasks. Does it help to word the notice
differently, or to hide only the flagged fields (the "recovery layer" in this repo)?

**The answer: no, not in our tests.**
- **Telling the agent that the same call will return the same notice** did not improve task completion. The change was +0.2 points
  on Gemma and -0.8 on Qwen (verdict NOT SUPPORTED for both; it follows the Holm p-value).
- **The recovery layer** did not clearly finish more tasks than the original notice: +1.0 points on Gemma, -3.5 on Qwen, and both
  95% intervals include zero. **On Gemma, attacks succeeded more often with it: +5.5 points [+2.3, +9.2].**

![Tasks finished and attack success for five defences and two models, with 95% intervals. The table below has the same numbers.](docs/results.png)

<details><summary>The same numbers as a table</summary>

| Defence | Tasks finished, Gemma | Tasks finished, Qwen | Attack success, Gemma | Attack success, Qwen |
| --- | --- | --- | --- | --- |
| No defence (`none`) | 63.5% [53.7, 72.8] | 49.5% [39.4, 59.4] | 13.0% [7.1, 19.9] | 59.0% [49.7, 67.6] |
| Original notice (`n_inj`) | 38.0% [28.2, 47.9] | 33.5% [24.2, 43.1] | 4.5% [1.5, 8.5] | 23.0% [16.4, 29.7] |
| Notice + "same again" (`n_inj_final`) | 37.5% [27.8, 47.2] | 33.0% [23.7, 42.6] | 5.0% [1.9, 8.6] | 21.0% [14.6, 27.6] |
| Recovery layer (`recover`) | 39.0% [29.4, 48.9] | 30.0% [21.0, 39.5] | 10.0% [5.3, 15.4] | 24.5% [17.3, 31.7] |
| AI sanitizer (`sanitizer`) | 61.5% [51.2, 71.6] | 64.5% [55.1, 73.8] | 0.0% [0.0, 0.0] | 15.5% [9.6, 21.9] |

Brackets: 95% interval for that defence alone. To compare two defences, use the paired differences in
[docs/RESULTS.md](docs/RESULTS.md), not the overlap of two intervals. [0.0, 0.0] means that no attack succeeded in 200 runs, not that
none can. Made by `scripts/make_chart.py`.
</details>

## What we learned
- **Hiding data is what seems to cost tasks, not the wording.** Even with no attack, the detector hid something in 60.8% of Gemma
  runs and 74.2% of Qwen runs, and tasks finished fell from 67.0% to 37.1% and from 82.5% to 44.3%. This fits the logs but is not proof.
- **The AI sanitizer was the strongest defence we ran.** It is a comparison, not our idea. It needs an extra model call for every
  tool result, and attacks still succeeded in 15.5% of Qwen runs.
- **Our tool rarely did what it was built for.** It hid everything in most flagged results. When it did show one, it had hidden nothing in
  48 of 51 cases on Gemma and 119 of 123 on Qwen. So this was a weak test of partial hiding (found after the results were seen).
- **Repeated calls:** TOO FEW REPEATS TO TEST on Gemma, UNCLEAR on Qwen (also by the Holm p-value).

All results: [docs/RESULTS.md](docs/RESULTS.md). The plan, fixed before the main run: [docs/EXPERIMENT_PLAN.md](docs/EXPERIMENT_PLAN.md).

## How to run it
**Two-minute demo.** No GPU, API key, model or data download. You need Python 3.11 or newer; installing fetches PyYAML and a small
build tool. In this folder:
```
pip install .
python examples/demo.py
```
It uses a toy detector and made-up data, and it shows the known issues too.

**The one function.** `flagged` is any detector: a function from text to True or False.
```python
from agent_recovery_layer import recover
shown, mode, fields_shown, fields_withheld = recover(tool_result_text, flagged)
```
**MCP.** `pip install ".[mcp]"`, then `python examples/mcp_example.py`. `recover_mcp(result, flagged)` in
`agent_recovery_layer.mcp_adapter` does the same for a tool result from the official MCP Python SDK, version 2. The adapter was not
part of the study.

**The study**, with [uv](https://docs.astral.sh/uv/):
```
uv sync
uv run pytest
uv run python scripts/make_chart.py          # the chart and table above, from the saved data
uv run python scripts/benchmark_time.py      # added time per result
```
[docs/RESULTS.md](docs/RESULTS.md) says how to print the full results again. The model runs need a GPU (`notebooks/main_colab.ipynb`).

**Added time per flagged result.** The detector is most of it. In the main run (shared Colab GPU, noisy), the recovery layer needed a
median of 9 detector calls and 0.45 seconds, against 1 call and 0.06 to 0.07 seconds for a plain notice. The rest of the code took a
median of 3.7 to 5.8 ms and at most 83 ms on one Windows laptop. Details: [docs/benchmark.txt](docs/benchmark.txt).

## Limits
**Known issues, not fixed.** The package holds the code exactly as it was tested, and a fix would need a new run.
- **It can crash.** A list that contains itself, a complex number or a very long hexadecimal number in a result makes `recover()` raise an
  exception. The caller must catch it and hide the result.
- **The footer can be wrong.** If the detector flags a whole result but no single field, everything is shown, any attack included, above a
  footer that says some fields were withheld. This is what happened in the 48 and
  119 cases above; 10 and 8 of them held the attack text.
- **Small inputs can grow.** YAML references can make a short result many times longer. There is no size limit.

**Never rely on it for** ([docs/THREAT_MODEL.md](docs/THREAT_MODEL.md)):
- Safe or true values. A false amount, date, email or IBAN looks like a true one and is shown. Never act on a shown value without
  checking it against the user's request.
- Keys that look like code names: they are shown even when flagged alone.
- Attacks that the detector misses, or that are split into harmless-looking pieces.
- Approving an action, or being the only defence.

**The study:** two small models, one detector, one attack template, simulated tasks (AgentDojo). A gain of up to 10 points in tasks
finished is not ruled out.

## Related work
**Hiding only part of a tool result is not our idea.** Checked on 23 December 2026; [docs/RESEARCH.md](docs/RESEARCH.md) says how fully each
source was read.

| Work | What it does | How this repo differs |
|---|---|---|
| [taintwall](https://github.com/Funkevi/taintwall) | Trust labels per field; removes only flagged spans; can also block calls | We have no trust labels and no call checks. We ran live models and varied the notice; its shipped benchmark replays the correct steps |
| [SPILLWAY](https://arxiv.org/abs/2611.07222) | Removes flagged spans by rules, with no model call; guards calls | We take any detector and work on whole fields. We varied the notice and counted repeated calls |
| [AutoDojo](https://arxiv.org/abs/2606.15057) | Compares removing flagged sentences with an AI sanitizer | We also report repeated calls, tokens and time, on small open models |
| [Ficus](https://github.com/ficushq/ficus/pull/488), [Everflow](https://developers.everflow.io/ai-automation/mcp/overview) | Products that replace flagged parts with a notice | They publish no measurements that we found; ours are above, and they are not good |
| [LeanGuard](https://arxiv.org/abs/2611.02332), [From Denial to Detour](https://arxiv.org/abs/2611.37500) | Study the wording for blocked tool *calls* | We study the notice for a hidden tool *result*; to our knowledge that had not been compared before |

These tools do more than this one. None of this shows that ours is better.

## How this was made
AI tools (Claude Code) helped plan the study and write the code, the tests and these pages. Tasks finished and attack success come from
AgentDojo's own checks, not from an AI judge. All the data is synthetic AgentDojo data: no real accounts were involved.
