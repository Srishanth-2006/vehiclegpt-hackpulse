# Task 2 (question understanding v2): results

> Summary with the clean A/B result (off vs on) and the full problem list: `TASK2_understanding_results.md`.

Date: 2026-10-13. Plan: `NEXT_STAGE_understanding_plan.md`. Code in `pip2_build/`:
`lexicon.yaml`, `lexicon.py`, `dialog.py`, changes in `vehicle_rag.py` (`_stage2`, `converse`, `_core`), tests in
`tests_stage2.py`, `validate_v5.py`. Raw outputs in `pip2_build/results/`.

## What was built
| Plan step | Status | Implementation |
|---|---|---|
| 0. Safety net | Done | Baseline snapshot `results/snapshot_stage2_baseline.json` (169 questions) |
| 1. Frame + clarification | Done | Each question gets a frame (intent, signal, aggregate, window, status). In-domain unclear questions are clarified instead of refused |
| 2. Concept lexicon | Done | `lexicon.yaml`: 14 signals, topics, aggregates, "no data" concepts. Exact -> fuzzy (per-word) -> embedding matching; SLM not involved |
| 3. Signal lookup | Done | Whitelisted telemetry columns, parameterised SQL, avg/max/min/first/last; honest "I don't have X data" |
| 4. Follow-ups | Done | `converse()`: "and last week?", "what about ...?", "average please", "why?" |
| 5. Calibration on independent questions | **Pending** | Needs the question file from other people |
| 6. Multi-part questions | Done (basic) | Split on `?`, `;`, "and also", and conservative "and" |

## Behaviour now
| Situation | Behaviour |
|---|---|
| Unclear but in-domain ("battery stuff", "the dash is showing some stuff") | Asks: "Do you mean ...?" or the menu of supported topics |
| Signal named, no aggregate ("speed") | "Do you want the latest reading, the average, the highest or the lowest?" |
| Reply to a clarification | Used as the missing value (ordinals, yes/no, aggregate words); a new question cancels it |
| Two clarifications without success | Menu, then stops |
| Charging, fuel, location, brake or tire wear | "I don't have charging data in the stored vehicle logs." |
| Commands | "I can only report on vehicle data. I can't control the car." |
| Out-of-scope | Refused, never clarified |
| "Average heater power last week?" etc. | Computed from SQLite with the stated window |

## Results
### Clean held-out set (v5, written before running, 33 questions + 3 dialogs)
| Run | Correct | Confidently wrong / false answers | Dialogs |
|---|---|---|---|
| First run (before fixes derived from it) | **79% (26/33)** | 4 wrong, 3 false answers | 2 / 3 |
| After fixes | 100% (33/33) | 0 | 3 / 3 |

Only the first row is an unbiased measurement. The post-fix row is on a set used for fixing.

### Regression and safety
| Check | Result |
|---|---|
| 169-question snapshot | 10 differ (6%), all intended: 3 charging questions -> specific "no data", 2 definitions -> FAQ, 3 FAQ answers with corrected routing label, 1 refusal wording, 1 date-only question now an overview of that day |
| Original eval (25), v2 (73), v3 (41), v4 (30) | 100% each (tuned sets) |
| Guard stress (12 cases) | 12 / 12 |
| Out-of-scope never clarified | 22 / 22 |
| SQL injection attempts | 3 / 3 harmless, table intact; non-whitelisted lexicon column rejected |
| Stage 2 test suite | 73 / 76 (iterated against while fixing) |
| Added latency (median) | +7 to +24 ms across runs (target < 30 ms) |
| Added memory | 0.2 MB (128 phrase vectors) |

## Acceptance criteria from the plan
| Criterion | Target | Result |
|---|---|---|
| No unintended regression on snapshot | none | Met (10 differences, all intended) |
| Correct or correctly-clarified on a fresh unseen set | >= 90% | **Not met on first run (79%)**; 100% after fixes but no longer unseen |
| Out-of-scope questions that trigger clarification | 0% | Met |
| Clarification resolves in <= 2 turns | >= 80% | Met on scripted dialogs (14/14); not measured on real users |
| Confidently wrong | <= 3% | Met on tuned sets; 21% (7/33) on first clean run |
| Added latency | < 30 ms | Met |
| Added memory | < 50 MB | Met |

## Problems found and fixed during this task (all found by testing)
| Problem | Cause | Fix |
|---|---|---|
| "What does SoH mean?" answered with numbers | "mean" read as the aggregate | "mean" ignored when it is the verb |
| "How's traffic ahead?" clarified | Classifier match without domain words | Out-of-scope words; stricter confirmation rule |
| Soft classifier guesses pre-empted signal lookups | "average speed yesterday" -> drop_date | Intent source tracked; concrete concepts beat similarity guesses |
| "How healthy is the battery" matched "how warm is the battery" | Fuzzy match on whole phrases; function words agreed | Each content word must match on its own |
| "peak current draw" answered "latest" | "current" was an aggregate word | Removed |
| "Who invented the electric motor?" got the menu | Generic words ("electric", "motor") counted as domain | Stricter domain word list |
| No-data answers stopped working after an edit | My YAML rewrite deleted the section | Restored; tests caught it immediately |
| Valid questions turned into clarifications | New out-of-scope prototypes too close to real wording; gap rule | Prototypes removed; gap rule disabled (measured) |

## Known gaps
- "What was the coldest it got outside this month?" -> "I don't have enough data" (phrase not covered; safe miss).
- "my car is acting weird" -> a general overview, not a clarification (judgement call; tests count it as a miss).
- "what's going on with the electric system" -> answered as the 12 V system (a guess).
- Confidence thresholds and lexicon phrases were set on questions I wrote; real users will differ. Step 5 is the remedy.
- Multi-part and follow-up handling is rule-based and shallow (no pronouns, no negation, no comparisons across turns).
- No UI yet: `converse()` exists as an API; clarification options are not rendered as buttons.
- English only; no spelling correction beyond fuzzy phrase matching; no speech input.
- No SLM involvement in understanding by design; harder paraphrases still depend on the example/phrase lists.

## Next
1. Collect the independent question file (30 questions each from 2-3 people) and run Step 5 on a split.
2. Wire `converse()` into the demo UI with the streaming verified-first answer.
3. Task 1 follow-ups T1-1 and T1-2 (AI rewrite completeness check).
