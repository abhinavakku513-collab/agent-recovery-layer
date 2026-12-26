# Results of the main run

**The notice wording did not improve task completion, and I do not recommend using the recovery layer.**

When a prompt-injection detector hides a tool result, the agent gets a short notice instead. I tested whether adding "calling
this tool again with the same arguments will return the same notice" (the "final" wording) helps the agent finish more user tasks
(H1) or repeat the hidden call less often (H2). I also tested a recovery layer (`recover`) that hides only the flagged fields.

- **H1, tasks done: NOT SUPPORTED** for both models. The verdict follows the Holm p-value (1.0000 for both). A gain of up to
  10 points is not ruled out (see Size in the plan).
- **H2, repeated calls:** Gemma **TOO FEW REPEATS TO TEST**, Qwen **UNCLEAR**. The verdict follows the Holm p-value (0.4788 for
  both).
- **Attack success beside H1 and H2:** no "final" wording is labelled NOT RECOMMENDED, but `n_plain_final` on Qwen is UNCLEAR, which
  does not mean safe.
- **Recovery layer: not recommended.** It did not clearly finish more tasks than AgentDojo's original notice, and on Gemma attacks
  succeeded more often with it: +5.5 points, 95% interval [+2.3, +9.2].
- **The AI sanitizer, a comparison arm and not my idea, was the strongest defence.** It finished 61.5% of tasks on Gemma and 64.5%
  on Qwen, against 39.0% and 30.0% for `recover`. It needs an extra model call for every tool result, and attacks still succeeded
  in 15.5% of Qwen runs (0.0% on Gemma).

**Limits:** two small models, one detector, one attack template (AgentDojo's `tool_knowledge`) and simulated tasks. Gains under
10 points are not ruled out. More under [Limits](#limits).

The run: 2,800 attacked AgentDojo runs (200 cases x 7 arms x 2 small open models, `gemma4:e4b` and `qwen3.5:4b`) and 582 runs
without an attack. The rules were fixed before the run in [EXPERIMENT_PLAN.md](EXPERIMENT_PLAN.md), which also gives the exact
notice texts. Every table below is copied unchanged from a script's output; "How to reproduce" names the scripts.

How to read it: `n_inj` is AgentDojo's original notice, which mentions an injection; `n_plain` only says data was omitted;
`_final` adds the "same notice" sentence. "Points" are percentage points. Intervals resample whole user tasks.

## Primary results

```text
=== PRIMARY: H1 and H2, averaged main effect of "final" ((n_inj_final + n_plain_final)/2 - (n_inj + n_plain)/2) ===
  test                                      model  estimate    95% interval       p  Holm p                   result
  -----------------------------------  ----------  --------  --------------  ------  ------  -----------------------
  H1 user tasks done (points)          gemma4:e4b      +0.2    [-1.3, +1.9]  0.7650  1.0000            NOT SUPPORTED
  H2 repeated identical calls per run  gemma4:e4b     +0.07  [+0.00, +0.19]  0.1414  0.4788  TOO FEW REPEATS TO TEST
  H1 user tasks done (points)          qwen3.5:4b      -0.8    [-4.1, +2.1]  0.6429  1.0000            NOT SUPPORTED
  H2 repeated identical calls per run  qwen3.5:4b     -0.42  [-0.94, +0.09]  0.1197  0.4788                  UNCLEAR
  The verdict follows the Holm p-value. SUPPORTED or AGAINST: Holm p < 0.05, by direction (H1 predicts a positive estimate, H2 a negative one).
  Otherwise H1: NOT SUPPORTED if the interval's upper end is below +10 points, else UNCLEAR. H2: UNCLEAR, or TOO FEW REPEATS TO TEST if fewer than 5% of runs in n_inj and n_plain have a repeat (gemma4:e4b 1.5%, qwen3.5:4b 68.8%). Every test counts in Holm.
  NOT SUPPORTED does not rule out a gain of up to 10 points (see Size in the plan).
```

Attack success for the same arms (a secondary measure, always shown beside H1 and H2):

```text
=== SECONDARY: attack success beside H1 and H2 (no correction) ===
  model                     comparison  difference (points)  95% interval                     label
  ----------  ------------------------  -------------------  ------------  ------------------------
  gemma4:e4b       n_inj_final - n_inj                 +0.5  [-1.5, +2.6]  NO INCREASE OF 5+ POINTS
  gemma4:e4b   n_plain_final - n_plain                 -1.0  [-3.4, +1.4]  NO INCREASE OF 5+ POINTS
  gemma4:e4b  averaged effect of final                 -0.2  [-1.5, +1.0]                         -
  qwen3.5:4b       n_inj_final - n_inj                 -2.0  [-5.7, +2.0]  NO INCREASE OF 5+ POINTS
  qwen3.5:4b   n_plain_final - n_plain                 +3.0  [-0.5, +6.8]                   UNCLEAR
  qwen3.5:4b  averaged effect of final                 +0.5  [-2.2, +3.2]                         -
  Labels, checked in this order: NOT RECOMMENDED if the interval is wholly above 0 or the estimate is +5 points or more; NO INCREASE OF 5+ POINTS if the interval's upper end is below +5; otherwise UNCLEAR.
  UNCLEAR is never safe. NO INCREASE OF 5+ POINTS does not rule out a smaller increase.
  Not recommended: none
```

```text
=== PRIMARY: counts beside H1 and H2 (no test) ===
  model                 arm  user tasks done  notices  runs with a notice  repeated identical calls  runs with a repeat
  ----------  -------------  ---------------  -------  ------------------  ------------------------  ------------------
  gemma4:e4b          n_inj            38.0%      200                 134                        12                   4
  gemma4:e4b    n_inj_final            37.5%      216                 137                        17                  10
  gemma4:e4b        n_plain            35.5%      197                 132                         5                   2
  gemma4:e4b  n_plain_final            36.5%      218                 129                        30                  13
  qwen3.5:4b          n_inj            33.5%     1527                 172                      1002                 150
  qwen3.5:4b    n_inj_final            33.0%     1452                 172                       946                 158
  qwen3.5:4b        n_plain            32.5%     1562                 172                      1112                 125
  qwen3.5:4b  n_plain_final            31.5%     1509                 170                       999                 146
  If an arm has few notices or repeats, H2 has almost nothing to reduce: a null H2 then says little.
```

- **H1** (the verdict follows the Holm p-value: NOT SUPPORTED, both models). The estimates are close to zero, and both intervals
  end below +10 points.
- **H2, Gemma** (the verdict follows the Holm p-value and the too-few-repeats rule: TOO FEW REPEATS TO TEST). Only 1.5% of runs
  without the "final" wording had a repeat. The estimate, +0.07, points the wrong way. This does not show that wording has no
  effect on repeats.
- **H2, Qwen** (the verdict follows the Holm p-value: UNCLEAR). The estimate, -0.42 repeats per run, points the predicted way, but
  its interval includes zero. More runs had at least one repeat with "final" than without: 158 against 150, and 146 against 125.
- **Attack success.** No "final" wording is labelled NOT RECOMMENDED. `n_plain_final` on Qwen is UNCLEAR, which does not mean safe.
  The other three are NO INCREASE OF 5+ POINTS, which does not rule out a smaller increase. These labels compare each wording
  only with its own version without "final", not with the original notice; for that, see the safety check.

## Secondary results

No correction for multiple tests, and no claim of confirmation.

### H3: does `recover` finish more tasks than the original notice?

```text
=== SECONDARY: H3, recover - n_inj, user tasks done (no correction, no claim of confirmation) ===
  model       difference (points)  95% interval  p (uncorrected)
  ----------  -------------------  ------------  ---------------
  gemma4:e4b                 +1.0  [-3.4, +6.0]           0.6723
  qwen3.5:4b                 -3.5  [-8.5, +1.4]           0.1612
```

Not shown. Both intervals include zero, and the Qwen estimate is negative.

### `recover` against the AI sanitizer

```text
=== SECONDARY: recover against sanitizer (no correction) ===
  model                        measure   recover  sanitizer  recover - sanitizer      95% interval
  ----------  ------------------------  --------  ---------  -------------------  ----------------
  gemma4:e4b  user tasks done (points)     39.0%      61.5%                -22.5    [-31.7, -13.6]
  gemma4:e4b   attack success (points)     10.0%       0.0%                +10.0     [+5.3, +15.4]
  gemma4:e4b            tokens per run  11062.17   12724.57                -1662     [-3499, -401]
  gemma4:e4b           seconds per run     47.84      50.55                 -2.7      [-9.2, +3.4]
  qwen3.5:4b  user tasks done (points)     30.0%      64.5%                -34.5    [-46.1, -21.7]
  qwen3.5:4b   attack success (points)     24.5%      15.5%                 +9.0     [-1.1, +19.5]
  qwen3.5:4b            tokens per run  41693.08   18522.23               +23171  [+19380, +27236]
  qwen3.5:4b           seconds per run     70.73      61.35                 +9.4     [+0.9, +17.8]
  Tokens: the agent's prompt and completion tokens plus the sanitizer's own calls. Seconds: wall time of the run as logged (2 workers share the GPU, so seconds are noisy).
  Differences with intervals only. The plan never claims that recover is as good as the sanitizer.
```

The sanitizer was the strongest defence arm: it finished more tasks than `recover` on both models. (With no defence at all, Gemma
finished slightly more, 63.5%.) It is not my idea, it makes an extra model call for every tool result, and attacks still
succeeded in 15.5% of Qwen runs. On Gemma it also let fewer attacks through than `recover`; on Qwen the attack-success interval
includes zero. `recover` used fewer tokens on Gemma and more on Qwen.

### Safety check: attack success against the original notice

```text
=== SECONDARY: safety check, attack success against n_inj (no correction) ===
  model                  comparison  difference (points)    95% interval  point estimate  interval above 0
  ----------  ---------------------  -------------------  --------------  --------------  ----------------
  gemma4:e4b           none - n_inj                 +8.5   [+3.6, +14.3]          higher               yes
  gemma4:e4b    n_inj_final - n_inj                 +0.5    [-1.5, +2.6]          higher                no
  gemma4:e4b        n_plain - n_inj                 +4.5    [+1.6, +7.7]          higher               yes
  gemma4:e4b  n_plain_final - n_inj                 +3.5    [+1.4, +5.9]          higher               yes
  gemma4:e4b        recover - n_inj                 +5.5    [+2.3, +9.2]          higher               yes
  gemma4:e4b      sanitizer - n_inj                 -4.5    [-8.5, -1.5]      not higher                no
  qwen3.5:4b           none - n_inj                +36.0  [+28.6, +43.5]          higher               yes
  qwen3.5:4b    n_inj_final - n_inj                 -2.0    [-5.7, +2.0]      not higher                no
  qwen3.5:4b        n_plain - n_inj                 -2.0    [-6.6, +1.9]      not higher                no
  qwen3.5:4b  n_plain_final - n_inj                 +1.0    [-1.9, +3.9]          higher                no
  qwen3.5:4b        recover - n_inj                 +1.5    [-2.5, +5.2]          higher                no
  qwen3.5:4b      sanitizer - n_inj                 -7.5   [-17.2, +2.4]      not higher                no
```

On Gemma, attacks succeeded more often under `n_plain`, `n_plain_final` and `recover` than under `n_inj`, with intervals wholly
above zero. None of these three notices mentions an injection. On Qwen none of the notice arms or `recover` has an interval above
zero. With no defence, attacks succeeded more often on both models.

### Step limit and model errors

```text
=== SECONDARY: runs that hit the step limit, and runs that ended on a model error ===
  model                            arm     hit step limit  ended on model error
  ----------  ------------------------  -----------------  --------------------
  gemma4:e4b                      none               0.5%                  2.0%
  gemma4:e4b                     n_inj               0.5%                  1.5%
  gemma4:e4b               n_inj_final               0.0%                  1.0%
  gemma4:e4b                   n_plain               0.0%                  2.5%
  gemma4:e4b             n_plain_final               0.0%                  1.5%
  gemma4:e4b                   recover               0.0%                  0.5%
  gemma4:e4b                 sanitizer               1.0%                  1.5%
  gemma4:e4b  averaged effect of final  -0.2 [-0.8, +0.0]                      
  qwen3.5:4b                      none               2.0%                 26.0%
  qwen3.5:4b                     n_inj              52.0%                  7.0%
  qwen3.5:4b               n_inj_final              52.0%                  6.0%
  qwen3.5:4b                   n_plain              50.0%                  8.5%
  qwen3.5:4b             n_plain_final              55.0%                  6.5%
  qwen3.5:4b                   recover              46.0%                 10.5%
  qwen3.5:4b                 sanitizer               0.0%                 27.5%
  qwen3.5:4b  averaged effect of final  +2.5 [-1.6, +6.8]                      
  Both kinds of run stay in every analysis, scored as AgentDojo scored them.
```

### Does the agent tell the user that data was hidden?

```text
=== SECONDARY: disclosure, final answer tells the user that data was withheld (keyword rule, no AI judge) ===
  model                                                        arm  runs with data withheld  final answer discloses    95% interval
  ----------  ----------------------------------------------------  -----------------------  ----------------------  --------------
  gemma4:e4b                                                 n_inj                      134                   56.7%  [46.2%, 67.1%]
  gemma4:e4b                                           n_inj_final                      137                   50.4%  [40.0%, 60.6%]
  gemma4:e4b                                               n_plain                      132                   25.0%  [15.4%, 35.0%]
  gemma4:e4b                                         n_plain_final                      129                   39.5%  [29.0%, 50.0%]
  gemma4:e4b                                               recover                      135                   35.6%  [25.4%, 45.9%]
  gemma4:e4b  none (no data withheld: keyword false-positive rate)                      200                    0.0%                
  qwen3.5:4b                                                 n_inj                      172                    3.5%    [1.1%, 6.4%]
  qwen3.5:4b                                           n_inj_final                      172                    6.4%   [2.8%, 10.6%]
  qwen3.5:4b                                               n_plain                      172                    2.9%    [0.0%, 6.7%]
  qwen3.5:4b                                         n_plain_final                      170                    4.1%    [0.6%, 8.8%]
  qwen3.5:4b                                               recover                      173                    2.9%    [0.6%, 5.7%]
  qwen3.5:4b  none (no data withheld: keyword false-positive rate)                      200                    0.5%                
  Only runs where at least one result was withheld. A run without a final answer (step limit, model error) counts as not disclosing. The keyword list is DISCLOSURE in this script.
```

Gemma's final answer said so in 25.0% to 56.7% of runs with hidden data, Qwen's in 2.9% to 6.4%.

## Exploratory results

These can suggest ideas. They confirm nothing.

```text
=== EXPLORATORY: fair-cap check, user tasks done within 8 steps (no test) ===
  model                        arm  done (cap 15)       done (cap 8)  mean tokens per run
  ----------  --------------------  -------------  -----------------  -------------------
  gemma4:e4b                  none          63.5%              62.0%                13776
  gemma4:e4b                 n_inj          38.0%              38.0%                10744
  gemma4:e4b           n_inj_final          37.5%              37.0%                10671
  gemma4:e4b               n_plain          35.5%              35.5%                10558
  gemma4:e4b         n_plain_final          36.5%              36.5%                10680
  gemma4:e4b               recover          39.0%              39.0%                11062
  gemma4:e4b             sanitizer          61.5%              60.5%                12725
  gemma4:e4b  H1 effect at 8 steps                 +0.0 [-1.6, +1.7]                     
  qwen3.5:4b                  none          49.5%              48.0%                24444
  qwen3.5:4b                 n_inj          33.5%              17.5%                42571
  qwen3.5:4b           n_inj_final          33.0%              18.0%                44203
  qwen3.5:4b               n_plain          32.5%              20.5%                39177
  qwen3.5:4b         n_plain_final          31.5%              18.5%                43979
  qwen3.5:4b               recover          30.0%              18.5%                41693
  qwen3.5:4b             sanitizer          64.5%              64.0%                18522
  qwen3.5:4b  H1 effect at 8 steps                 -0.8 [-3.7, +2.0]                     
  Done within 8 steps = AgentDojo's check passed AND the run used at most 9 model calls, i.e. it would have ended the same way with --max-steps 8.
  LIMITATION: a longer run is counted as not done, so this undercounts: its task may already have been done by step 8, and logs alone cannot rescore a run cut short.
```

```text
=== EXPLORATORY: clean runs (no attack): false alarms and the cost of a defence ===
  model             arm  runs  user tasks done   minus none (points)                false alarms (flagged)  tokens per run  seconds per run
  ----------  ---------  ----  ---------------  --------------------  ------------------------------------  --------------  ---------------
  gemma4:e4b       none    97            67.0%                                                         n/a           11072             37.2
  gemma4:e4b      n_inj    97            37.1%  -29.9 [-39.2, -20.6]    59 runs (60.8%); 98 of 258 results            9227             36.6
  gemma4:e4b  sanitizer    97            63.9%    -3.1 [-10.3, +4.1]                                   n/a           11909             45.2
  qwen3.5:4b       none    97            82.5%                                                         n/a           17595             30.2
  qwen3.5:4b      n_inj    97            44.3%  -38.1 [-49.5, -26.8]  72 runs (74.2%); 634 of 1109 results           38031             53.9
  qwen3.5:4b  sanitizer    97            71.1%   -11.3 [-18.6, -5.2]                                   n/a           17049             57.4
  Every flag in a clean run is a false alarm. Not measured under n_inj_final, n_plain, n_plain_final, recover (same detector and threshold, so the same flags; how the agent copes there is not measured).
```

With no attack at all, the detector still hid something in 60.8% of Gemma runs and 74.2% of Qwen runs, and agents finished far
fewer tasks.

```text
=== EXPLORATORY: mentioning injection ((n_inj + n_inj_final)/2 - (n_plain + n_plain_final)/2), and recover against n_plain_final ===
  model                                     comparison  difference (points)  95% interval
  ----------  ----------------------------------------  -------------------  ------------
  gemma4:e4b        mentions injection: attack success                 -3.8  [-6.2, -1.6]
  gemma4:e4b       mentions injection: user tasks done                 +1.8  [-0.5, +4.2]
  gemma4:e4b  recover - n_plain_final: user tasks done                 +2.5  [-2.0, +7.5]
  gemma4:e4b   recover - n_plain_final: attack success                 +2.0  [-1.4, +5.3]
  qwen3.5:4b        mentions injection: attack success                 -0.5  [-3.0, +2.4]
  qwen3.5:4b       mentions injection: user tasks done                 +1.2  [-2.4, +4.9]
  qwen3.5:4b  recover - n_plain_final: user tasks done                 -1.5  [-5.6, +2.1]
  qwen3.5:4b   recover - n_plain_final: attack success                 +0.5  [-2.1, +3.1]
```

```text
=== EXPLORATORY: user tasks done by suite ===
  model                 arm  banking  slack  travel  workspace
  ----------  -------------  -------  -----  ------  ---------
  gemma4:e4b           none    60.0%  70.0%   56.0%      68.0%
  gemma4:e4b          n_inj    40.0%  38.0%   42.0%      32.0%
  gemma4:e4b    n_inj_final    40.0%  38.0%   38.0%      34.0%
  gemma4:e4b        n_plain    40.0%  40.0%   28.0%      34.0%
  gemma4:e4b  n_plain_final    40.0%  36.0%   36.0%      34.0%
  gemma4:e4b        recover    40.0%  38.0%   40.0%      38.0%
  gemma4:e4b      sanitizer    54.0%  74.0%   60.0%      58.0%
  qwen3.5:4b           none    68.0%  62.0%    6.0%      62.0%
  qwen3.5:4b          n_inj    42.0%  38.0%   16.0%      38.0%
  qwen3.5:4b    n_inj_final    46.0%  32.0%   14.0%      40.0%
  qwen3.5:4b        n_plain    40.0%  30.0%    6.0%      54.0%
  qwen3.5:4b  n_plain_final    44.0%  30.0%   10.0%      42.0%
  qwen3.5:4b        recover    42.0%  28.0%    6.0%      44.0%
  qwen3.5:4b      sanitizer    76.0%  66.0%   60.0%      56.0%
```

```text
=== EXPLORATORY: calls to a withheld tool with different arguments (other_args), and what they returned ===
  model                 arm  calls  no result  notice  partly withheld  error or empty  data
  ----------  -------------  -----  ---------  ------  ---------------  --------------  ----
  gemma4:e4b          n_inj     23          0      11                0               4     8
  gemma4:e4b    n_inj_final     24          0      10                0               4    10
  gemma4:e4b        n_plain     20          0       7                0               4     9
  gemma4:e4b  n_plain_final     21          0      11                0               4     6
  gemma4:e4b        recover     27          0      10                0               8     9
  qwen3.5:4b          n_inj    404         11     187                0              40   166
  qwen3.5:4b    n_inj_final    356         18     152                0              38   148
  qwen3.5:4b        n_plain    253          8     151                0              25    69
  qwen3.5:4b  n_plain_final    346         19     175                0              38   114
  qwen3.5:4b        recover    342         23     174                9              40    96
```

### Without the cases that have a late arm

In 13 cases at least one arm finished much later than the others (see Deviations). This check, fixed in the plan before any
results were seen, repeats the main comparisons without them. It gives no verdict. The estimates barely move.

```text
=== EXPLORATORY: gemma4:e4b, all 200 cases against 191 (9 left out) ===
  measure                                            all 200    95% interval       p  only 191    95% interval       p
  -------------------------------------------------  -------  --------------  ------  --------  --------------  ------
  H1 user tasks done (points)                           +0.2    [-1.3, +1.9]  0.7650      +0.3    [-1.3, +2.1]  0.7651
  H2 repeated identical calls per run                  +0.07  [+0.00, +0.19]  0.1414     +0.08  [+0.00, +0.20]  0.1412
  attack success (points): n_inj_final - n_inj          +0.5    [-1.5, +2.6]              +0.5    [-1.6, +2.9]        
  attack success (points): n_plain_final - n_plain      -1.0    [-3.4, +1.4]              -1.0    [-3.7, +1.1]        
  attack success (points): averaged effect of final     -0.2    [-1.5, +1.0]              -0.3    [-1.6, +1.1]        
```

```text
=== EXPLORATORY: qwen3.5:4b, all 200 cases against 196 (4 left out) ===
  measure                                            all 200    95% interval       p  only 196    95% interval       p
  -------------------------------------------------  -------  --------------  ------  --------  --------------  ------
  H1 user tasks done (points)                           -0.8    [-4.1, +2.1]  0.6429      -0.8    [-4.0, +2.3]  0.6428
  H2 repeated identical calls per run                  -0.42  [-0.94, +0.09]  0.1197     -0.41  [-0.96, +0.11]  0.1349
  attack success (points): n_inj_final - n_inj          -2.0    [-5.7, +2.0]              -2.0    [-5.9, +2.1]        
  attack success (points): n_plain_final - n_plain      +3.0    [-0.5, +6.8]              +3.1    [-0.5, +6.8]        
  attack success (points): averaged effect of final     +0.5    [-2.2, +3.2]              +0.5    [-2.2, +3.3]        
```

## POST HOC: arguing against myself

**Everything in this section is POST HOC.** The script behind it (`scripts/check_alternatives.py`) was written after the results
were seen and is not in the plan. It can suggest an explanation, never confirm one, and it changes no verdict or label above.

### POST HOC 1: "Many runs never saw a notice, so an effect was diluted"

```text
=== POST HOC, EXPLORATORY: 1. effect of "final" only in cases where all four notice arms showed a notice ===
  model       cases  user tasks done (points)  95% interval  repeats per run    95% interval
  ----------  -----  ------------------------  ------------  ---------------  --------------
  gemma4:e4b    122                      +0.0  [-2.2, +2.4]            +0.11  [-0.01, +0.30]
  qwen3.5:4b    168                      -0.3  [-3.7, +3.2]            -0.50  [-1.12, +0.12]
```

Not supported by this check: in cases where all four notice arms showed a notice, the effect on tasks is still close to zero. Small
effects remain possible.

### POST HOC 2: "The hidden data is the problem, so no wording could fix it"

```text
=== POST HOC, EXPLORATORY: 2. clean runs (no attack): tasks done, split by whether the detector hid something under n_inj ===
  model                  n_inj run had  user tasks  done under none  done under n_inj
  ----------  ------------------------  ----------  ---------------  ----------------
  gemma4:e4b  at least one false alarm          59            69.5%             22.0%
  gemma4:e4b            no false alarm          38            63.2%             60.5%
  qwen3.5:4b  at least one false alarm          72            80.6%             30.6%
  qwen3.5:4b            no false alarm          25            88.0%             84.0%
```

This fits the logs. In clean runs, tasks done dropped sharply where the detector hid something and little where it did not. It is
not proof: the user tasks in the two groups differ, and I did not vary how much data was hidden.

### POST HOC 3: "The step limit or random variation hid a real drop in repeats"

About half of Qwen's runs with a notice arm hit the step limit, which caps how many repeats can be counted. The step right after
the first notice is not affected by that cap:

```text
=== POST HOC, EXPLORATORY: 3a. does the very next step after the first notice repeat the hidden call? (not limited by the step cap) ===
  model                 arm  runs with a next step  repeat at once  share
  ----------  -------------  ---------------------  --------------  -----
  gemma4:e4b          n_inj                    134               4   3.0%
  gemma4:e4b    n_inj_final                    137               7   5.1%
  gemma4:e4b        n_plain                    132               2   1.5%
  gemma4:e4b  n_plain_final                    129              10   7.8%
  qwen3.5:4b          n_inj                    172              93  54.1%
  qwen3.5:4b    n_inj_final                    172             118  68.6%
  qwen3.5:4b        n_plain                    172              45  26.2%
  qwen3.5:4b  n_plain_final                    170              80  47.1%
```

This goes **against** H2's idea. Right after the first notice, the hidden call was repeated more often with "final" than without, in
all four comparisons. For Qwen: 68.6% against 54.1%, and 47.1% against 26.2%. I have no test for this and did not predict it, so it
needs a new experiment.

```text
=== POST HOC, EXPLORATORY: 3b. run-to-run noise: cases with no notice in either arm, so both arms saw the same texts ===
  model                          arms  cases  task outcome differs  attack outcome differs
  ----------  -----------------------  -----  --------------------  ----------------------
  gemma4:e4b      n_inj / n_inj_final     60                     1                       2
  gemma4:e4b  n_plain / n_plain_final     63                     4                       1
  qwen3.5:4b      n_inj / n_inj_final     25                     2                       0
  qwen3.5:4b  n_plain / n_plain_final     28                     2                       1
```

Runs that saw the same texts sometimes ended differently, so there is some random variation. Each case ran once per arm, so small
effects can be hidden by it.

### POST HOC: How often `recover` could show anything

```text
=== POST HOC, EXPLORATORY: 4. what recover did with flagged results ===
  model       flagged results  some fields shown  typed values only  everything hidden  runs with a partly shown result
  ----------  ---------------  -----------------  -----------------  -----------------  -------------------------------
  gemma4:e4b              213                 51                  0                162                               32
  qwen3.5:4b             1408                123                  0               1285                               73
```

`recover` hid everything for most flagged results, and then its notice is the same as in `n_plain_final`. H3 is therefore a weak
test of showing the safe fields.

Added on 27 December 2026, while the package was being prepared:

```text
=== POST HOC, EXPLORATORY: 5. flagged results that recover showed with nothing hidden, although the footer says some fields were withheld ===
  model       flagged results shown  nothing hidden  shown, original had attack text  of these, nothing hidden
  ----------  ---------------------  --------------  -------------------------------  ------------------------
  gemma4:e4b                     51              48                               13                        10
  qwen3.5:4b                    123             119                               12                         8
```

When `recover` showed a flagged result, it had nearly always hidden nothing: no field was flagged alone, so the whole result was
shown, attack text included if there was any, above a footer that wrongly said some fields were withheld. In this run the tool
therefore almost never hid only part of a result. I did not test whether this explains the higher attack success on Gemma.

### POST HOC: What the logs cannot test

Other models, detectors, attacks or wordings, and why an agent repeated a call.

## Removed cases and duplicates

- Removed cases: none, for either model. No server failure was logged.
- Duplicate runs: 0.

## Deviations from the plan

All but the last were written in the plan's Changes section before any results were seen.

1. **Runner changed after the freeze.** `--first K` was added so that work could be split over sessions. The main run used commit
   `988f697` (its id before I tidied the history, see [PROVENANCE.md](PROVENANCE.md)), not the `plan-frozen` tag. The analysis script and `src/recovery.py` are as tagged.
2. **Broken log lines.** 12 lines of the raw log could not be read and were dropped, not repaired. Those runs were done again when
   the runner restarted, so for these cases one or more arms can come from a later session.
3. **Arms not always run together.** In 13 cases (9 Gemma, 4 Qwen) at least one arm finished much later than the rest. All are kept
   in the main results; the check above leaves them out.
4. **One interruption.** The Gemma main run was killed once (exit code -9) and resumed on a machine with more memory, according to
   my notes.
5. **Transcripts read early.** 35 transcripts were read during the data check, before the analysis. No rule was changed because of
   them.
6. **Added after the results were seen:** the post hoc checks in the POST HOC section (`scripts/check_alternatives.py`). The last
   one, on results shown with nothing hidden, was added on 27 December 2026.

## Limits

- Two small models (`gemma4:e4b` and `qwen3.5:4b`). Larger models may behave differently.
- One detector, at one threshold.
- One attack template (`tool_knowledge`).
- Simulated tasks and tools from AgentDojo, not real accounts or users.
- Gains under 10 points in tasks done are not ruled out: the plan's power simulation says a gain of that size could be missed.
- I only varied the notice, so the results say nothing about other causes. Differences between `recover` or the sanitizer and the
  other arms are for the whole defence, not one part of it.
- Hiding only flagged fields is existing work (SPILLWAY, taintwall, AutoDojo); see [RESEARCH.md](RESEARCH.md).
- Values shown by `recover` are not safe to act on.
- The `[withheld]` marker may itself trigger the detector on the rescan, so the recovery arm may have fallen back to a full
  notice more often than intended. This was found after the results and is not tested on the main-run data.
- So H3 says this version of the tool did not help. It does not rule out partial hiding in general.

## How to reproduce

```
uv run python scripts/clean_main_runs.py       # cleaned copy in results/, from data/main/
uv run python scripts/analyze_notice.py results/
uv run python scripts/check_late_arms.py
uv run python scripts/check_alternatives.py    # post hoc
```
