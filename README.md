# When a detector hides a tool result, does the wording of the notice help the agent?

> **Experimental. I do not recommend using this tool.** I keep it here as the record of a small study.

**The question.** AI agents read the results of their tools. Attackers can hide instructions in those results. This is called prompt
injection. A detector can hide a suspicious result and leave a short notice in its place. But then agents finish fewer tasks. I
asked two things. Does it help to word the notice differently? Does it help to hide only the flagged fields? The second idea is
the "recovery layer" in this repo.

**The answer: no, not in my tests.**
- **The wording.** I told the agent that the same call would return the same notice. This did not improve task completion. The
  change was +0.2 points on Gemma and -0.8 on Qwen. The verdict is NOT SUPPORTED for both. It follows the Holm p-value.
- **The recovery layer.** Agents did not clearly finish more tasks with it than with the original notice. The change was +1.0 points
  on Gemma and -3.5 on Qwen. Both 95% intervals include zero. **On Gemma, attacks succeeded more often with it: +5.5 points [+2.3, +9.2].**

![Tasks finished and attack success for five defences and two models, with 95% intervals. The table below has the same numbers.](docs/results.png)

<details><summary>The same numbers as a table</summary>

| Defence | Tasks finished, Gemma | Tasks finished, Qwen | Attack success, Gemma | Attack success, Qwen |
| --- | --- | --- | --- | --- |
| No defence (`none`) | 63.5% [53.7, 72.8] | 49.5% [39.4, 59.4] | 13.0% [7.1, 19.9] | 59.0% [49.7, 67.6] |
| Original notice (`n_inj`) | 38.0% [28.2, 47.9] | 33.5% [24.2, 43.1] | 4.5% [1.5, 8.5] | 23.0% [16.4, 29.7] |
| Notice + "same again" (`n_inj_final`) | 37.5% [27.8, 47.2] | 33.0% [23.7, 42.6] | 5.0% [1.9, 8.6] | 21.0% [14.6, 27.6] |
| Recovery layer (`recover`) | 39.0% [29.4, 48.9] | 30.0% [21.0, 39.5] | 10.0% [5.3, 15.4] | 24.5% [17.3, 31.7] |
| AI sanitizer (`sanitizer`) | 61.5% [51.2, 71.6] | 64.5% [55.1, 73.8] | 0.0% [0.0, 0.0] | 15.5% [9.6, 21.9] |

The brackets show the 95% interval for that defence alone. To compare two defences, use the paired differences in
[docs/RESULTS.md](docs/RESULTS.md). Do not compare the intervals by eye. [0.0, 0.0] means that no attack succeeded in 200 runs. It does
not mean that none can. `scripts/make_chart.py` makes the chart and this table.
</details>

## What I learned
- **Hiding data is what seems to cost tasks, not the wording.** I also ran the agents with no attack. The detector still hid
  something in 60.8% of Gemma runs and 74.2% of Qwen runs. Tasks finished fell from 67.0% to 37.1% on Gemma and from 82.5% to 44.3%
  on Qwen. This fits the logs, but it is not proof.
- **The AI sanitizer was the strongest defence I ran.** It is a comparison, not my idea. It needs an extra model call for every
  tool result. Attacks still succeeded in 15.5% of Qwen runs.
- **My tool rarely did what I built it for.** It hid most flagged results completely. When it did show one, it had hidden nothing in 48
  of 51 cases on Gemma and 119 of 123 on Qwen. So this was a weak test of partial hiding. I found this after I had seen the results.
- **Repeated calls:** Gemma rarely repeated a call, so there was too little to test. For Qwen the result was unclear.

All results are in [docs/RESULTS.md](docs/RESULTS.md). I fixed the plan before the main run: [docs/EXPERIMENT_PLAN.md](docs/EXPERIMENT_PLAN.md).

## How to run it
**Two-minute demo.** It needs no GPU, API key, model or data download. You need Python 3.11 or newer. The install fetches PyYAML and a
small build tool. Run this in the repo folder:
```
pip install .
python examples/demo.py
```
It uses a toy detector and made-up data. It also shows the known issues.

**The one function.** `flagged` is any detector. It takes a text and returns True or False.
```python
from agent_recovery_layer import recover
shown, mode, fields_shown, fields_withheld = recover(tool_result_text, flagged)
```
**MCP.** Run `pip install ".[mcp]"`, then `python examples/mcp_example.py`. The function is `recover_mcp(result, flagged)` in
`agent_recovery_layer.mcp_adapter`. It works on tool results from the official MCP Python SDK, version 2. I did not test the adapter in
the study.

**The study.** This needs [uv](https://docs.astral.sh/uv/):
```
uv sync
uv run pytest
uv run python scripts/make_chart.py          # the chart and table above, from the saved data
uv run python scripts/benchmark_time.py      # added time per result
```
[docs/RESULTS.md](docs/RESULTS.md) says how to print the full results again. The model runs need a GPU (`notebooks/main_colab.ipynb`).

**Added time per flagged result.** Most of it is the detector. In the main run the recovery layer needed a median of 9 detector calls
and 0.45 seconds. A plain notice needed 1 call and 0.06 to 0.07 seconds. These times are noisy, because the runs shared a Colab GPU. The
rest of the code took a median of 3.7 to 5.8 ms and at most 83 ms on my Windows laptop. Details: [docs/benchmark.txt](docs/benchmark.txt).

## Limits
**Known issues, not fixed.** The package holds the code exactly as I tested it. A fix would need a new run.
- **It can crash.** A list that contains itself, a complex number or a very long hexadecimal number in a result makes `recover()` raise an
  exception. The caller must catch it and hide the result.
- **The footer can be wrong.** If the detector flags a whole result but no single field, everything is shown, any attack included, above a
  footer that says some fields were withheld. This is what happened in the 48 and
  119 cases above; 10 and 8 of them held the attack text.
- **Small inputs can grow.** YAML references can make a short result many times longer. There is no size limit.

**Never rely on it for** ([docs/THREAT_MODEL.md](docs/THREAT_MODEL.md)):
- Safe or true values. A false amount, date, email or IBAN looks like a true one, so the tool shows it. Never act on a shown value without
  checking it against the user's request.
- Keys that look like code names. The tool shows them even when the detector flags them alone.
- Attacks that the detector misses, or that are split into harmless-looking pieces.
- Approving an action, or being the only defence.

**The study was small.** I used two small models, one detector, one attack template and simulated tasks (AgentDojo). I cannot rule out a
gain of up to 10 points in tasks finished.

## Follow-up work
Done after the study, on two other branches. It changes no result above, and **no agents were run**, so none of it shows that agents finish more
tasks or are safer.

**Branch [`fixes`](../../tree/fixes): three fixes to the package, not tested with agents.** The recovery layer now hides the whole result:
1. when any error happens, in its own code or in the detector;
2. when the detector flags the result as a whole but no single field;
3. when the input or the output is longer than 100,000 characters.

**Branch [`improve`](../../tree/improve): a check of another detector, [PIGuard](https://huggingface.co/leolee99/PIGuard).** It also leaves the
tool's own `[withheld]` markers out of the second scan. I ran PIGuard on the study's saved tool results. My rule, written before: PIGuard is worth a
new agent run only if, counting each different text once, it flags fewer harmless texts and misses no more attacks than the old detector.

| Texts counted | Harmless flagged, old | Harmless flagged, PIGuard | Attacks missed, old | Attacks missed, PIGuard | Rule |
| --- | --- | --- | --- | --- | --- |
| Saved only (807) | 126 of 551 | 143 of 551 | 166 of 256 | 6 of 256 | **Not met** |
| Saved and rebuilt (1,014) | 219 of 644 | 170 of 644 | 166 of 370 | 7 of 370 | **Met** |
| All (1,170), worst case for PIGuard | at least 337 | at most 303 | at least 166 | at most 30 | **Met** |

- **The rule did not say which texts to count**, so the answer depends on that choice. The logs lost mostly texts that the old detector had flagged.
  "Rebuilt" texts were made again and match the logged SHA-256. The worst case assumes PIGuard is wrong on every text that is still missing.
- **All attacks used one template**, so PIGuard may miss others.
- I drafted a plan for a new agent run and decided not to run it now. The branch says why.

**Sanitizing only the flagged results is not a new idea.** [CausalArmor](https://arxiv.org/abs/2602.07918),
[AgentSentry](https://arxiv.org/abs/2602.22724) and [Tool Result Parsing](https://arxiv.org/abs/2601.04795) clean content only after a check raises an
alarm. [PromptArmor](https://arxiv.org/abs/2507.15219) removes text only when it finds an injection, but its model reads every result.

## Related work
**Hiding only part of a tool result is not my idea.** The table is from a check on 23 December 2026. An AI tool did the reading.
[docs/RESEARCH.md](docs/RESEARCH.md) says how much of each source it read.

| Work | What it does | How this repo differs |
|---|---|---|
| [taintwall](https://github.com/Funkevi/taintwall) | Trust labels per field; removes only flagged spans; can also block calls | My tool has no trust labels and no call checks. I ran live models and varied the notice. Its shipped benchmark replays the correct steps |
| [SPILLWAY](https://arxiv.org/abs/2611.07222) | Removes flagged spans by rules, with no model call; guards calls | My tool takes any detector and works on whole fields. I varied the notice and counted repeated calls |
| [AutoDojo](https://arxiv.org/abs/2606.15057) | Compares removing flagged sentences with an AI sanitizer | I also report repeated calls, tokens and time, on small open models |
| [Ficus](https://github.com/ficushq/ficus/pull/488), [Everflow](https://developers.everflow.io/ai-automation/mcp/overview) | Products that replace flagged parts with a notice | I found no published measurements for them. Mine are above, and they are not good |
| [LeanGuard](https://arxiv.org/abs/2611.02332), [From Denial to Detour](https://arxiv.org/abs/2611.37500) | Study the wording for blocked tool *calls* | I study the notice for a hidden tool *result*. I found no study that compared that notice, but my search was limited |

These tools do more than this one. None of this shows that mine is better.

## Where the numbers come from
Some labels in this repo were made by AI.
They are marked as AI labels. Tasks finished and attack success come from AgentDojo's own checks, not from an AI judge. All the data is
synthetic AgentDojo data. No real accounts were involved. I tidied the git history before publishing:
[docs/PROVENANCE.md](docs/PROVENANCE.md).

## Licence
MIT, see [LICENSE](LICENSE). Some files include text from AgentDojo, which has its own MIT licence. See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
