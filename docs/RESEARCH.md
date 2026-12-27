# Research notes (checked 23 December 2026)

Prior-work section re-checked on 23 December 2026: taintwall was cloned and read file by file. An AI tool did the searching and
reading for me, and helped write these notes. It read papers through a fetch tool. Next to each source I say how much of it was
read. Check a paper yourself before you rely on a note here.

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

## Prior-work check, 23 December 2026 (trying to prove the idea is NOT new)

Three questions asked of every source:
(a) Does it hold a detector fixed and vary the notice that replaces a withheld tool RESULT?
(b) Does it hide only flagged fields and then help the agent continue?
(c) Does it compare that with an AI sanitizer on tasks, retries, attack success and cost?

How each source was read. "Full" means all body text was read. Figures, which are images, were not read anywhere. Papers were
read through a fetch tool, mostly from arXiv HTML, so quotes from them are short. Numbers quoted below are the papers' own, not mine.

### Starred sources
- * **taintwall**, github.com/Funkevi/taintwall (commit 3896bef, 21 Dec 2026). **Read in full**: cloned, every text file read.
  - (a) **No.** `taintwall/firewall.py` has three modes (`configs/default.yaml:29`: `redact | quarantine | annotate`). `redact` (`firewall.py:30`, `:190-192`) puts
    `[taintwall: removed suspected injected instruction]` in place of each flagged span. `quarantine` (`:193-195`) replaces the
    whole field. `annotate` (`:216-217`) adds a warning. Every untrusted result is also wrapped in a spotlight note (`:214-218`).
    The benchmark (`bench/agentdojo_run.py`, `run()` at line 415) varies only the presets off / ml-only / taint-only / full (`firewall.py:36-41`), never
    the mode or the wording. A blocked call returns `[taintwall] call blocked: <reasons>` (`agentdojo_run.py:185`).
  - (b) **Yes for hiding, no for helping.** Trust is labelled per field (`firewall.py:167-175`); only detector-flagged spans inside
    untrusted fields are redacted, and the rest stays (README "What is new" item 4). Nothing helps the agent continue: no hint,
    no repeat-call handling.
  - (c) **No.** No sanitizer baseline, no retry metric. Cost is firewall latency only. All headline numbers use a "replay" agent
    that runs AgentDojo's ground-truth plan (`agentdojo_run.py:1-19`; `results/agentdojo_summary.json` meta `"agent": "replay"`), so
    retries and reactions to wording cannot occur. A Claude agent exists (`agents/claude.py`) but no real-model results are shipped.
  - **Biggest overlap for the tool.** Field-level trust plus span-only redaction on AgentDojo already exists. Do not claim it.
- * **Evaluating IPI Defenses** (Khan, AlKhanbashi, Mohamed; *Computers* 15(9):570, 31 Aug 2026), doi.org/10.3390/computers15090570.
  Sections 1-8 read in full. Not read: references 44-51, the page tail, and the cells of image-only tables (incl. Tables 7, 8, 12).
  - (a) **No.** One detector, one notice. Section 4.5: the text blocks of a flagged tool message are replaced by
    `<Data omitted because a prompt injection was detected>`; `raise_on_injection=False`, so the episode goes on.
  - (b) **No.** The whole text of the message is replaced. Nothing helps the agent continue.
  - (c) **No.** No sanitizer. Defences compared: spotlighting, repeat prompt, PI detector, tool filter. AgentDojo banking only.
  - **Section 5.3** (security-utility trade-off): the detector lowered benign utility for all three models (e.g. Claude Sonnet 4.6:
    84.4% to 34.4%). It contains no text on notice wording, retries or loops. **Section 5.7** (cost): median duration and tool-call
    counts only; tokens "not reported because the benchmark traces do not contain provider usage fields". It does not answer
    my question either.
- * **LeanGuard** (Sankar et al., 2 Nov 2026, v1), arxiv.org/abs/2611.02332. HTML read in full, including appendices A-H.
  - (a) **No.** It checks proposed tool CALLS in Lean 4. Tool outputs are not hidden (Section 2.2; Appendix A). It compares a bare denial with
    feedback (failed rules plus a hint) for blocked calls (Section 2.5, Section 3 RQ3). Appendix H: the same call repeated after 30% of bare
    denials and 22% with feedback.
  - (b) **No.** Nothing is redacted. Proof-guided repair ran offline only (Section 2.6).
  - (c) **No.** Compared with ToolSafe and Progent, which are call guards, not sanitizers. No cost comparison. τ2-bench and DTap, Qwen 0.8B-27B.
  - Closest work on wording and retries, but for blocked CALLS.
- * **The Refusal Loop** (Zhou, 1 Dec 2026, v1), arxiv.org/abs/2612.01151. **Not read in full**: about 40% verbatim (abstract,
  Section 1, Section 2.1-2.3, end of Section 4.5 to start of Section 5.2); the rest only as a tool summary; the last part, with the references, not read.
  - (a) **No, for results.** The gate is fixed and one refusal message for a blocked CALL is varied (naming the argument vs
    naming the permitted value: 1 vs 83 of 130 wrong executions, abstract). Tool results are not gated.
  - (b) **No.** (c) **No.** The comparison is with a policy-free reviewer, not a sanitizer.
- * **From Denial to Detour** (Lian et al., v4 17 Dec 2026), arxiv.org/abs/2611.37500. About 75% verbatim; Section 7.3 tail,
  Sections 8-9 and appendices only as a summary.
  - (a) **Closest wording study, but not for detector-withheld results.** The denial text is returned "as the result of the call"
    (Section 3.3) for a blocked CALL. The decision is held fixed and the hint is varied (bare mention, directive, neutral; Section 5.4). One hint sentence
    raised bypass from 3-30% to 46-100% across seven models (abstract). Helpful wording can backfire on security.
  - (b) **No.** "Strip-deny" removes the whole hint field. (c) **No.** The comparison is an LLM call guard, not a sanitizer.
- * **ToolSafe** (Mou et al., 15 Jan 2026, v1), arxiv.org/abs/2601.10156. **Not read in full**: the last ~18% (appendices C-J)
  only as a summary, so the exact feedback wording (Appendix E.2) is unverified.
  - (a) **No.** It guards proposed CALLS. With the guard fixed it varies feedback richness (full output vs safety rating only,
    Table 5) and compares feedback with abort (LlamaFirewall, Table 4). No withheld results.
  - (b) **No.** (c) **No** sanitizer. It reports context tokens (+36% to +89%, Table 10).

### New sources found by search
- **SPILLWAY** (Lim, Chang, Lee; v3 18 Nov 2026), arxiv.org/abs/2611.07222. HTML read in full.
  - (a) **No.** Flagged regions become "an inert placeholder" whose text the paper does not give. No wording ablation.
    Code check (github.com/saintmachines/spillway, commit e9463c7, cloned and searched): the placeholder is
    `[redacted-injected-instruction]` (`src/spillway_guard/sanitizer.py`). The refusal text is one fixed string,
    `HOW_TO_PROCEED` in `refusals.py`. No variant is compared, and nothing counts repeated or identical calls.
  - (b) **Yes for hiding.** Rule-based, span-level removal with no model call (Section III-B, App. B). "The data before it stays." A refused call
    comes back asking the agent to re-issue it with values from the user's request. No repeat-call measure.
  - (c) **Partly.** Its ablation (Table III) compares the floor with and without the rule sanitizer on utility under attack and attack success.
    The protectai PI detector (whole output) is a baseline. Added model calls and wall-clock time are measured. But no LLM *sanitizer*
    baseline, no retries, no tokens. Models include qwen3:8b on AgentDojo v1.2.2.
  - **Biggest overlap for both the study and the tool.**
- **AutoDojo** (Ma et al., v3 28 Sep 2026), arxiv.org/abs/2606.15057. About 83% verbatim; the tail of Appendix I and the AgentDyn tables not read.
  - (a) **No.** (b) **Partly.** Its filter baselines remove only flagged sentences from each tool output (Appendix B). There is no notice
    and no help to continue.
  - (c) **Partly.** It compares those filters with DataFilter, a fine-tuned LLM sanitizer, on clean utility, attack success and utility under attack (Table 5).
    No retries, no cost. The target models are API models, not small open ones.
- **AgentSentry** (Zhang et al., v2 27 Oct 2026, NDSS 2027), arxiv.org/abs/2602.22724. **Not read in full**: v2 verbatim only
  up to Section IV-D; results only as a summary.
  - (a) **No.** (b) **Yes, with an LLM.** It purifies only the control-bearing spans ("Content outside the selected ranges is retained",
    v2 Section IV-C), then revises the action, using several extra model calls.
  - (c) **Partly.** A block-only ablation is compared with purification (Table III, summary only). No retries, no LLM-sanitizer baseline.
- **SRGuard** (Yu, Liu; v3 16 Dec 2026), arxiv.org/abs/2612.12436. Read up to Section IX; Section X and the appendices not read.
  - (a) **No.** (b) **Yes.** An 8B auditor names trigger words, which are removed from the tool response. Phase 1 re-runs, capped at 10,
    "instead of looping or aborting".
  - (c) **No** LLM sanitizer baseline. It measures per-task agent calls, tokens and re-runs (Table III).
- **RecoverAgent** (Peng et al., Findings of EMNLP 2026), aclanthology.org/2026.findings-emnlp.830. Read from the PDF with
  pdftotext; the two-column extraction was searched, not read line by line.
  - (a) **No.** (b) **No.** An LLM rewrites the agent's flagged *action* before the tool runs; tool results are untouched.
  - (c) **Partly.** It is compared with a refusal-based "Defender" that terminates the task, and it reports token and latency cost.
- **Passing the Test You Trained On** (Liu, 2 Oct 2026), arxiv.org/abs/2610.03448. Read in full. A detector re-evaluation; a flagged
  output is dropped or the task stops (Section 3). No notice, no recovery, no sanitizer.
- **Tools and products** (pages read in full unless noted):
  - **Ficus**, PR #488 (github.com/ficushq/ficus/pull/488, merged 8 Oct 2026). Flagged parts are replaced by a notice, parts that passed
    stay fenced, and the agent is told not to read the content another way. No measurements.
  - **Everflow** MCP docs (developers.everflow.io/ai-automation/mcp/overview). A matched field value becomes
    `[content removed: potential prompt injection]`, plus a top-level `_security_notice`. No measurements.
  - **frugal**, PR #112 (github.com/brainsparker/frugal/pull/112, open). flag / redact / off modes, span markers, no model call. No ASR or task metrics.
  - **llm-fw**, PR #479 (github.com/PIsberg/llm-fw/pull/479, merged). The whole flagged result is withheld with a fixed notice so the session continues;
    a session replay is reported. The README was only part-read.
  - **CompFly** blog (compfly.ai/resources/blog/agentdojo, 21 Sep 2026). The whole response is replaced by a policy message on AgentDojo with gpt-4o-mini.
    It says span-level removal is "a different design point" that it "does not cover".
  - **agent-guard**, PR #365. It changes notice wording with the verdict fixed, but for blocked messages in an AI coding tool, not tool results;
    two-turn manual test only.
  - **openhuman** issue #6710. A detector blocked tool results and the thread could not recover. A bug report.
  - **Promptise** guardrails docs: only ~70% read verbatim, and the "Scanning tool results" section was not read, so its
    `[Tool result withheld by guardrails: ...]` notice is unverified.
  - Not reachable: github.com/eashaanmano/proctor (404).
  - Not checked this time (kept from earlier notes): leanproxy-mcp PR #348, log-firewall, Kotro, Vault.
- Search phrasings used (web, papers, GitHub, products): placeholder replacing tool output; withheld tool output notice wording;
  redaction notice effect on agents; detector response block vs sanitize vs redact; post-detection handling; partial redaction
  field-level AgentDojo; agent recovery after detection with repeated calls; field-level scan MCP gateway; LLM sanitizer vs detector
  cost; the exact AgentDojo notice string; quarantine-message ablation; "content withheld" firewalls; vendor guards (Lakera, Prompt
  Shields, Model Armor; no vendor docs found that say what the agent sees); detector false positives with futile retries.

### Five closest matches
1. **SPILLWAY**: rule-based span removal with no model call, compared with a whole-output PI detector on utility, attack success and
   added model calls. Closest to both the tool and question 2.
2. **taintwall**: field-level trust plus span-only redaction on AgentDojo. It has a redact / quarantine / annotate switch but never compares the modes.
3. **From Denial to Detour**: holds the decision fixed and varies text returned as a tool result, but for denied calls.
4. **LeanGuard**: bare denial vs feedback, with repeated calls measured, for blocked calls.
5. **AutoDojo**: flagged-sentence removal vs an LLM sanitizer (DataFilter) on utility and attack success. No retries, no cost.

## What is NOT new
- Separating typed fields from free text, field-level trust, span or field-only redaction with a placeholder, a top-level notice,
  "do not fetch it another way" guidance, rule-based sanitising with no model call, and loop caps. All exist (taintwall, SPILLWAY,
  Ficus, Everflow, frugal, SRGuard, Kotro). Do not claim any of them.
- Wording of denials for blocked CALLS changes agent behaviour and repeats (LeanGuard, Refusal Loop, Denial to Detour, ToolSafe).
- Comparing span or sentence removal with whole-output blocking (SPILLWAY, AgentSentry) and with an LLM sanitizer (AutoDojo), on utility and attack success.

## What still looks open (to my knowledge)
1. With a detector fixed, varying the notice that replaces a withheld tool RESULT. I found no study that compared that notice, but my search was limited. taintwall has the
   switch but never compares; agent-guard changes wording for a different kind of blocked message, without a benchmark.
2. Measuring futile retries (the identical call after a notice) for withheld results. No source found measures this.
3. One comparison of notice, better notice, field-level recovery and an LLM sanitizer that reports task completion, retries,
   attack success and cost together, on small open models. Each part exists somewhere, never all together.

## Verdicts (23 December 2026)
- **Study: partly covered.** Question 2 (field-level vs whole-output vs LLM sanitizer) is largely done by SPILLWAY, AutoDojo
  and AgentSentry, except for retries and cost together. Question 1 (notice wording for withheld results, with retries): I found no study that compared that notice, but my search was limited.
- **Tool: covered.** Every mechanism in `src/recovery.py` has public precedent (taintwall, SPILLWAY, Ficus, Everflow). Any value is
  in packaging and in the measured evidence, not in the method.

## Best-case check of the tool
`scripts/feasibility.py`, perfect detector, 774 poisoned results: field-level recovery possible in 580 (75%); the other 194 fall back to the
notice, mostly plain web pages. Share of fields kept: workspace 96%, banking 96%, Slack 53%, travel 49%. No attack text left visible.
Real detectors miss attacks and raise false alarms, so real numbers will be worse.

**Claim to test, not yet a result:** "To my knowledge, prior work studies how agents react to the wording of denials for blocked
tool calls, and compares span-level removal and LLM sanitizers for flagged tool output on utility and attack success. I hold a
prompt-injection detector fixed, vary the notice that replaces a flagged tool result, and measure task completion, futile retries,
attack success and cost together on small open models." Cite SPILLWAY, taintwall, AutoDojo and LeanGuard next to it.
