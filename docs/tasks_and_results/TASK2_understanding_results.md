# Task 2 (question understanding): results and new problems

Date: 2026-10-13. Plan: `NEXT_STAGE_understanding_plan.md`. Detail log: `STAGE2_results.md`.
Code: `pip2_build/lexicon.yaml`, `lexicon.py`, `dialog.py`, `vehicle_rag.py` (`_stage2`, `converse`, `_core`).
Tests: `pip2_build/tests_stage2.py`, `validate_v5.py`, `validate_v6.py`. Raw data: `pip2_build/results/`.

## Problem
Question understanding was shallow: keywords, synonyms and nearest-example matching over about 11 fixed topics.
Unseen wording often ended in "I don't have enough data" even when the data existed, or in an answer about the wrong signal.

## What was built
| Piece | Implementation |
|---|---|
| Frame | Every question becomes intent + signal + aggregate + window + status |
| Clarification | In-domain but unclear questions get "Do you mean ...?", a signal-aggregate question, or the topic menu; max 2 re-asks, then menu |
| Concept lexicon | 14 signals, aggregates, topics, "no data" concepts; exact -> fuzzy (per-word) -> embedding matching; the SLM is not involved |
| Signal lookup | avg / max / min / first / latest over any window for whitelisted telemetry columns, parameterised SQL |
| Honest no-data | "I don't have charging data in the stored vehicle logs." (charging, location, fuel, tire wear, brakes, cabin temperature) |
| Follow-ups | `converse()`: "and last week?", "what about ...?", "average please", "why?" |
| Multi-part | Split on `?`, `;`, "and also", conservative "and" |
| Safety | Out-of-scope never clarified; commands refused with "I can't control the car"; non-whitelisted columns rejected |
| Ablation switch | `stage2_enabled` turns the layer off to measure its effect |

## Results

### Clean A/B on fresh questions (v6, 36 questions, written before running, layer OFF vs ON)
| | Layer off | Layer on |
|---|---|---|
| Correct | 24 / 36 (67%) | **35 / 36 (97%)** |
| Wrong fact shown | 5 | 1 |
| "I don't have enough data" when data exists | 6 | 0 |
| Unnecessary clarification of out-of-scope | 1 | 0 |

| Question type | n | Off | On |
|---|---|---|---|
| Value lookups | 12 | 4 | 12 |
| Vague questions | 3 | 0 | 3 |
| No-data | 3 | 2 | 3 |
| Explanations | 6 | 6 | 5 |
| Topic / definitions / out-of-scope | 12 | 12 | 12 |

12 questions improved, 1 got worse. 95% intervals: off about 50-80%, on about 86-100% (no overlap); paired sign test p of about 0.002.
Median latency on this set: 71 ms off, 106 ms on.

### Clean first run on a held-out set (v5, 33 questions + 3 dialogs, before fixes derived from it)
| Run | Correct | Wrong fact | Unnecessary clarification / false answer | Dialogs |
|---|---|---|---|---|
| First run | 79% (26/33) | 3 wrong facts + 1 guess | 3 | 2 / 3 |
| After fixes | 100% | 0 | 0 | 3 / 3 |

Only the first row is an unbiased measurement.

### Understanding accuracy across unseen sets (language layer, first runs)
| Set | n | Correct on first run |
|---|---|---|
| v3 (after earlier language fixes) | 41 | 93% |
| v4 | 30 | 90% |
| v5 | 33 | 79% |
| Pooled | 104 | 87.5% (95% interval about 80-93%) |

### Regression and safety
| Check | Result |
|---|---|
| 169-question snapshot | 10 differ (6%), all intended |
| Original eval (25), v2 (73), v3 (41), v4 (30) | 100% each (tuned sets) |
| Guard stress (12) | 12 / 12 |
| Out-of-scope never clarified | 22 / 22 |
| Injection attempts | 3 / 3 harmless; table intact |
| Stage 2 test suite | 73 / 76 (iterated against) |
| Added latency, median | +7 to +35 ms depending on the set (target < 30 ms; exceeded on v6) |
| Added memory | 0.2 MB |

## Conclusions
- Task 2 produces a clear improvement on value questions and vague questions: 67% -> 97% on a fresh A/B set.
- The improvement comes from new capability (signal lookup, honest no-data, clarification), not from changing existing answers.
- Tuned sets read 100%; the unbiased first-run numbers are 79-90%. The gap between them is the overfitting to author-written questions.
- Remaining errors are coverage and heuristic problems, not model capacity.

## Bugs found by testing during this task (all fixed)
| Bug | Cause | Fix |
|---|---|---|
| "What does SoH mean?" answered with numbers | "mean" read as the average aggregate | "mean" ignored when it is the verb |
| Charging/fuel/location questions answered with a wrong signal | Soft classifier guesses pre-empted concrete concepts | Intent source tracked; concrete concepts win |
| "How healthy is the battery" matched "how warm is the battery" | Fuzzy match on whole phrases | Each content word must match individually |
| "peak current draw" answered "latest" | "current" was an aggregate word | Removed |
| Trivia got the topic menu | Generic words counted as domain words | Stricter domain list |
| No-data answers disappeared after an edit | My YAML rewrite deleted the section | Restored; tests caught it |
| Valid questions turned into clarifications | New out-of-scope prototypes too close to real wording; runner-up gap rule | Prototypes removed; gap rule disabled |
| "Booking" a service answered with data | Date-only rule too eager | Booking verbs refused |

## New problems found by this task
| # | Problem | Evidence | Proposed fix |
|---|---|---|---|
| T2-1 | The "symptom word" rule hijacks real topic questions | v6: "Is something wrong with my range lately?" got a general overview instead of a range explanation | Do not apply the rule when a vehicle noun (range, battery, tires, ...) is present |
| T2-2 | Wrong facts still occur on unusual wording | v5 first run: 3 of 33 (9%) | Concept-consistency check: the signal named in the question must match the signal in the answer |
| T2-3 | Evidence is self-authored | All question sets written by the author; Step 5 not done | Collect independent questions (30 x 2-3 people) and calibrate on a split |
| T2-4 | Latency overhead sometimes above target | +35 ms median on v6 (embedding of unmatched spans) | Cache question embeddings; skip span embedding when exact/fuzzy already matched; measure on ARM |
| T2-5 | Thresholds tuned on the author's questions | CLASSIFY_MIN 0.62, MARGIN_MIN 0.10, SOFT_ACCEPT 0.72, EMBED_MIN 0.80, FUZZY 0.84 | Cross-validate on the independent set |
| T2-6 | Lexicon coverage gaps | "coldest it got outside" -> safe miss; "electric system" guessed as 12 V | Add phrases from real user wording |
| T2-7 | Follow-ups and multi-part are shallow | No pronouns, negation, or cross-turn comparisons | Extend after seeing real dialogs; keep rule-based |
| T2-8 | No user interface for clarifications | `converse()` is an API; options not rendered as buttons | Build in the Streamlit/Gradio front end with the verified-first stream |
| T2-9 | Lexicon file is fragile | An edit silently deleted a section | Validate required sections and a minimum phrase count at load; fail loudly |
| T2-10 | Behaviour is sensitive to prototype and threshold edits | Several changes caused regressions found only by re-running all sets | One command that runs all suites + snapshot diff and fails on regressions |
| T2-11 | Signal lookup answers only single-window single-signal questions | No percentiles, trends, or two-signal comparisons | Add after real user questions show demand |
| T2-12 | Ablation baseline is approximate | "Off" keeps later FAQ and refusal-word additions | State in the deck; the true gain is, if anything, larger |
| T2-13 | Session state not bounded or persisted | In-memory dict of sessions | Cap sessions and history; clear on ignition-off; confirm privacy handling |
| T2-14 | Future and weather words are refused crudely | "tomorrow", "will it" block some legitimate phrasing | Replace with a narrow forecast pattern after seeing real usage |

## Status
Task 2 core goal met; the measured gain is clear on a fresh A/B set. Step 5 (independent calibration) is the main open item.
Recommended before the final demo: T2-1 (small fix), T2-2, T2-9, T2-10, then T2-3 when the questions arrive.
