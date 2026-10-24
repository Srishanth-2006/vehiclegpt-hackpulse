# Understanding v3: fixes after the independent run, and the minor issues

Run: 2026-10-14. Starting point: `INDEPENDENT_first_run_results.md` (first run on 20 questions from 2 writers: 7 PASS,
6 PARTIAL, 7 FAIL). Code: `pip2_build/vehicle_rag.py` and the modules named below.

## 1. Verdict
- **Blind first-run score is still the 35% from the independent run.** Nothing after that is blind: every fix below was
  made while looking at those same 20 questions.
- On those 20 questions, after the fixes: **18 PASS, 2 PARTIAL, 0 FAIL**, median first answer about 130 ms, no turn waits
  for the AI. This is a *tuned* number.
- The full regression suite passes (169-answer snapshot, all accuracy suites, 8 new test files).
- What is still needed: a second, fresh batch of questions from other people to measure the fixes blind.

## 2. The six problems you listed, and what happened to each
| # | Problem (your list) | What was done | Result |
|---|---|---|---|
| 1 | Wrong topic for roundabout wording; "why a word list, can't the SLM do it?" | Tested the SLM as the classifier (below). Added general phrasings (warning lights, trip readiness, overheating) to the prototypes; added a **trip summary** intent for "how was my driving this week" | 18 of 20 answered correctly by the word/embedding path alone |
| 2 | Silly follow-up questions | A statement ("It's so cold this morning") is context, not a question; "today/right now" no longer asks which statistic; a window with no data yet falls back to the normal period and says so | P2-8 and P1-8 now answered; P2-9 answers the temperature |
| 3 | Cut-off sentences; keep speed and accuracy balanced | Cap experiment (below): 90 tokens; replies that hit the cap are trimmed to the last full sentence; no full sentence means the verified text is shown | 0 cut-off sentences in the test set |
| 4 | Invented reasons | Cause check: "X because Y" must be explained by a cause the rulebook lists for the topic of X; unit-tested on both real failures and 5 legitimate rewrites | 0 of 23 legitimate rewrites rejected on the 96 questions |
| 5 | One whole answer, not split parts | Parts are merged into one paragraph, duplicates removed, one closing sentence for what cannot be answered; "why did that happen" reuses the causes just given | Numbered parts gone |
| 6 | "Not enough data" for out-of-scope | "That's outside what I can do..." for requests we cannot do; "I don't have <x> data" for car data we do not record | 11 snapshot answers changed, all intended |

## 3. Is the SLM a good intent classifier? (your question 1)
36 hand-written colloquial questions (a development set written by me, so a relative comparison only):

| Strategy | Correct | Answered | Wrong answers | Cost per uncertain question |
|---|---|---|---|---|
| Word + embedding classifier only | 27 | 29 | 3 | ~10 ms |
| + qwen2.5-1.5B as fallback (the shipped model) | 27 | 36 | **9** | ~2.4 s |
| + same, only if the embedding top-3 agrees | 28 | 32 | 5 | ~2.4 s |
| + qwen3-1.7B as fallback | 31 | 33 | 3 | ~2.6 s, and a second model in RAM |

Alone, the SLM's label accuracy was 25% (0.5B), 53% (1.5B), 17% (llama 1B), 72% (qwen3 1.7B). **Conclusion: with the model
we ship, using it to understand the question makes answers worse and slower.** The SLM stays the writer of the explanation;
the second opinion exists behind `VEHICLE_NLU=1` with the agreement gate, for a stronger model.
The word list is not a design flaw to remove: it is what keeps the first answer under 150 ms. Its weakness is coverage of
wording, which is what the independent question files measure.

### 3b. Update: the SLM as a *form-filling* reader (your proposal), tested fairly
Built `slm_parser.py`: the SLM reads the question and fills a small form (topic, sensor, statistic, period) whose every
field is an enumerated value enforced by the model server's JSON schema; our code validates it and turns it into the
same frame the matcher produces. 20 few-shot examples in the prompt. Model: qwen2.5-1.5B, 2 threads.

**A flaw in my first run of this test, found and fixed:** the prompt (about 1,030 tokens) was cut off by a 1,024-token
context limit, so the model never saw part of its instructions and scored 7 of 20. With a 2,048-token window the same
model scored as below, and the prompt is cached after the first call.

| Mode | 36 colloquial (dev) correct / wrong | 20 independent correct / wrong | Time per question |
|---|---|---|---|
| Matcher only (shipped default) | 30 / 3 (3 unclear) | 18 / 1 (1 unclear) | about 65 ms |
| SLM only when the matcher is unsure | 32 / 4 | 18 / 2 | about 50 ms typical, up to 4 s when asked |
| **SLM reads every question** | **33 / 3** | **18 / 2** | **about 4 s (this PC); first call 15 s** |

Reading it honestly:
- Done properly, the SLM is **as good as the matcher and slightly better on the dev set (33 vs 30)**; it is not worse,
  which corrects my earlier statement that it adds wrong answers (that was the untuned free-label setup).
- The difference is 3 questions out of 36: within noise. The independent set is tied at 18 of 20, and the examples in the
  prompt were written knowing the kinds of failures seen there, so it is not fully blind.
- It costs about 4 s per question on this PC with 2 threads, and more on an ARM board. That breaks the "common
  queries under 2 s" requirement if used on every question.
- Wrong answers did not go down (3 vs 3), so this does not make the system safer, only less likely to ask or abstain.

Decision: keep the matcher as the default; the SLM reader is available as `VEHICLE_NLU_MODE=fallback` (only when the
matcher is unsure) or `first`. Promote it only if a fresh question batch shows it clearly ahead, or after fine-tuning.

## 4. Token cap experiment (96 questions, 23 use the AI, qwen2.5:1.5b, 2 threads)
| Cap | Hit the cap | AI time p50 | AI time p95 | AI answers correct | Overall |
|---|---|---|---|---|---|
| 60 | 18 of 23 | 6.6 s | 9.0 s | 95.7% | 99% |
| **90** | 12 of 23 | 7.4 s | 8.3 s | **100%** | 100% |
| 120 | 5 of 23 | 7.7 s | 10.4 s | 100% | 100% |

90 chosen: accuracy of 120 for about 0.3 s less. The AI text arrives after the verified answer, so it is not on the
critical path.

## 5. Minor issues
| Issue | Outcome |
|---|---|
| H3 proactive alerts | Built (`proactive.py`): findings and events ranked by severity, one per rule per day, announced once. 5 tests |
| H4 units | Built (`units.py`): km/mi, km/h/mph, C/F, Wh/km vs Wh/mi; temperature differences scaled, absolute values shifted; per-question "in miles". 9 tests |
| H5 clock | "yesterday" tested just after and before midnight; live-clock option. Time zones not handled |
| #13 guard false positives | Fixed the year / "October 10" wording; an invented year or share is still rejected (tested) |
| T3b-5 per-car calibration | **Tested and not adopted**: on later windows of 4 real held-out cars, fleet coefficients had MAE 8.9, per-car fit 11.5, blended 9.8. Too few windows per car |
| Safety isolation demo | `isolation_demo.py`: 38 checks, incl. read-only boundary, no actuator imports, no network or process during 50 requests, and a vehicle-side writer that kept writing (worst write 20.6 ms) while the assistant ran and after it was killed |
| 30 imperative commands | all refused; 8 extra verbs (reset, clear, delete, update, disengage ...) added after the demo found them |

## 6. Whole-system memory and latency on this PC (2 threads)
> Superseded for hardware conclusions by the measurement on a real Raspberry Pi 5: see `PI_RESULTS_review.md`.
> The PC figures below remain a useful reference (the Pi 5 matched this PC at 2 threads).
> Default model is now qwen2.5 0.5B with all checks; the 0.5B is not used as a question reader (see `PI_RESULTS_review.md`, section 4b).

Same script that will run on the Raspberry Pi (`pi_benchmark.py`), 96 questions, 2 threads, qwen2.5:1.5b.

| Measure | No AI (deterministic only) | With the AI rewrite |
|---|---|---|
| Whole-system RAM, peak | about 0.70 GB | **about 1.65 GB** (assistant 625 MB + model 1,029 MB) |
| Fits in 2 GB? | yes | yes, **but only about 390 MB is left for the operating system** |
| Start-up to first answer | 16 s | 14 s |
| First (verified) answer, median | 76 ms | 64 ms |
| First answer, 95th percentile | 1.6 s | 1.0 s |
| First answers under 2 s | 97.9% | 99.0% |
| AI-rewritten answer, median / 95th percentile | n/a | 7.8 s / 8.9 s (15 of 96 questions) |
| Questions whose *final* text is under 2 s | 97.9% | 83.3% (the other 17% are the AI-rewritten ones) |

Reading it: the common questions are answered in well under a second; explanations take about 8 s to finish being
rewritten, but the verified text is already on screen. On a real 2-core ARM board the AI time will be larger, and
the 2 GB figure leaves little room: the options if the Pi shows trouble are the 0.5B model (about 0.4 GB) and a
smaller or quantised embedder (the assistant's 625 MB is mostly the embedding model and PyTorch).
Note: process RSS alone under-reported the model (78 MB), because the weights are memory-mapped; the figure above
uses the model server's own reported loaded size.

## 7. Honest limits
- The 18 of 20 is tuned; the blind number is 35% and needs a fresh question batch.
- The SLM-as-classifier test used a development set written by me.
- Per-car calibration: 4 cars, 7-21 windows each.
- Units: tire pressure not converted; English only; no voice.
- The isolation demo is process-level on a PC, not an OS-enforced partition.
- Memory and speed here are x86 PC numbers; the Raspberry Pi run (`PI_GUIDE.md`) is still to be done.
