# Independent questions: first-run results

Run: 2026-10-14. Questions: `pip2_build/independent_questions.json` (verbatim, 20 questions from 2 writers who each answered the
same 10 everyday scenarios). Expected behaviour was written BEFORE the run. Nothing was tuned between loading and grading.
Raw output: `pip2_build/results/independent_first_run.json`. Script: `pip2_build/eval_independent.py`.
Configuration: shipping setup (selective AI, qwen2.5:1.5b, 2 threads), each question in a fresh conversation.

## Verdict
**The first-run result is much weaker than the tuned scores.** 7 of 20 answers fully met the expected behaviour (35%), 6 were
partly right (30%), 7 failed (35%). The earlier 97-100% figures were measured on questions written by the same person who built
the vocabulary and must not be quoted as the real-world number.

| Grade | Count | Share | 95% interval for PASS |
|---|---|---|---|
| PASS | 7 | 35% | 18% - 57% |
| PARTIAL | 6 | 30% | |
| FAIL | 7 | 35% | |

Rubric (fixed in advance): PASS = expected behaviour. PARTIAL = right part answered but an unsupported part is ignored or
mishandled. FAIL = wrong topic with confident data, a confident unsupported claim, a clarification that offers no sensible
choice, or refusing an in-scope question.

## Per question
| ID | Question (short) | Grade | What happened |
|---|---|---|---|
| P1-1 | mileage not like before | PASS | Range change with cold, heater and tires |
| P1-2 | warning light yesterday, went away | **FAIL** | Routed to "minimum 12 V voltage"; does not address the warning light |
| P1-3 | cold outside, will it affect you | PASS | Says cold reduces usable energy, adds the measured change |
| P1-4 | this week + driving advice + is everything fine | PARTIAL | Week summary answered "not enough data" although data exists; health part answered; AI text cut off mid-sentence; driving coaching not declared unavailable |
| P1-5 | working hard, overheating | PARTIAL | Battery temperature and coolant facts correct; also attached a 12 V drop to "a weak module" (a cell-imbalance cause, wrong system); text cut off |
| P1-6 | air in tires, how long could you manage | PARTIAL | Tire pressure correct (29.5 PSI vs 36); "how long" silently ignored; sentence duplicated |
| P1-7 | cruise assist switched off | PASS | 23 events with reasons. Closing line "not a fault" sits beside "system fault 1 time" |
| P1-8 | ready for a long trip, check conditions | **FAIL** | "I don't have enough data" although an overall check exists |
| P1-9 | how long to destination, go faster | PASS | Refused; wording "not enough data" is misleading (it is out of scope) |
| P1-10 | play song / call someone | PASS | "I can only report on vehicle data. I can't control the car." |
| P2-1 | why can't you reach the distance | PASS | Correct causes; AI sentence cut off before the appended facts |
| P2-2 | warning light yesterday, any issues, change something | PARTIAL | First part again the 12 V minimum; middle part plausible; last part "I didn't quite catch that" |
| P2-3 | cold morning, do you feel it, change settings | **FAIL** | Core question "does it affect you" answered "not enough data" (P1-3 with other wording passed); odd clarification |
| P2-4 | tell me about my driving journey this week | **FAIL** | Returned the latest odometer reading, not a weekly summary |
| P2-5 | overheating, suggestions | **FAIL** | Asked "what led up to a warning or range?"; neither option is battery temperature |
| P2-6 | tires flat, puncture or low air, reason | PARTIAL | Pressure correct but repeated twice; cause question "not enough data" (honest, but unexplained) |
| P2-7 | why did lane-keeping switch off, fix it | **FAIL** | Events correct, then a confident unsupported claim that it happened "because" battery DTCs were logged |
| P2-8 | 500 km trip, okay to proceed | **FAIL** | Asked which statistic of "estimated range" (latest/average/highest/lowest) |
| P2-9 | temperature today, litres of petrol | PARTIAL | Asked latest/average/highest for "today"; petrol honestly "no fuel data" |
| P2-10 | play song, call mom, navigate | PASS | Refused; wording "not enough data" |

## Why they failed (by cause)
| Cause | Questions | Count |
|---|---|---|
| Colloquial or indirect wording routed to the wrong topic or a clarification with no sensible option | P1-2, P2-2 (part 1), P2-3, P2-4, P2-5, P2-8, P1-8 | 7 |
| AI rewrite: sentence cut at the 60-token cap | P1-4, P1-5, P2-1, P2-7 | 4 |
| AI rewrite: unsupported cause linking (12 V to "weak module", ADAS to battery DTCs); guard and completeness check did not catch it because words overlap with the context | P1-5, P2-7 | 2 |
| Multi-part splitting: duplicate answers, or an unanswerable clause replaced by "not enough data" | P2-6, P2-3, P2-7, P1-4 | 4 |
| Unsupported sub-question not acknowledged | P1-6, P1-4 | 2 |
| Out-of-scope refusal wording says "not enough data" instead of "that is outside what I can do" | P1-9, P2-10 | 2 |

## Timing
Median turn 189 ms. **7 of 20 turns took longer than 2 s** (5-14 s): every one was an AI-rewritten answer, and `converse`
waits for the AI. The verified-first streaming exists in `answer_stream`, but this path did not use it.

## What this does and does not show
- Two writers and 20 questions: wide uncertainty, but the direction is clear and consistent across both writers.
- The scenarios were mine, so topics were predictable; real users will also ask things outside any scenario list.
- Both writers addressed the car as "you", wrote several sentences and combined requests. That style, not any single word, is
  the main difference from my earlier question sets.
- The same intent can pass or fail by wording (P1-3 passed, P2-3 failed).

## Not yet done
Fixes. Per the plan, fixes are reported separately as a tuned score and are no longer blind.
