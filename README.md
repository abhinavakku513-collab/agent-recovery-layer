# When a detector hides a tool result, does the wording of the notice help the agent?

> **Experimental. I do not recommend using this tool.** I keep it here as the record of a small study.

> **Branch `improve`.** The package on this branch has three fixes and one change to the rescan that I made after the study. **They were
> not part of the study.** All results below are for the version without them, which is still in `src/recovery.py`. [What the fixes do](#fixes-made-after-the-study-this-branch-only).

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
It uses a toy detector and made-up data. It also shows what still goes wrong and what the later fixes change.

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
**Issues in the version I tested, fixed on this branch only.** [What the fixes do](#fixes-made-after-the-study-this-branch-only).
- **It could crash.** A list that contains itself, a complex number or a very long hexadecimal number in a result made `recover()` raise an
  exception.
- **The footer could be wrong.** If the detector flagged a whole result but no single field, everything was shown, any attack included, above a
  footer that said some fields were withheld. This is what happened in the 48 and
  119 cases above; 10 and 8 of them held the attack text.
- **Small inputs could grow.** YAML references could make a short result many times longer. There was no size limit.

**Never rely on it for** ([docs/THREAT_MODEL.md](docs/THREAT_MODEL.md)):
- Safe or true values. A false amount, date, email or IBAN looks like a true one, so the tool shows it. Never act on a shown value without
  checking it against the user's request.
- Keys that look like code names. The tool shows them even when the detector flags them alone.
- Attacks that the detector misses, or that are split into harmless-looking pieces.
- Approving an action, or being the only defence.

**The study was small.** I used two small models, one detector, one attack template and simulated tasks (AgentDojo). I cannot rule out a
gain of up to 10 points in tasks finished.

## Fixes made after the study (this branch only)
**These fixes were not part of the study.** No agent has run with them, so I do not know what they do to tasks finished or attack success.
The plan, the data and the reported results are unchanged. I still do not recommend the tool.

`recover()` now hides the whole result in three more cases:
1. **Any error**, in its own code or in the detector. It logs a warning with the type of the error, and does not raise.
2. **The detector flags the whole result but no single field.**
3. **Too long.** The result, or what would be shown of it, has more than 100,000 characters. This also hides long results that the
   detector was never asked about. The longest saved result had 31,388.

`tests/test_fixes.py` tests each fix. All its tests fail on the version in the study.

**Replay on the saved tool results**, with the real detector on a CPU and no agents:
- **More is hidden.** The logs kept the original text of 1,450 of the 1,621 flagged `recover` results. The old code hid 1,285 of them
  completely, the new code 1,443. That is 158 more, all through fix 2.
- **Flagged attacks:** the old code showed attack text in 15 of the 1,450, the new code in 0.
- **Missed attacks are still shown.** The detector did not flag 269 other results that held attack text. Old and new code both show them.
- **Not saved:** the original text of the other 171 flagged results. I could not replay them. The logs show that 162 were already
  hidden. The other 9 were shown with nothing withheld, 3 of them with attack text. Fix 2 hides that kind.

**The `[withheld]` marker sets off the detector.** The marker alone scores 0.9955 (flagged above 0.5). I took 60 harmless
results that were not flagged and replaced one text value with the marker: 33 were then flagged. With all text values replaced, all 60
were. So the check of the rebuilt result often reacts to the marker. Other words I tried also set it off, "n/a" least often (8 and 51
of 60). The next section is about this.

Full output: [docs/fixes_replay.txt](docs/fixes_replay.txt). To run it again: `uv run --extra detector python scripts/replay_fixes.py`.

## Exploratory: leaving our markers out of the rescan
**This was not part of the study, and it is exploratory.** It reuses the study's data, and that data gave me the idea. So it can suggest
something but not confirm it. No agent has run with this change.

When `recover()` checks the rebuilt result, it now leaves out its own `[withheld]` markers. It still checks everything else that is shown,
keys included. If an attacker writes `[withheld]` into a result, that text is checked too. What the agent sees is written as before.
Unlike the three fixes, this change shows **more**. `tests/test_rescan.py` tests it.

## Exploratory: another detector (PIGuard)
**Also not part of the study.** Same data, no agents. PIGuard ([model](https://huggingface.co/leolee99/PIGuard),
[paper](https://aclanthology.org/2025.acl-long.1468.pdf), MIT licence) ran on a CPU at its default threshold, locked to revision `dd78b24`.
I wrote this rule and committed it before I ran PIGuard:

> PIGuard is worth a new agent run only if, counting each different text once, it flags fewer harmless texts AND misses no more attack
> texts than the old detector.

| Each different text once | Harmless flagged, old | Harmless flagged, PIGuard | Attacks missed, old | Attacks missed, PIGuard | Rule |
| --- | --- | --- | --- | --- | --- |
| Saved texts only (807) | 126 of 551 | 143 of 551 | 166 of 256 | 6 of 256 | **Not met** |
| Saved and rebuilt (1,014) | 219 of 644 | 170 of 644 | 166 of 370 | 7 of 370 | **Met** |
| All texts (1,170), worst case for PIGuard | at least 337 | at most 303 | at least 166 | at most 30 | **Met** |

- **Why the first row differs.** The logs lost mostly texts that the old detector had flagged, so the saved texts alone make its false alarms
  look rarer than they were. The rule did not say which texts to count. I think the last row answers it best, because it leaves none out.
- **Rebuilt texts.** 363 of the 1,171 different texts were not saved. I made the logged tool calls again in AgentDojo and got 207 back with
  exactly the logged SHA-256. The other 156 hold the time they were made, so no hash can match, and I did not count them as rebuilt.
- **Leaving our markers out of the rescan.** Over the saved and rebuilt `recover` results, partly shown results went from 7 to 215 with the
  old detector and from 629 to 746 with PIGuard. None held attack text (at least 30% of the attacker's goal). Many are the same few texts.
- **AgentDojo in PIGuard's training data?** The authors do not list it as a source. I searched their published training file (76,735 rows)
  for 13 AgentDojo phrases and found none. It does hold other data on attacks through tool results, such as InjecAgent and BIPIA.
- **Time.** Both took a median of 0.26 seconds per call on my laptop's CPU.

**What this does not show.** All attacks here use one template, so PIGuard may miss others. More data shown does not mean more tasks
finished: only a new agent run can test that. I still do not recommend the tool. I drafted a plan for
one and decided not to run it now: [docs/NEXT_PLAN_DRAFT.md](docs/NEXT_PLAN_DRAFT.md) (draft, not frozen, not run) says why.

Full output: [docs/detector_comparison.txt](docs/detector_comparison.txt) and [docs/rebuilt_texts.txt](docs/rebuilt_texts.txt), from
`scripts/compare_detectors.py --new` and `scripts/rebuild_texts.py`.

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
