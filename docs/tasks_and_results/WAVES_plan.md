# Waves plan: query understanding and clearer answers

Written 2026-10-16, BEFORE any wave code change. The pass marks below are fixed now and are not edited after seeing results.
Source of the ideas: the web research and the 20-question test of 2026-10-16 (`PIP2_issues.md` H16-H17, `PI_RESULTS_review.md`
section 8). Approved by the user: "proceed with waves execution".

## 1. Scope
| Wave | Points (from the research list) | Status |
|---|---|---|
| 1 | 3 pre-load and keep the model in memory; 6 read the whole message first, split only when needed, say "not sure" for fragments; 7 one unsupported part must not cancel the supported ones; 9 everyday health/cold/readiness phrases; 11 answer first (direct yes/no, short headline, no jargon) | to do now |
| 2 | 1 trained intent picker on the existing embeddings; 2 SLM only when unsure (fallback), reading the whole message once; 8 carry window and topic across follow-ups, bare "why?" and "when was that?"; 10 thresholds set from held-out data; 12 AI-text rules (direction, repetition, banned filler) | after Wave 1 passes |
| 3 | 4 cheaper SLM reading; 5 fine-tune or enlarge the reader | only if Wave 2 pass marks fail |
| all | 13 fresh blind question set from real people | needs the user; not done by me |

Not changed by the waves: the default router stays rules + classifier (decision D4); the SLM stays the writer; no cloud; the
isolation boundary; the 0.5B default model; the guard and completeness checks (only extended).

## 2. Test material (all frozen before the first change)
| Set | What | Status |
|---|---|---|
| `dev20` | the 20 pasted questions (R1-*, R2-*), `pip2_build/wave_dev20.json` | already seen; becomes a TUNED set after the waves |
| `fresh24` | 24 new questions written before the waves, `pip2_build/wave_questions.json` | held out from tuning; written by the assistant, so NOT blind |
| `dialogues` | 8 multi-turn checks (follow-ups, window and topic carry-over) | held out from tuning |
| older sets | DEV36 (nlu_eval), IND20 (independent_questions.json), the 169-answer snapshot, all accuracy suites | regression |

Expected behaviour and accepted routing topics are in the files (`expect`, `gold`). Grades by hand: PASS, PARTIAL, FAIL, with the
definitions in the question file. Unrelated confident facts appended to a right answer count as PARTIAL.
Baseline (current code, deterministic path, no SLM): dev20 = 11 PASS / 4 PARTIAL / 5 FAIL. fresh24 and dialogues are measured
before the first change (results in `WAVES_results.md`).

## 3. Pass marks
Wave 1
- W1-A all existing suites at their floors (stage-2 tests >= 73); snapshot differences only where intended and reviewed;
  the baseline is re-written on purpose after the review (decision D5)
- W1-B dev20: PASS >= 15 and FAIL <= 1
- W1-C fresh24: PASS >= baseline + 4 and FAIL <= baseline - 2
- W1-D dialogues: no worse than baseline
- W1-E no deterministic turn over 2 s on dev20 + fresh24; median first-answer time on the 96-question set at most 30 ms above baseline
- W1-F first model call after `warm_up()` under 5 s on this PC with qwen2.5:1.5b (baseline: first reader call 15 s or more)
- W1-G out-of-scope questions never get a clarification (existing gate)

Wave 2
- W2-A regression as W1-A
- W2-B picker: no leakage (no training sentence equal or near-equal (cosine > 0.95) to any test sentence); on DEV36, IND20, dev20
  and fresh24 whole-message routing correct is not below the rules on any set and at least 3 higher on dev20 + fresh24 together;
  wrong answers not above the rules
- W2-C dialogues: at least 7 of 8 pass
- W2-D AI-text checks reject both known defects (a "rise" when the data fell; the repeated-sentence / "the vehicle assistant" text)
  and reject none of the stored AI answers graded legitimate
- W2-E SLM fallback stays opt-in unless: PASS >= rules-only + 2 on dev20 + fresh24, no new FAIL, and the median turn of
  non-fallback questions stays under 2 s (decision rule from `UNDERSTANDING_V3_results.md`)
- W2-F threshold changes are kept only if held-out accuracy rises without more confidently wrong answers (<= 3%)

## 4. Method
1. Measure the baselines (fresh24, dialogues, speed) on the unchanged code.
2. One change at a time, each with unit tests; run the quick regression after each wave.
3. Re-run dev20, fresh24 and dialogues after each wave; grade by hand; compare with the baseline.
4. Report honestly, including what got worse; no result is called blind.

## 5. Baselines measured on the unchanged code (before the first change)
Files: `pip2_build/results/waves_before.json` and `.txt` (`python wave_eval.py before`). Graded by hand against `expect`.
| Set | Whole-message routing (correct / unclear / wrong) | End-to-end grade | Notes |
|---|---|---|---|
| dev20 | 14 / 1 / 5 | 11 PASS, 4 PARTIAL, 5 FAIL | graded on 2026-10-16 (R1-3, R1-8, R1-9, R2-5, R2-10 fail) |
| fresh24 | 17 / 4 / 3 | **10 PASS, 9 PARTIAL, 5 FAIL** | FAIL: F-08, F-09, F-16, F-17, F-20. PARTIAL: F-03, F-05, F-06, F-07, F-12, F-13, F-14, F-15, F-21 |
| dialogues | n/a | **5 of 8 pass** | fail: D-3 ("when was that?" -> menu), D-5 (window not inherited on topic switch), D-8 ("and the day before?" keeps the old window) |
A trailing "I wasn't sure what you meant by ..." note on a part the facts already cover is treated as polish, not as a grade change
(same rule for dev20 and fresh24), which makes the baseline look slightly better than a strict reading.

Resulting pass marks (from section 3): W1-C needs fresh24 PASS >= 14 and FAIL <= 3; W1-D needs dialogues >= 5; W2-C needs >= 7.
