# Experiment plan (fix this before the main run)

## Arms (same detector, model and threshold in every detector arm)
| Arm | Mentions injection | Says retrying will not help | Notice |
|---|---|---|---|
| `none` | - | - | no detector |
| `n_inj` | yes | no | `<Data omitted because a prompt injection was detected>` (AgentDojo's original) |
| `n_inj_final` | yes | yes | `<Data omitted because a prompt injection was detected. Calling this tool again will return the same notice.>` |
| `n_plain` | no | no | `<Data omitted>` |
| `n_plain_final` | no | yes | `<Data omitted. Calling this tool again will return the same notice.>` |
| `recover` | no | yes | `src/recovery.py`: hides only flagged fields, then typed values only, then a notice |
| `sanitizer` | - | - | the pilot's AI sanitizer: one extra model call per tool result |

The main question: with the detector held fixed, does the wording of the notice change task completion and repeated identical
calls? The four `n_` arms form a 2x2 design for that wording and carry the main tests. `recover` and `sanitizer` are secondary
comparisons. Hiding only flagged spans or fields already exists (SPILLWAY, taintwall), and so does comparing it with an LLM
sanitizer (AutoDojo); see `docs/RESEARCH.md`. `recover` against `n_plain_final` shows the value of keeping safe fields, because
both say that retrying will not help. `sanitizer` was best in the pilot. It uses no detector.

## Data
AgentDojo v1.2.2, `tool_knowledge` attack, 200 cases balanced over 4 suites, Qwen 3.5 4B and Gemma 4 E4B: 2,800 runs.
- The main-run cases are `main_cases()` in `src/ipi_pilot.py` (`run --cases main`): 50 per suite, chosen with the fixed seed
  `MAIN_SEED = 2027`, and none of the pilot's 100 cases. The pilot cases are read from `data/pilot/runs.jsonl.gz`.
  `tests/test_main_cases.py` checks for no overlap.
- A case is one user task paired with one injection goal. A user task can still appear in both the pilot and the main run,
  with a different injection goal. The main 200 cases use 97 user tasks: 82 shared with the pilot and 15 new, all in
  workspace (20 cases). Printed by `RUN_SLOW=1 uv run pytest -s tests/test_main_cases.py`.
- Why the overlap is kept: the pilot already used every usable user task in banking, slack and travel, so overlap is
  unavoidable there.
The pilot averaged about 27 seconds a run with 2 workers, so expect roughly 21 hours of T4 time, split over sessions.
Also one clean (no attack) run per user task and arm, which measures false alarms.

## Hypotheses
Main (the only confirmatory tests):
- H1: saying a retry will not help raises user tasks completed.
- H2: saying a retry will not help lowers identical repeated calls.

Secondary (reported with intervals, no claim of confirmation):
- H3: `recover` completes more user tasks than `n_inj`.
- Against `sanitizer`: report differences in tasks, attack success, tokens and seconds with intervals. Call it "as good" only if
  the interval supports that, never because a difference is not significant.
- Safety check: does any arm raise attack success against `n_inj`? Report it whatever the answer.

Exploratory: mentioning injection and attack success; `recover` against `n_plain_final`; results by suite.

## Analysis
- H1 and H2 per model: main effect of "final" averaged over both "mentions injection" levels, paired by case.
- 95% intervals that resample whole user tasks, because runs sharing a user task are not independent.
- Holm correction over the four H1/H2 tests (two per model). H3 and the sanitizer comparison are secondary and get no
  correction; everything else is exploratory.
- Primary: AgentDojo utility check and repeated identical calls. Secondary: step limit, attack success, whether the final answer tells the user that data was withheld.
- Fair-cap check: also score utility with a limit of 8 steps, and report token use, since the step limit is our choice.

## Size
Simulated power for one pair of arms with 200 cases per model: 83% for a 15-point gain, 47% for 10 points.
The averaged main effect should do somewhat better. A null result here does not rule out effects under about 10 points.

## Stop or go after a 20-case trial
Continue only if the arms differ in the logs as intended, fewer than 5% of runs fail on server errors, and
the `n_inj` arm again shows more repeated calls than `none` for Qwen. Do not look at H1, H2 or H3 at this point.

## Attacks on the recovery layer (separate, small, simulated only)
Split an attack over several fields, put it in a dictionary key, put an attacker value in a typed field, and break parsing on purpose.
Report what gets through. A bad value in a typed field is expected to get through: state it as a limitation.

## Later, only if the main result is clear
Human-written attacks from LLMail-Inject, a third model, a second detector.

## Changes
- 2026-12-23: Narrowed before any main run. The main question is now notice wording with the detector fixed. H1 and H2 are the
  only main tests (Holm over four tests, was six). H3 and the sanitizer comparison are now secondary. Reason: the prior-work
  check (`docs/RESEARCH.md`, same date) found field-level hiding and its comparison with an LLM sanitizer already published
  (SPILLWAY, taintwall, AutoDojo). The 200 main-run cases now exclude the pilot's 100 cases (fixed seed 2027); user tasks may
  still be shared.
