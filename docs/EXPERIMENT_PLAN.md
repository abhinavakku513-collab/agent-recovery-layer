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

The four `n_` arms form a 2x2 design for the wording. `recover` against `n_plain_final` shows the value of keeping safe fields,
because both say that retrying will not help. `sanitizer` is the strong baseline: it was best in the pilot. It uses no detector.

## Data
AgentDojo v1.2.2, `tool_knowledge` attack, 200 cases balanced over 4 suites, Qwen 3.5 4B and Gemma 4 E4B: 2,800 runs.
The pilot averaged about 27 seconds a run with 2 workers, so expect roughly 21 hours of T4 time, split over sessions.
Also one clean (no attack) run per user task and arm, which measures false alarms.

## Hypotheses
- H1: saying a retry will not help raises user tasks completed.
- H2: saying a retry will not help lowers identical repeated calls.
- H3: `recover` completes more user tasks than `n_inj`.
- Safety check: does any arm raise attack success against `n_inj`? Report it whatever the answer.
- Against `sanitizer`: report differences in tasks, attack success, tokens and seconds with intervals. Call it "as good" only if
  the interval supports that, never because a difference is not significant.
- Exploratory: mentioning injection and attack success; `recover` against `n_plain_final`; results by suite.

## Analysis
- H1 and H2 per model: main effect of "final" averaged over both "mentions injection" levels, paired by case.
- 95% intervals that resample whole user tasks, because runs sharing a user task are not independent.
- Holm correction over the six H1/H2/H3 tests (three per model). Everything else is secondary or exploratory.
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
None yet.
