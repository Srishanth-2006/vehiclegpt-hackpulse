# Key numbers: what you may quote, where each comes from, and the caveat

**Rule for the deck: quote only numbers from this file, with the label shown here.** The "Source" column names the project file that holds the raw result.

Legend: **Safe** = clean, quote as is with its label. **With caveat** = quote only together with the caveat. **Do not quote** = not reliable or not ours to claim.

---

## A. Raspberry Pi 5 results (2026-10-19), the headline numbers

Setup to state with them: Raspberry Pi 5 (8 GB), 64-bit Linux, assistant pinned to **2 cores**, 2 GB memory cap, **300 questions** (our test sets mixed with held-out real public data). Source: `pi3_test_results_2026-10-19_full.zip`, section "Raspberry Pi 5 test of PIP3" in `PIP3_final_results.md`.

| Number | Value | Status | Caveat to state |
|---|---|---|---|
| Median time, common questions that do not need the reader | **0.38 s** (235 of 300 questions; 100% under 2 s; slowest 1.65 s) | Safe | Pi 5 is faster than a Cortex-A5x board: say "a best case" |
| Median time, all 300 questions with the reader | 0.46 s; 95% under 2 s | Safe | same |
| Questions that used the reader | 65 of 300 (22%); median 1.8 s; 77% under 2 s; slowest 2.5 s | Safe | Accuracy before speed for long or unclear questions |
| Short questions (12 words or fewer) | 227 questions, 97% under 2 s | Safe | same |
| Accuracy with the reader | **257 correct (86%), 24 asked (8%), 19 wrong (6%)** | With caveat | Our own test questions, not real drivers' |
| Accuracy without the reader | 214 correct / 69 asked / 17 wrong | Safe | shows the reader adds 43 correct |
| Memory, assistant + reader | about **1.3 GB** (617 MB + 703 MB) | Safe | limit is 2 GB |
| Memory, whole machine in use at peak | 1.70 GB (OS included) | Safe | |
| Startup / reader load | 11 s / 2.6 s | Safe | |
| CAN on a virtual bus | **1000 of 1000 frames** decoded, about 516 frames per second | Safe | virtual bus, not a real car |
| Temperature / throttling | 68.6 C at the end, no throttling | Safe | |
| Wording and unit checks | all passed | Safe | |

Earlier quick run (60 questions): 53 correct / 4 asked / 3 wrong; 12 reader questions at about 1.9 s median. It is quoted only in the project record; the 300-question run replaces it.

---

## B. Data and storage

| Number | Value | Status | Caveat |
|---|---|---|---|
| History in the demo | **28 days**: 9,060 telemetry rows (10 s cadence), 32 events, 49 logs, 39 findings | Safe | Synthetic data grounded in research |
| Collection layer test | 45,300 CAN frames, 45,300 VHAL values, 30 SOME/IP notifications, 2 UDS responses, 49 log lines | Safe | Simulated ECUs built from our own database |
| Rebuilt database match | telemetry 9,060/9,060, events 32/32, logs 49/49, findings 39/39 | Safe | same |
| Answer equality | identical answers on both databases for 144 of 144 questions | Safe | |
| CAN decoding (PC, in-process bus) | 200 of 200 frames; SOME/IP 30 of 30 over UDP loopback | Safe | |
| DBC | 5 messages, 15 signals | Safe | |
| Append-only ingestion | 10 of 10 checks passed; 4 new weeks add 9,060 / 32 / 49 rows with every old row unchanged | Safe | tested on a copy and simulated traffic |
| Real-data run | about 1 year of real trips, 3.0 million rows, 21 vehicles (Vehicle Energy Dataset, Apache-2.0) | With caveat | EV/PHEV energy only; no battery temperature, tire, 12 V, ADAS or fault codes in that dataset |

---

## C. The model

| Number | Value | Status | Caveat |
|---|---|---|---|
| Model | Qwen2.5-0.5B-Instruct, LoRA fine-tuned, 8-bit GGUF, **531 MB**, run by Ollama | Safe | A 4-bit file was not produced |
| Training v1 | 1,977 synthetic rows, 2 epochs, 153 min on CPU | Safe | |
| Training v2a / v2b | 1,830 rows (continued from v1) / 2,944 rows (from base); v2b is used | Safe | Public data used: MASSIVE, CLINC150, NHTSA complaints |
| PIP2 model comparison (25 questions, with guard) | qwen2.5:1.5b 0.93, gemma3:1b 0.91, qwen3:1.7b 0.90, phi3:mini 0.85, qwen2.5:0.5b 0.81, llama3.2:1b 0.68 | With caveat | Small, author-written set; differences under 0.05 are not meaningful |
| Why not the 1.5B | about 2.35 GB with the OS on the Pi (does not fit 2 GB); 0.5B about 1.7 GB (fits) | Safe | measured on the Pi 5 in the PIP2 review |
| Rulebook | 15 rules, each marked `sourced` or `assumption` | Safe | assumptions are not OEM limits |
| Embedding model | bge-small-en-v1.5 | Safe | not compared with others |

---

## D. Accuracy progress on the PC (correct / asked / wrong)

| Test | Size | PIP2 (before) | PIP3 (final) | Status |
|---|---|---|---|---|
| Pasted questions (set4) | 100 | 61 / 18 / 21 | 89 / 5 / 6 | With caveat: fixes were made while looking at this set |
| Fresh questions (set5) | 40 | 32 / 4 / 4 | 36 / 3 / 1 | Safe: written before the rules, cleanest set |
| AI-written personas (set6, synthetic) | 90 | 55 / 19 / 16 | 71 / 11 / 8 | With caveat: synthetic; vocabulary widened after seeing it |
| Real public data | 219 | 95 / 104 / 20 | 188 / 20 / 11 | With caveat: includes data of the same kinds used in training (different partitions) |
| - non-car requests (MASSIVE) | 150 | 60 / 82 / 8 | 141 / 7 / 2 | same |
| - driver-assist complaints (NHTSA) | 60 | 31 / 22 / 7 | see `PIP3_final_results.md` | |
| Follow-up turns | 25 | 19 | 23 | Safe |
| Independent questions from two people (PIP2, first run) | 20 | 7 PASS / 6 PARTIAL / 7 FAIL | after fixes 18 PASS | With caveat: later figure tuned on the same questions |

Reading: the front end raised correct answers a lot and cut confident wrong answers a lot, but the exact gain on tuned sets is optimistic. Use the Pi numbers (section A) as the headline.

---

## E. Speed history (so you can explain the reasoning)

| Number | Value | Status |
|---|---|---|
| PIP2 verified answer (PC) | about 60 ms median | Safe |
| PIP2 on the Pi 5, common answers | 86 ms median, 154 ms p95, 100% under 2 s (96 questions) | Safe (Pi 5 best case) |
| A language model writing an answer (PIP2 comparison, 2 threads) | 4-17 s | Safe: why the model is not on the answer path |
| Parallel retrieval gain | about 1.04 times | Safe: do not claim as a speed win |

---

## F. Safety and trust

| Number | Value | Status |
|---|---|---|
| Isolation checks passing | 5 of 5 (process level, on a PC) | With caveat: a real car needs OS-level separation |
| Prompt-injection test | 8 of 24 verified answers leaked an injected claim before the fix, 0 after | Safe |
| AI rewrite test (0.5B, 26 questions) | 6 of 21 passing rewrites still had unsupported claims, advice or a wrong unit; rewrite recommended OFF | Safe |
| Presentation layer | 9 of 9 wording checks; changed 18 of 100 answers, only by wording | Safe |
| Lexicon update tool | 18 checks passed; a harmful phrase was refused by the regression gate | Safe |

---

## G. Do not quote

- "100%" accuracy on any set that was used for tuning.
- Any speed for the real target board (Cortex-A5x). It was **not measured**; only estimated as 2-3 times slower than the Pi 5.
- Real-vehicle performance, camera or QNX support.
- That the effect sizes are "causes". They explain about 31% of the real change and come from a regression.
- That the recipe cache speeds things up. It never produced a hit in our tests.
- Numbers from the first Pi run before the memory fix (it recorded 0 MB for the model).
