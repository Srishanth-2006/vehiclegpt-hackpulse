# Task 1 (speed): results and new problems

Date: 2026-10-13. Code: `pip2_build/vehicle_rag.py` (`answer_stream`, `needs_ai`, `make_prompt_compact`), harness `pip2_build/speed_eval.py`,
raw data `pip2_build/results/speed_*.json`, log `pip2_build/results/speed_run.log`.

## Problem
AI wording took about 8 s per answer (laptop, 2 threads). The case study asks for under 2 s on common queries.
Measured breakdown for `qwen2.5:1.5b`: retrieval 16 ms; AI reading the prompt about 4 s; AI writing about 4 s.
Parallel retrieval was not a factor (1.04x).

## What was built
| Fix | Implementation |
|---|---|
| A. Verified answer first | `answer_stream()` yields the deterministic answer, then streams AI tokens, then a final event. `answer()` returns `verified_answer`, `verified_ms` |
| B. Skip the AI when it adds nothing | `needs_ai()`: AI only for `range_drop`, `before_warning`, `overview`, and only if the verified answer exceeds 25 words |
| C. Shorter prompt | `make_prompt_compact()`: the AI rephrases the verified summary plus up to 3 causes; fixed instruction text first |
| D. Shorter output | 60 tokens, 1-2 sentences; `num_ctx` 1024 |
| Legacy mode | `style="legacy"` reproduces the old behaviour for before/after comparison |

## Results (96 questions, `qwen2.5:1.5b`, 2 threads, laptop)
| Metric | Before (legacy) | After (A-D) |
|---|---|---|
| Time to first useful answer, median | 6,614 ms | 61 ms |
| Questions with a usable answer under 2 s | 26% | 100% |
| Questions that call the AI | 71 / 96 (74%) | 22 / 96 (23%) |
| AI wording time, median when used | 7,681 ms | 5,986 ms |
| AI first word, median | 3,003 ms | 2,364 ms |
| Prompt tokens (mean) | 277 | 244 |
| Generated tokens (mean) | 78 | 58 |
| AI answers replaced by the guard | 32% | 5% |
| Final answers correct | 96% | 97% |
| AI answers worse than the verified answer | 4 / 71 | 3 / 22 |

### Other models on the new setup (same 96 questions)
| Model | Final correct | AI raw correct | AI first word | AI total (median) | Guard replaced |
|---|---|---|---|---|---|
| qwen2.5:1.5b | 97% | 86% | 2.4 s | 6.0 s | 5% |
| qwen3:1.7b (no-think) | 96% | 82% | 2.5 s | 6.4 s | 0% |
| gemma3:1b | 95% | 77% | 5.7 s | 7.9 s | 0% |
| qwen2.5:0.5b | 94% | 73% | 2.3 s | 3.6 s | 0% |

Model choice unchanged: **qwen2.5:1.5b** (qwen2.5:0.5b as a speed fallback).

## Semantic understanding check
Snapshot of 169 distinct questions before and after: **0 deterministic answers or routing decisions changed**
(`results/snapshot_before_speed.json` vs `results/snapshot_after_speed.json`).

## Conclusions
- The "under 2 s for common queries" requirement is met by delivering the verified answer first (60 ms median).
- Most of the gain is from A and B. C and D gave modest gains because the verified summary is itself fairly long.
- The AI wording itself is not under 2 s on this laptop (about 6 s) and will be slower on a real ARM board.

## New problems found by this task
| # | Problem | Evidence | Proposed fix |
|---|---|---|---|
| T1-1 | AI rewrite can be less complete than the verified answer | 3 of 22 AI answers (4 of 71 legacy) were wrong when the verified one was right: dropped a cause (tire pressure), said "no information" when data existed, attached P0A80 to the 12 V circuit | Show the verified answer as primary and AI as a secondary summary; add a completeness check (AI must contain the key numbers and causes of the verified answer or it is discarded) |
| T1-2 | The guard does not catch omissions or misattributions | Same cases: numbers fine, words overlap | Completeness check above; add a "which entity does this number belong to" check for codes and signals |
| T1-3 | Prompt shrank only 12% | 277 -> 244 tokens | Build a shorter machine summary for the AI (key figures only) instead of reusing the display text |
| T1-4 | Quality figures use tuned question sets | The 96 questions include sets used for fixes | Re-measure on the independent question file when it exists |
| T1-5 | Measured on a fast laptop, 2 threads | Not an A53/A55 board | Re-run `speed_eval.py` on a Pi or ARM VM |
| T1-6 | 23% of questions still wait about 6 s for the AI wording | Hard-tier explanations | Acceptable if the verified answer is shown first; confirm in the UI design |
| T1-7 | Streaming UI not built | Only the generator API exists | Implement in the Streamlit/Gradio front end |

## Status
Task 1 core goal met. Follow-ups T1-1 and T1-2 are recommended before the final demo.
