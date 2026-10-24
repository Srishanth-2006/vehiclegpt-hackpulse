# PIP2 build results and SLM selection

Date: 2026-10-12. All numbers come from `results/*.json` and `results/rescored.json` in this folder.

## Recommendation
**Qwen2.5-1.5B-Instruct (Q4_K_M via llama.cpp/Ollama)** as the explanation model.
Runner-up if RAM is the binding limit: **Gemma-3-1B-it**. Not recommended for this budget: Qwen3-1.7B (1.6 GB loaded), Phi-3-mini (2.9 GB), Llama-3.2-1B (weak), Qwen2.5-0.5B (too inaccurate).

The SLM is *not* on the 2-second path. The cache, FAQ and deterministic tiers meet 2 s; SLM generation takes
roughly 4-17 s on 2 threads in every test.

## What was built
| Piece | File |
|---|---|
| Research notes with sources and confidence | `research_notes.md` |
| Rulebook (17 rules; each `sourced` or `assumption`) | `rulebook.yaml` |
| FAQ sheet | `faq.yaml` |
| Synthetic dataset generator (28 days, 9,060 telemetry rows, 32 events, 49 logs) | `generate_dataset.py`, `data/` |
| Pipeline (cache, FAQ, router, parallel retrieval, context, SLM, guard) | `vehicle_rag.py` |
| Eval set (25 questions: 8 hard, 9 medium, 5 easy/FAQ, 3 out-of-scope) | `eval_set.py` |
| Benchmark and re-scoring | `benchmark.py`, `rescore.py` |

### Dataset scenarios (grounded in `research_notes.md`)
| Scenario | Encoded as |
|---|---|
| Range loss | Ambient 17 C -> ~8 C average; heater use up ~3.6x; slow tire leak 36 -> ~29.5 PSI; efficiency +27% over two fortnights |
| Battery over-temperature | Day 12 highway trip; coolant flow falls from 8 to 3.2 L/min; pack above 45 C for ~17 min, peak 47.5 C |
| Cell imbalance | Delta rises 18 -> ~130 mV over days 9-13; DTC P0A80 |
| 12 V / DC-DC fault | Day 26; 12 V falls to 11.0 V; DTC P0AFA; ECU comm loss; ADAS system fault |
| ADAS disengagements | Day 27: 2 camera obscured (frost), 1 lane markings, 1 driver override; background overrides earlier |

## Retrieval: parallel vs sequential
| Mode | mean | p50 | p95 |
|---|---|---|---|
| Sequential | 9.0 ms | 9.6 ms | 16.0 ms |
| Parallel (4 threads) | 7.2 ms | 7.5 ms | 14.3 ms |

Speedup 1.25x on first measurement. After the language-understanding layer was added (see `VALIDATION.md`) a re-run gave
about 8.0 ms parallel vs 8.3 ms sequential, i.e. 1.04x. The telemetry SQL branch dominates; events, rules and logs are ~1 ms or less.
At this data size parallel retrieval is effectively a wash, and retrieval is negligible next to generation. Keep it as a
scaling hook for larger histories, but do not claim it as a latency win.

## Language understanding validation
See `VALIDATION.md`. First-run accuracy on unseen question sets: 59% with the original keyword parser, then ~93% and ~90%
on two later unseen sets after adding synonyms, an embedding intent classifier, date parsing, refusal rules and a
stronger guard. Post-tuning 100% figures are on sets used for tuning and are not a generalisation claim.

## Deterministic baseline (no SLM)
Template answers from retrieved facts and triggered rules scored **1.00** on the 25-question set (25/25).
Caveat: the template and the eval set were written by the same author while iterating on this data, so this number is optimistic.
Its role is a floor: any SLM must be judged on fluency and robustness, not on adding correctness.

## SLM comparison (2 threads, num_ctx 1536, temperature 0, max 110 new tokens, thinking disabled for Qwen3)
Score = fraction of required evidence groups and numbers present (0-1). "Raw" = SLM text as generated;
"With guard" = answers containing unsupported numbers/dates are replaced by the template answer.

| Model | Raw | With guard | Guard replaced | TTFT p50 | Total p50 | Loaded memory |
|---|---|---|---|---|---|---|
| **qwen2.5:1.5b** | 0.91 | **0.93** | 29% | 4.1 s | 8.4 s | 1,094 MB |
| gemma3:1b | 0.88 | 0.91 | 24% | 6.9 s | 9.9 s | 878 MB |
| qwen3:1.7b (no-think) | 0.88 | 0.90 | 6% | 2.4 s | 6.9 s | 1,586 MB |
| phi3:mini (3.8B) | 0.83 | 0.85 | 12% | 9.3 s | 17.3 s | 2,850 MB |
| qwen2.5:0.5b | 0.71 | 0.81 | 29% | 3.1 s | 4.1 s | 450 MB |
| llama3.2:1b | 0.68 | 0.68 | 24% | 3.7 s | 6.6 s | 1,433 MB |

### How the choice was made
1. Hard filter: must load in well under 2 GB with an embedder, SQLite and the OS. Removes phi3:mini; qwen3:1.7b is borderline-to-over.
2. Accuracy (with guard): qwen2.5:1.5b 0.93, gemma3:1b 0.91, qwen3:1.7b 0.90. These three are within about one question of each other on n=25, so accuracy alone does not separate them.
3. Tie-breakers: memory (qwen2.5:1.5b 1.1 GB vs qwen3 1.6 GB), instruction compliance, failure style.
   - gemma3:1b sometimes prefixed correct answers with a spurious "I don't have enough data" line.
   - qwen2.5:1.5b invented details (e.g. timestamps) in 29% of answers; the guard catches these, and the template then answers correctly.
   - qwen3:1.7b was the most faithful (6% replaced) and had the best time-to-first-token, but is the heaviest of the three.
4. Result: qwen2.5:1.5b. If the board cannot spare ~1.1 GB, use gemma3:1b. If it has more RAM (>= 3 GB) and faithfulness matters most, qwen3:1.7b with thinking disabled is a reasonable alternative.

## Findings worth knowing
- **No model produced an answer under 2 s on 2 threads.** The fastest (qwen2.5:0.5b) had median 4.1 s total.
- **Qwen3 needs thinking disabled.** With default settings it spent all 110 tokens on hidden reasoning and returned empty answers (score 0.32). That run was a harness error, not a model result, and is excluded.
- **The numeric guard had a bug.** Timestamp fragments (11:03:00 -> 3) polluted the allowed-number set, so wrong small counts passed. Fixed by checking dates/times as whole strings and removing them before number comparison; 7 unit tests pass. All SLM scores above use the fixed guard (offline re-score of stored raw answers).
- **Model training was not done.** The deterministic path already answers every eval question, and the SLM errors observed are hallucinated details that the guard catches. LoRA fine-tuning on data generated by the same synthetic generator would mostly teach the model our template. Reconsider only if (a) a real or independently-authored eval shows format failures, or (b) the guard replaces too many answers on real queries.

## Limitations (read before quoting numbers)
- **Not the target hardware.** Tests ran on a 12-core, 17 GB Windows laptop with Ollama limited to 2 threads. That is not an A53/A55 board; real latency will be higher (unmeasured).
- **Memory numbers** are Ollama's loaded size (weights + KV cache at ctx 1536), not whole-system peak RSS.
- **Small, author-written eval (n=25), one run per model at temperature 0.** Differences under ~0.05 are not meaningful.
- **Synthetic data.** It encodes the researched factors qualitatively; magnitudes (e.g. +27% efficiency change) are by construction, not physical measurements.
- **Rulebook thresholds** marked `assumption` are planning values, not OEM limits.
- **Embedding model** `bge-small-en-v1.5` was used because it was already cached; it was not compared against alternatives here.
- **Parallel retrieval benefit (1.25x)** is measured on a fast laptop SSD with a tiny database; on an SD card or larger history the ratio will differ.

## Reproduce
```
python generate_dataset.py
python benchmark.py setup            # builds the findings table
python benchmark.py template         # deterministic baseline
python benchmark.py retrieval        # parallel vs sequential
python benchmark.py models qwen2.5:1.5b gemma3:1b --threads 2
python rescore.py                    # re-score stored answers with the current guard
```
