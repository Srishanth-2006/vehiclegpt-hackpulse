# Raspberry Pi 5 results: independent review

Date: 2026-10-15. Source: `pi_test_results_2026-10-15.zip` (28 files: 3 runs, `REPORT.md`, `results_summary.csv`).
Method: extracted to a scratch folder and read as data only; every headline number re-computed from the raw
per-question rows (`rows[].first_ms / final_ms / ai`); all 12 logs scanned for errors; the report's claims on
memory, throttling and model choice checked against `system.txt`, the JSON fields and (for answer quality) a
re-run of the same models and the same code on the development PC.

## 1. Verdict
**The Pi run is valid and its numbers reproduce.** On a Raspberry Pi 5 (Cortex-A76, pinned to 2 cores, 8 GB,
official power supply, no cooler) the assistant answers common questions in about 86 ms (100% under 2 s) and runs
with either model. The report's recommendation of the 0.5B model for a 2 GB-class board stands, but for a stronger
reason than the report gives (the 1.5B does not fit once the operating system is counted) and with one condition
the report could not know about (the 0.5B writes worse explanations and needs the checks added after this review).

## 2. Verified numbers (valid cases)
| Case | Run | Questions | Common answer p50 / p95 | Final answer under 2 s | AI answer p50 / p95 | AI answers within 2 s | Peak RAM (our processes) |
|---|---|---|---|---|---|---|---|
| No AI | run2 | 96 | 89 / 154 ms | 100% | n/a | n/a | 653 MB |
| qwen2.5 0.5B | run3 (clean) | 96 | 84 / 154 ms | 93.8% | 1.88 s / 5.49 s | **9 of 15** | **1,199 MB** |
| qwen2.5 1.5B | run3 (clean) | 96 | 86 / 154 ms | 84.4% | 8.16 s / 10.83 s | **0 of 15** | **1,866 MB** |
| Verify mode (1.5B) | run2 | 20 | **first 86 / 99 ms**, final 3.58 / 8.14 s | 15% | 8.1 / 9.7 s | n/a | n/a (both models resident) |
| SLM reads every question (1.5B) | run2 | 20 | first 3.33 / 3.75 s | 15% | 7.9 / 8.1 s | n/a | n/a |

Confirmed facts behind the table: pinning really applied (`cores_allowed = 2`, `threads = 2` in every JSON); 15 of 96
questions (16%) reach the SLM, the rest are template, FAQ, refusal or "no data"; no under-voltage or frequency-cap
bits at any time; `0x80000` ("soft temperature limit occurred") appeared only in two 20-question cases after a long
uncooled run; temperatures after load were 68-77 C.

## 3. What the report states too strongly, or misses
| # | Point | Evidence | Correction |
|---|---|---|---|
| 1 | **"Fits in 2 GB: yes for both models"** counts only our processes | `system.txt` at the start of run 1: the OS alone used 485 MiB | With the OS: 0.5B about **1.68 GB (fits, ~360 MB spare)**; 1.5B about **2.35 GB (does not fit a real 2 GB board)**. With a leaner OS (300 MB): 1.50 GB and 2.17 GB |
| 2 | **0.5B answer quality was never measured on the Pi** (rows hold timings, not text) | Same weights and code on the PC, 96 questions, 15 AI answers: raw AI text correct 53% (0.5B) vs 80% (1.5B); after the checks 80% vs 100% | The speed gain of the 0.5B is paid for in explanation quality; the checks do the rest |
| 3 | The three 0.5B misses were **not cosmetic** | "The battery cooling system is working properly" while coolant flow had fallen from 8.4 to 3.2 L/min; "the warning occurred before the cooling-system fault and chain of changes in the minutes before the anchor event" (order reversed, internal rulebook wording leaked) | A false all-clear is the most dangerous failure class. Fixed (section 5) |
| 4 | **"Verify mode: no"** | First answer stayed 70-102 ms for all 20 questions; only the background check takes ~3.2-3.9 s; 17 of 20 questions were checked, 16 agreed, 1 disagreed (a false alarm: battery_temp vs before_warning) | Verify mode is affordable on a Pi 5 if a late "did you mean" note is acceptable. "SLM reads every question" is the one that fails the 2 s target (first answer ~3.3 s) |
| 5 | **Packaging bug (mine)**: the embedding model was never downloaded | `vehicle_rag.py` forces `HF_HUB_OFFLINE=1`; `setup_on_pi.sh` had no download step; my earlier clean-folder test passed because this PC had the model cached | Fixed (section 5). You worked around it by hand; that is why the run succeeded |
| 6 | RAM was inflated in run 1 cases 3-5 and run 2 cases 2-5 | model server keeps a model loaded 15 min (`keep_alive`), and the benchmark counted every resident model | The report's clean rerun is the right data; the benchmark and runner now prevent it |
| 7 | A Pi 5 is not an A5x | A76 @ 2.4 GHz; the Pi 5 matched this PC at 2 threads (1.5B AI 8.2 s vs 7.8 s) | Extrapolation to A55-class cores (about 2-3x slower) is an **estimate**, not a measurement: 0.5B AI ~4-6 s, 1.5B ~16-25 s, common answers ~0.2-0.3 s |

## 4. Model decision (decided 2026-10-15: option A, qwen2.5 0.5B + all checks)
| Option | RAM incl. OS | AI answer (Pi 5) | Explanation quality after the checks (n = 15, tuned) | Use when |
|---|---|---|---|---|
| **A. qwen2.5 0.5B + all checks** | ~1.7 GB | ~1.9 s median | 93% (14 of 15) | RAM is the hard limit (recommended for a 2 GB-class board) |
| B. qwen2.5 1.5B + all checks | ~2.35 GB | ~8 s median | 100% (15 of 15) | the board has 3 GB or more available |
| C. No AI rewrite | ~1.1 GB | n/a | 100% (verified text only) | strictest safety or smallest footprint; common answers ~86 ms |

The explanation text is a readability layer: every fact and number in it comes from the database and passes the
checks, and any rewrite that fails them is replaced by the verified text. Option C is therefore always available
and never worse on correctness, only plainer.

### 4b. The 0.5B is not a usable question reader
The reader modes (verify, fallback, first) let the model read the question as a validated form. Same 36 colloquial
and 20 independent questions as before, form output with 20 examples, 2 threads:

| Model | Mode | 36 colloquial: correct / wrong | 20 independent: correct / wrong |
|---|---|---|---|
| (matcher only) | off | 30 / 3 | 18 / 1 |
| qwen2.5 1.5B | fallback / first | 32 / 4 and 33 / 3 | 18 / 2 and 18 / 2 |
| qwen2.5 0.5B | fallback | 31 / 5 | 18 / 2 |
| qwen2.5 0.5B | **first** | **26 / 10** | **13 / 7** |

The 0.5B falls back on "driver assist" for wording it does not recognise. So with the 0.5B as the default model the
question reader stays the matcher, and `slm_parser.reader_allowed()` refuses to use any model under 1B as a reader
(override: `VEHICLE_ALLOW_SMALL_READER=1`). Verify mode therefore needs the 1.5B, or a fine-tuned small model.

## 5. What changed as a result of this review
| File | Change |
|---|---|
| `pip2_build/vehicle_rag.py` | **Reassurance check**: a rewrite may not say "working properly / normal / no issues" while the verified facts hold a medium or high finding (hard fallback to verified text). The placeholder cause of the sequence rule is never given to a model or a user. Sequence answers must keep the temperature rise, the coolant change and the load (fact groups) |
| `pip2_build/pi_benchmark.py` | Counts only the model under test; reports other resident models separately |
| `pip2_build/run_pi_tests.sh` | Embedder preflight (downloads once if missing); unloads models between cases |
| `pip2_build/setup_on_pi.sh` | Downloads and offline-verifies the embedding model |
| `pip2_build/tests_quality.py` | 5 new tests: false all-clear caught, "looks normal" caught, genuine all-clear not blocked, "not normal" not mistaken for an all-clear, placeholder cause hidden |
| `pip2_build/vehicle_rag.py` (second round, after the decisions) | **Event-order check** for sequence answers: a rewrite that puts the warning before its cause, or a cause after the warning, is replaced by the verified text. `DEFAULT_MODEL` = qwen2.5:0.5b |
| `pip2_build/slm_parser.py` | `reader_allowed()`: models under 1B are not used as the question reader |
| `pip2_build/run_pi_tests.sh` | Five cases: no AI, 0.5B (default), 1.5B (optional), verify 1.5B, SLM reads every question 1.5B |
| `Raspberry Pi/README_START_HERE.md`, `TROUBLESHOOTING.md` | Per-block [LAPTOP]/[PI] labels, custom user and host names, embedder, scp quoting, throttle flags, safe shutdown, memory-measurement note |

Effect on the PC (same 96 questions, 15 AI answers): final AI answers correct, 0.5B 80% -> 93%, 1.5B 100% -> 100%;
raw AI text unchanged (53% / 80%), so the model itself is not better, the checks are stricter. The false
all-clear is now rejected; the one remaining 0.5B miss is an incomplete (not false) explanation of a range drop.

## 6. What to re-run on the Pi (optional, about 10 minutes)
```bash
cd ~/vehicle && unzip -o ~/pi_bundle.zip && source venv/bin/activate
bash run_pi_tests.sh --quick
```
Expect: no embedder error; `ram_peak_mb` about 1.2 GB (0.5B) and 1.87 GB (1.5B) with `other_models_resident` = 0 in
every case; common answers still ~85 ms. The correctness fixes need no Pi run (they were evaluated on the PC).

## 7. Honest limits
- One run per configuration on one uncooled board; 0.5B medians moved by about 0.4 s between runs.
- Answer-quality numbers use 15 explanation answers, on questions the checks were tuned on: indicative, not blind.
- The event-order check is a pattern check on the phrasings seen so far ("the warning occurred before ...",
  "... after the warning", "Before the fault, the warning occurred"). It catches the observed 0.5B failure and blocks
  nothing that was correct on the 15 explanation answers, but a differently worded reversal could still pass; the
  sequence answer is additionally protected by requiring its three fact groups.
- Pi 5 (A76) numbers are a best case for the A5x cores in the brief; the A55 figures above are estimates.
- Memory is measured as the sum of our processes (the model server's reported size); the 2 GB cap constrains the
  Python test process only. The OS figure comes from one `free -h` at the start of run 1.

## 8. Re-run on 2026-10-16 (quick run: 20 questions per case, 8 minutes)
This is the optional re-run described in section 6. Source: `pi_test_results_2026-10-16_quick.zip` (stored read-only;
folder `pi_results_20261016_0021`, five cases). Same board (Pi 5, 8 GB, no cooler) with the package rebuilt after the
review: 0.5B default, reassurance / fact-group / event-order checks, runner and benchmark fixes, embedder download.
Method: extracted to a scratch folder and read as data only; every figure recomputed from the per-question rows and
compared question by question with the 15 Oct runs.

### 8.1 What it confirms
| | 15 Oct | 16 Oct (quick) | Verdict |
|---|---|---|---|
| Cases that ran | embedder fixed by hand | 5 of 5 exit 0, no errors, no manual step | packaging fixed |
| Common answers, median / p95 | 86 / 154 ms (96 questions) | 82 / 99 ms (20 questions), 100% under 2 s | same |
| Peak RAM, 0.5B / 1.5B | 1,199 / 1,866 MB | 1,201 / 1,867 MB | same |
| Other model left in RAM | inflated some runs | 0 in every case | accounting fixed |
| With the operating system (470 MiB used at start) | 1.68 / 2.35 GB | 1.67 / 2.34 GB | 0.5B fits 2 GB, 1.5B does not |
| First answer, verify mode | 86 / 99 ms | 84 / 99 ms | same; 17 checked, 16 agree, 1 false alarm (same question) |
| First answer, SLM reads every question | 3.3 / 3.75 s | 3.3 / 3.9 s (15% under 2 s) | same |

Pinned to 2 cores and 2 threads in every case; every case ran under the 2 GB cap (`systemd-run ... MemoryMax=2G`).

### 8.2 The AI median looks worse, and is not
0.5B AI answers: median 5.05 s, 1 of 5 within 2 s (15 Oct full run: 1.88 s, 9 of 15). The quick set contains only five
AI questions (numbers 0, 1, 2, 4 and 7 of the 96) and they are the multi-fact ones. Per question the times match the
15 Oct clean rerun:

| Question | 0.5B 15 Oct | 0.5B 16 Oct | 1.5B 15 Oct | 1.5B 16 Oct |
|---|---|---|---|---|
| range reduced over two weeks | 8.26 s | 8.25 s | 10.83 s | 10.78 s |
| less distance on a full charge | 1.42 s | 1.41 s | 3.68 s | 3.66 s |
| reason for reduced range this month | 3.41 s | 3.41 s | 7.57 s | 7.54 s |
| what happened before the overheating warning | 5.49 s | 5.83 s | 11.72 s | 9.57 s |
| range worse than last week | 5.07 s | 5.05 s | 9.87 s | 9.84 s |

The 15 Oct runs are not fully consistent with each other (the 1.5B took 4.8 s on "range worse than last week" in the
full run and 9.9 s in the clean rerun); this run agrees with the clean rerun. **Consequence for the submission:** the
flagship explanation questions take 3 to 8 s with the 0.5B and 4 to 11 s with the 1.5B on a Pi 5. The 2 s target is met
by the verified answer shown first (about 0.1 s); the AI-written explanation arrives afterwards and must be described
that way.

### 8.3 New observations
| # | Observation | Evidence | Status |
|---|---|---|---|
| 1 | The first reader call after a model load costs about 30 s (verify and "SLM reads" modes only) | question 0: first answer 30.3 s and final 40.95 s ("SLM reads"), final 40.9 s (verify); every later question about 3.3 s; the 15 Oct quick run showed 38.6 s for the same question | open (H16): send one dummy reader request at start-up so the example prompt is loaded early; the default path makes no reader call |
| 2 | Soft temperature limit reached again | `0x80000` set during case 4 after about 7 minutes of continuous load; 57-60 C at the start of each case, 75-78 C after the AI cases; no under-voltage; cases 1-3 stayed `0x0` | open: add a cooler; first-answer timings in cases 4-5 are unchanged, so no visible effect |

### 8.4 What this run cannot show
- Answer quality: the Pi rows store timings, not text. Quality numbers stay the PC measurements (0.5B 93%, 1.5B 100% on
  15 AI answers, tuned set).
- Only 20 of the 96 questions ran: the full-set p95 and the 93.8% "final answer under 2 s" were not re-measured.
- A Pi 5 (Cortex-A76) is still a best case for the A5x cores in the brief; the 2-3x slower estimate for A55 is unchanged.

**Verdict:** no code change is needed. The 15 Oct figures stand and this run confirms the packaging and memory fixes.
Open items: H16 (reader pre-load, opt-in modes only) and H17 (describe the AI explanation as the follow-up to the 0.1 s
verified answer).
