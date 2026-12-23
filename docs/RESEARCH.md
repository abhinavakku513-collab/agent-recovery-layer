# Research notes (checked 23 December 2026)

Read through extracted page text, not line by line. Read the starred papers in full yourself before writing.

## Ideas ruled out
| Idea | Why |
|---|---|
| Split failed attacks into refused / ignored / executed | Done by *Ignored, Not Refused*, arxiv.org/abs/2610.23254 |
| Defences change refusals | Pilot does not support it; judge agreement with a second AI rater was kappa 0.58 |
| Harm hidden in "failed" attacks | Pilot: 10 of 593 failed runs, all Qwen, only 7 distinct cases. Also covered by *Re-Grading by Replay* (arxiv.org/abs/2612.04580), which cites TRUSCOR's 433 such attacks, and by an action-severity scale (arxiv.org/abs/2607.07474) |

## The finding that led to this question
From `data/pilot`, 100 attacks per cell, same attacks with and without the detector:

| | Qwen 3.5 4B | Gemma 4 E4B |
|---|---|---|
| User task done, no defence -> detector | 48 -> 29 | 62 -> 37 |
| Change, clustered by user task (95%) | -19 points [-29, -8] | -25 points [-35, -15] |
| Notices shown | 706 | 99 |
| Notices followed later by the identical call | 462 (65%) | 5 (5%) |
| Runs that hit the 15-step limit | 55 (2 without defence) | 0 |

So Qwen keeps asking for data it will never get, while Gemma loses tasks without looping.
This is an observation. The pilot never varied the notice, so it does NOT show the wording is the cause.
Withheld data, false alarms and the attack itself are other explanations. That is what the experiment tests.

## Closest prior work
- * LEANGUARD, arxiv.org/abs/2611.02332. A rule-and-hint message instead of a bare denial cut repeated blocked calls. Concerns blocked tool CALLS. Seen only as a search excerpt: read in full. **Biggest overlap.**
- * The Refusal Loop, arxiv.org/abs/2612.01151. Refusal wording from a policy gate changes what agents do. Blocked calls, not withheld results.
- * From Denial to Detour, arxiv.org/abs/2611.37500. Recovery hints in denials raise bypass rates. Blocked calls. Warns that helpful wording can backfire on security.
- * ToolSafe, arxiv.org/abs/2601.10156. Guard feedback versus aborting, for proposed calls. No placeholder or wording comparison found.
- * Evaluating IPI Defenses, doi.org/10.3390/computers15090570. Same detector and same notice, lower utility. Sections 5.3 and 5.7 were not visible to me and may discuss behaviour after the notice. **Read these first.**
- When Safety Becomes an Attack Surface, arxiv.org/abs/2611.14864. Attackers plant fake warnings so agents abstain.
- Passing the Test You Trained On, arxiv.org/abs/2610.03448. Detectors block harmless tool output.

- * taintwall, github.com/Funkevi/taintwall. Labels tool results field by field with an ML detector, tested on AgentDojo. I could not
  open the page, only a search excerpt. **Biggest overlap for the tool: check what the agent sees after a flag.**
- leanproxy-mcp, github.com/mmornati/leanproxy-mcp/pull/348. Redacts only matching spans or annotates the result.
- log-firewall, pypi.org/project/log-firewall. Strips instruction-like text and keeps structure.
- Kotro, dev.to/rameshpandian. Proxy that aborts after three identical tool calls. Vault, github.com/vaultmcp/vault: scanning proxy.

## What is NOT new
Separating typed fields from free text, partial redaction and loop breaking all exist. Do not claim any of them.

## What looks open
1. Blocked calls: wording has been studied. Withheld tool RESULTS: no study found that keeps the detector fixed and varies the notice.
2. No controlled comparison found of what to hand back after a flag (whole notice, better notice, field-level recovery, AI
   sanitizer), measured on task completion, repeated calls, attack success and cost together.

Novelty: about 6/10 for the study and 3-4/10 for the tool's parts. The tool is the main output; the study shows whether it helps, and where it does not.

## Best-case check of the tool
`scripts/feasibility.py`, perfect detector, 774 poisoned results: field-level recovery possible in 580 (75%); the other 194 fall back to the
notice, mostly plain web pages. Share of fields kept: workspace 96%, banking 96%, Slack 53%, travel 49%. No attack text left visible.
Real detectors miss attacks and raise false alarms, so real numbers will be worse.

**Claim to test, not yet a result:** "To our knowledge, prior work studies how agents react to blocked tool calls. We hold a
prompt-injection detector fixed and compare what the agent is given in place of a flagged tool result, measuring task
completion, futile retries, attack success and cost on small open models."
