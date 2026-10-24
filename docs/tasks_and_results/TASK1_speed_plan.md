# Task 1 plan (speed), pointwise

Status: executed. Results in `TASK1_speed_results.md`.

## Goal
Common queries answered in under 2 seconds on the edge device (case study: "response time under 2 seconds for common queries"),
without making question understanding worse.

## Measured starting point (qwen2.5:1.5b, 2 threads, laptop)
| Step | Time |
|---|---|
| Retrieval (database, rules) | 16 ms |
| AI reads the prompt (~320 tokens) to first word | ~4.1 s |
| AI writes ~76 tokens at ~17 tokens/s | ~4.3 s |
| Total | ~8.4 s |

Observations: retrieval is negligible (parallel retrieval gave only 1.04x); the cost is entirely in the AI step, split between reading and writing.

## Options considered
| # | Fix | Effect | Cost / risk |
|---|---|---|---|
| A | Show the verified answer first, then stream the AI wording | Common queries meet 2 s in practice | Two versions shown |
| B | Skip the AI when it adds nothing (single lookups, counts, code meanings) | Removes 4-17 s for most queries | Plainer wording for those |
| C | Shorter prompt (~320 -> ~120 tokens), fixed instruction text first for prefix caching | First word earlier | Slightly less context |
| D | Cap output (about 40-60 tokens, 1-2 sentences) | Total about halves | Shorter answers |
| E | Use the 0.5B model for easy/medium questions | About 2x faster | Lower accuracy |
| F | Tune the runtime for ARM (build flags, threads, quantisation type) | Unknown | Needs the real board |

## Decision and order
1. Do A and B first: they satisfy the requirement itself and do not touch the model.
2. Then C and D: make the remaining AI wording cheaper.
3. Skip E for now (accuracy cost measured at 0.81 vs 0.93).
4. F only when ARM hardware is available.

## Implementation steps
1. Snapshot all deterministic answers (169 questions) before changing anything.
2. Restructure the answer path: deterministic core first, AI as an optional second stage (`answer_stream`).
3. Add a policy `needs_ai`: only for explanation intents (range drop, before-warning, overview) and only if the verified answer exceeds 25 words.
4. Add a compact prompt that rephrases the verified summary plus up to 3 causes.
5. Cap output at 60 tokens, context window 1024.
6. Keep a `legacy` mode that reproduces the old behaviour, for a like-for-like comparison.
7. Re-diff the 169-question snapshot: no unintended change allowed.
8. Run the before/after harness (`speed_eval.py`) on the same 96 questions; report time to first useful answer separately from time to AI wording.
9. Repeat for the other candidate models on the new setup.

## Acceptance criteria
| Criterion | Target |
|---|---|
| Time to first useful answer, median | under 2 s (target far below) |
| Share of questions with a usable answer under 2 s | 100% |
| Semantic regression | 0 of 169 answers or routing decisions changed |
| AI answers replaced by the guard | not higher than before |
| Final correct answers | not lower than before |

## Out of scope for this task
Completeness check of the AI rewrite (logged as T1-1/T1-2); streaming UI (T1-7); ARM measurement (T1-5).
