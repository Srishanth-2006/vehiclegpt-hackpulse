# Validation report (deterministic path, no SLM)

Date: 2026-10-13. Re-run with `python validate.py`, `validate_v3.py`, `validate_v4.py`, `python validate.py guard`.

## Method
- Question sets written by the pipeline's author (not independent people), phrased to avoid the parser's trigger words where a normal person would, plus deliberately unsupported requests.
- Expected answers are computed from the SQLite data, not from the pipeline.
- Outcomes: **correct**, **abstained** (safe miss), **wrong** (answered, incorrect), **false answer** (should have refused but answered).
- Each set was run before and after fixes. Only a set's *first* run (before any fix derived from it) is a clean measurement.

## The numbers that count (first run on questions the fixes had not seen)

| Set | n | Pipeline state when first run | Correct | Abstained | Confidently wrong |
|---|---|---|---|---|---|
| v2 | 73 | Original keyword parser | **59%** | 36% | 5% |
| v3 | 41 | Original parser (baseline) | **49%** | - | - |
| v3 | 41 | After fixes driven by v2 | **93%** | 2% | 5% |
| v4 | 30 | After fixes driven by v2 + v3 | **90%** | 7% | 3% |

So: the original pipeline reached only about half on new wording; after the language-understanding layer it
reached about 90% on unseen sets, and that figure held on a third set.

## Numbers after tuning (do NOT quote as generalisation)
| Set | Correct |
|---|---|
| Original eval (25) | 100% |
| v2 (73) | 100% |
| v3 (41) | 100% |
| v4 (30) | 100% |
| Guard stress (12 crafted bad/good answers) | 12/12 |

These are on sets used to find and fix failures.

## What changed in the pipeline because of this
| Problem found | Fix |
|---|---|
| 24 of 26 misses had "unknown" intent (keyword parser) | Synonyms (town, motorway, tyre, regen...), bare-word map, embedding-based intent classifier |
| Out-of-scope questions matched in-scope topics | Out-of-scope prototypes + margin rule (in-scope must beat out-of-scope by 0.10); keyword filter for unsupported topics |
| Commands ("open the trunk") | Explicit refusal: "I can only report on vehicle data. I can't control the car." |
| Dates, weekdays, "last 48 hours" unsupported | Explicit-window parser |
| General health questions had no handler | New `overview` intent |
| "right now" answered with a 28-day maximum | "Latest reading (timestamp, not live)" with an honest staleness note |
| Guard missed wrong causes, wrong direction, swapped units | Cause-clause overlap check and unit check added to the numeric/date guard |
| "cold weather" tripped the weather filter | Filter limited to forecast-style phrases |
| Booking verbs answered with data (regression found by re-running the old set) | Booking/ordering verbs refused |

## Remaining weaknesses
- Question sets were written by the same author as the pipeline. Independent questions from other people are still needed.
- Intent classifier thresholds (0.62 similarity, 0.10 margin) were set on these sets; they may not transfer.
- The guard's cause check is lexical (word-stem overlap with the supplied facts and rule text). A wrong cause that reuses supplied words passes; a correct cause worded differently is replaced by the plain template (safe but plainer).
- Dataset is synthetic; the questions probe language handling, not real-world diagnostic skill.
- No test of multi-turn conversation, follow-ups ("and last week?"), or non-English input.
- Retrieval parallelism measured 1.25x earlier and 1.04x after the language layer was added; at this data size it is not a meaningful gain.
