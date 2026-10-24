# PIP3 final test (2026-10-17): fine-tuned reader, one-message-one-query, 100 pasted questions, real public data

Code: `pip3_build/` (pip3.py, pip3_single.py, pip3_eval3.py, pip3_eval4.py, ft_reader.py, build_train.py, build_real_test.py, run_final.sh).
Raw rows: `pip3_build/results/set4_*.json`, `real_*.json`, `ev3_*.json`. Test files: `set4_100.json` (100 pasted questions, accepted answers written before any run), `real_test.json` (219 held-out items from public data).

## What was trained
Qwen2.5-0.5B-Instruct + LoRA on 1,977 synthetic rows (seeds + variants + model paraphrases), 2 epochs, 153 minutes on CPU, validation loss 0.0154.
Converted to GGUF 8-bit (531 MB) and run in Ollama. NO public data was used in training yet (it is only used as a test here).
On 81 held-out whole messages (before the router): 67 correct, 0 asked, 14 wrong.

## Results (correct / asked / confidently wrong)
| Test | PIP2 (old) | PIP3, no SLM | PIP3 + fine-tuned 0.5B (checked by another view) | same, reader trusted alone | PIP3 + Qwen 1.5B (checked) |
|---|---|---|---|---|---|
| 100 pasted questions | 61 / 18 / 21 | 58 / 29 / 13 | 72 / 6 / 22 | 73 / 0 / 27 | 71 / 7 / 22 |
| Real data, 219 items | 95 / 104 / 20 | 137 / 68 / 14 | 166 / 31 / 22 | 179 / 11 / 29 | 168 / 27 / 24 |
| - 150 non-car requests (MASSIVE test) | 60 / 82 / 8 | 106 / 37 / 7 | 122 / 15 / 13 | 122 / 11 / 17 | 121 / 15 / 14 |
| - 60 driver-assist complaints (NHTSA) | 31 / 22 / 7 | 24 / 30 / 6 | 36 / 16 / 8 | 49 / 0 / 11 | 39 / 12 / 9 |
| - 9 tire complaints (NHTSA, tiny n) | 4 / 0 / 5 | 7 / 1 / 1 | 8 / 0 / 1 | 8 / 0 / 1 | 8 / 0 / 1 |
| 20 pasted messages (pass / partial / fail) | 12 / 2 / 6 | 14 / 1 / 5 | 16 / 1 / 3 | 17 / 0 / 3 | 16 / 1 / 3 |
| 64 earlier questions | 41 / 20 / 3 | 45 / 16 / 3 | 51 / 5 / 8 | 52 / 0 / 12 | 53 / 6 / 5 |
| Follow-up turns (17) | 12 | 12 | 13 | 13 | 15 |

Timing (this PC, 2 threads): 84 ms median when the SLM is not called; the SLM was called for 30 of 100 questions, median 2.9 s per call.
Sets other than set4_100 and the real data were inspected while fixing, so they are optimistic.

## Remaining errors (100 questions, fine-tuned gated run)
- "battery" pulls the topic: Q-003, Q-008, Q-021 (cold), Q-076, Q-081 (battery percentage -> health), Q-088.
- Things the car has no data for are answered with a car topic instead of "no data": Q-010, Q-026, Q-028, Q-035, Q-044, Q-047, Q-048, Q-057, Q-073, Q-090.
- Navigation/music leaks: Q-091, Q-093, Q-095; 13 of 150 real non-car requests (traffic, weather, date) were routed to a car topic.

## Not done
Second training round with public data (MASSIVE/CLINC150 refusals, NHTSA symptom wording, a trained "no data" class); answer-text test; speech input; Pi timing; real drivers' questions.

## Round 2, run A (continued from v1; 2026-10-17)
Training: 1,830 rows (v1 replay 700 + no_data seeds + MASSIVE/CLINC150 train parts + NHTSA complaints not in the test), 127 steps, 92 min, monitoring loss 0.0037.
Test data kept out of training: set4_100, real_test (MASSIVE test partition, NHTSA hash%5==0), earlier sets. Themes that mirror set4 (service, idling, harsh driving, parking, charging advice) were deliberately not trained.

| Test (correct / asked / wrong) | PIP2 | v1 gated | v2a gated | v2a trusted |
|---|---|---|---|---|
| 100 pasted questions | 61 / 18 / 21 | 72 / 6 / 22 | 70 / 15 / 15 | 72 / 13 / 15 |
| Real data, 219 items | 95 / 104 / 20 | 166 / 31 / 22 | 185 / 14 / 20 | 196 / 1 / 22 |
| - 150 non-car requests | 60 / 82 / 8 | 122 / 15 / 13 | 136 / 2 / 12 | 136 / 1 / 13 |
| - 60 driver-assist complaints | 31 / 22 / 7 | 36 / 16 / 8 | 41 / 12 / 7 | 52 / 0 / 8 |
| - 9 tire complaints | 4 / 0 / 5 | 8 / 0 / 1 | 8 / 0 / 1 | 8 / 0 / 1 |
| 20 pasted messages (pass/partial/fail) | 12/2/6 | 16/1/3 | 16/1/3 | - |
| 64 earlier questions | 41 / 20 / 3 | 51 / 5 / 8 | 51 / 5 / 8 | - |
| Follow-up turns (17) | 12 | 13 | 13 | - |

New 'no_data' class: of 27 questions whose accepted answers include no_data, 4 were routed to no_data (themes were not trained).
The real-data gains on non-car requests are partly in-distribution (MASSIVE/NHTSA/CLINC seen in training, different partitions).
Run B stopped at step 35 (last checkpoint step 20), probably out of memory while A was converted and tested; resumed afterwards.

## Round 2, run B (from the base model, all new data; 2026-10-17)
Training: 2,944 rows, 210 steps (about 1.14 epochs), monitoring loss 0.0128 (A: 0.0037; different mixes, not a quality ranking).
Stopped once at step 35 (probably memory), resumed from the step-20 checkpoint. Same tests as run A.

| Test (correct / asked / wrong) | PIP2 | v1 | v2a (from v1) | v2b (from base) | v2a trusted | v2b trusted |
|---|---|---|---|---|---|---|
| 100 pasted questions | 61 / 18 / 21 | 72 / 6 / 22 | 70 / 15 / 15 | 73 / 10 / 17 | 72 / 13 / 15 | 74 / 9 / 17 |
| Real data, 219 items | 95 / 104 / 20 | 166 / 31 / 22 | 185 / 14 / 20 | 188 / 15 / 16 | 196 / 1 / 22 | 199 / 2 / 18 |
| - 150 non-car requests | 60 / 82 / 8 | 122 / 15 / 13 | 136 / 2 / 12 | 140 / 1 / 9 | 136 / 1 / 13 | 140 / 0 / 10 |
| - 60 driver-assist complaints | 31 / 22 / 7 | 36 / 16 / 8 | 41 / 12 / 7 | 40 / 14 / 6 | 52 / 0 / 8 | 51 / 2 / 7 |
| 20 pasted messages (pass/partial/fail) | 12/2/6 | 16/1/3 | 16/1/3 | 16/1/3 | - | - |
| 64 earlier questions | 41 / 20 / 3 | 51 / 5 / 8 | 51 / 5 / 8 | 52 / 4 / 8 | - | - |
| Follow-up turns (17) | 12 | 13 | 13 | 13 | - | - |
| no_data class: routed to no_data / eligible | - | - | 4 / 27 | 3 / 27 | - | - |

Reading: A and B differ by 1-4 items on 100 questions, inside noise. Both cut confident wrong answers on the clean 100 questions from 21-22 to 15-17.
Neither generalises 'no_data' to themes that were not trained. SLM was called for 30 of 100 questions, median 2.8 s per call on this PC.

## Domain gate + battery cue check (owner's design, 2026-10-18; no retraining)
Code: `pip3_build/pip3_guard.py`, switches `--gate --cues` in `pip3_eval4.py`.
- Domain gate: a message with no vehicle word (lexicon domain words plus a vehicle vocabulary) is answered "not about this car" without calling the reader; a 1-3 word message gets a clarifying question.
- Battery cues: a battery topic (charge level, health, temperature, range/energy, 12 V) must be confirmed by cue words of that topic. Cues for another topic switch it; no or conflicting cues ask which battery question is meant.

| Test (correct / asked / wrong) | v2b before | v2b + gate + cues | no SLM before | no SLM + gate + cues |
|---|---|---|---|---|
| 100 pasted questions | 73 / 10 / 17 | 79 / 9 / 12 | 58 / 29 / 13 | 64 / 27 / 9 |
| Real data, 219 items | 188 / 15 / 16 | 189 / 20 / 10 | 137 / 68 / 14 | 170 / 39 / 10 |
| - 150 non-car requests | 140 / 1 / 9 | 142 / 7 / 1 | 106 / 37 / 7 | 139 / 10 / 1 |

Caveats: the vehicle vocabulary and cue lists were written after seeing the failures on these sets (generic automotive words, not question text, but the gains on the 100 questions are optimistic). Some remaining 'wrong' items are arguably acceptable (idling -> out_of_scope where my accepted answer says no_data).
Battery cue acted on Q-003, Q-008 (now asks), Q-021, Q-076, Q-081. Still wrong: Q-026, Q-028, Q-035, Q-044, Q-047, Q-057, Q-059, Q-073, Q-078, Q-085, Q-086, Q-093.

## Fixes of 2026-10-18 (issues 1-7, 9; no retraining)
Code (all in pip3_build/): pip3_guard.py (domain gate, battery cues, no-data list, navigation/shop rule, plain value rules), pip3_answer.py
(Yes/No-first headline, plain wording, "stored data" time note, stricter AI-rewrite filter), pip3_dialog.py (follow-ups), test_ai_rewrite.py,
tests_pip3.py, run_dialog_test.py. Switches in the evaluator: --gate --cues --rules.
Written before any run: set5_40.json (40 fresh questions) and dialog_test.json (10 dialogues, 25 turns).

| Test (correct / asked / wrong), run-B reader | before the new rules | with gate + cues + rules |
|---|---|---|
| set5_40 (fresh, not seen by the rules) | 32 / 4 / 4 | 36 / 3 / 1 |
| 100 pasted questions | 79 / 9 / 12 (gate + cues only) | 89 / 5 / 6 |
| Real data, 219 items | 189 / 20 / 10 (gate + cues only) | 188 / 20 / 11 |
| - 150 non-car requests | 142 / 7 / 1 | 141 / 7 / 2 |
| Follow-up dialogues (25 turns), plain PIP2 -> wrapper | 19 | 23 (the 2 misses: one is correct in substance, labelled signal_lookup instead of battery_temp) |

- No-data list (medium): service, maintenance, warranty, idling, parking sensors, charging stops/time/cost, brake wear, tread, harsh driving, cabin temperature, fuel, GPS, door/seat state. Applied only to short messages and only when nothing the log records is named.
- Navigation/shops/calls/media rule applied to the whole message or to a clause lifted out as a note; weather and traffic are left to the domain gate.
- Value rules (short messages only): "average/highest/lowest/current + one sensor" -> signal_lookup; "how many km did I drive ..." -> trip_summary.
- Multiple-choice options now end with "no data" and "not about the car".
- Answer wording: 9/9 unit checks pass; on the 100 questions the layer changed 18 answers, only by a headline, the time note or the two jargon phrases.
- Mistakes made on the way (fixed): a first version of the rules hurt the real complaints (words like "tread", "weather", "max speed" in long texts), so the no-data and value rules are limited to short messages and the weather/traffic alternatives were removed; two files had regex word boundaries corrupted by my editing tool (found by a test, repaired).

### AI rewrite (issue 9), qwen2.5:0.5b, 26 explanation questions
- 21 rewrites passed PIP2's checks, 5 were rejected; 21 needed a verified sentence appended; median 42 words against 82 for the verified text; 2.7 s each.
- Problems found that PIP2's checks let through: 4 rewrites open with an unsupported "Yes, ..." ("Yes, the battery is draining even when you're not using the car", "Yes, the car has a cooling system fault" for an outstanding-warnings question), 1 gives advice ("you should warm up the car"), 1 misstates a unit (181 Wh/km called "per 100 kilometers").
- New filter (pip3_answer.rewrite_ok) refuses those 6 of 21 and keeps the verified text. The remaining 15 still contain explanations in the model's own words (for example causes stated as "the battery is cold"), which no word check can fully verify.
- Recommendation: keep the AI rewrite OFF by default; the verified text is the answer.

## Set 6: AI-written personas stress test (2026-10-18) and the first end-to-end run
Files: pip3_build/set6_build.py -> set6_standalone.json (90 questions, 10 personas x 9) + set6_chains.json (10 three-turn follow-up chains).
The pasted text states the questions are synthetic. Accepted answers were written before any run. It is a stress test, not human data.

| Set 6 (correct / asked / wrong), run-B reader | PIP2 | PIP3 first run | after vocabulary + no-data fixes |
|---|---|---|---|
| 90 standalone questions | 55 / 19 / 16 | 61 / 11 / 18 | **71 / 11 / 8** |
| 30 chain turns (plain PIP2 converse / follow-up wrapper) | 17 | 17 | 17 |

- First run found a real weakness: the domain gate refused normal engineer/fleet phrasing (logs, distance travelled, SOC, readings, error messages) in 9 of the 18 wrong answers.
  Fix: added those words to the vehicle vocabulary (distance, travel, soc, drives, logs, readings, error, abnormal), charging-cost and "which driver" to the no-data list, and a road-type cue for compare_city_hwy.
  The other sets did not change (set4 89/5/6, set5 36/3/1, real data 188/20/11), so no regression. The vocabulary was widened after seeing this set, so the 71 is optimistic.
- The chains stay at 17 of 30 because the follow-up wrapper uses PIP2's own routing, not the PIP3 front end (first turns such as "how much battery charge is left now" or "when was the last recorded software update" come back unknown). Wiring the wrapper to the PIP3 front end is open.

### End to end (new pip3_app.py: front end -> PIP2 verified answer -> presentation layer)
Until now PIP3 was only scored on the topic it picked. Two bugs in my own wiring were found and fixed: PIP2's answer() switches the reader off after the first call, and reading requests need PIP2's own statistic words (latest / average / highest / lowest).
| File | topic right | of the in-scope questions routed right, a real answer delivered |
|---|---|---|
| set4 (100) | 89 | 64 of 64 |
| set5 (40) | 36 | 22 of 22 |
| set6 standalone (90) | 71 | 59 of 59 |
"Delivered" means the text is not "not enough data" or a clarifying question; it does not check that the numbers answer the question exactly. Sample answers checked by eye: battery percentage, highest speed this week, tire "No. ... below the recommended level", refusal for navigation, "I don't have that data" for servicing, two-sensor list.

## Add-only updates of the knowledge files (2026-10-18)
Rule (owner): an update must never replace or damage what already works.
- `pip3_build/lexicon_update.py` (+ `lexicon_regress_worker.py`, `tests_lexicon_update.py`, 18 checks, all passed on a COPY of lexicon.yaml):
  add-only text edit (comments/layout kept; old and new parsed files compared, any removal or change refuses the update); duplicates skipped;
  a phrase owned by another concept, or containing one, is rejected; one-word phrases rejected; regression gate runs set4, set5, set6 and 150 everyday
  requests plus the 144 deterministic answers under the old and the new lexicon and refuses the update if any previously-right question changes;
  previous file saved in lexicon_versions/, every attempt logged, rollback restores the exact old bytes.
  Demonstrated: a harmful but statically valid phrase ("last week" as a no-data phrase) was refused by the gate; a good phrase ("mileage per charge" for range) was applied and rolled back.
- `ingest_build/append_ingest.py` (+ `test_append.py`, 10 checks, all passed): see INGESTION_design.md.
- Already existed: signed, versioned rulebook updates with rollback (`pip2_build/rulebook_update.py`).
- Reader weights: v1, v2a and v2b are separate folders (v1 read-only); a new model is a new folder and is promoted only after the test sets.
- Not covered yet: the word lists in pip3_guard.py are code, not a data file; the learning log of unsure questions is not built.

---

## Raspberry Pi 5 test of PIP3 (2026-10-19)

Added later; nothing above was changed. Raw data: `pi3_test_results_2026-10-19_full.zip`. Method and lessons: `PROJECT_RECORD.md` sections 5 and 7.

Setup: Pi 5 (8 GB), Raspberry Pi OS 64-bit, Python 3.13.5, Ollama 0.40.6, reader `vehicle-reader-v2b` (8-bit, 531 MB); assistant pinned to cores 0 and 1 with a 2 GB memory cap; 300 questions per case (set4, set5, set6 standalone and real-test mix); no throttling, 68.6 C at the end.

| | Without reader | With reader |
|---|---|---|
| Correct / asked / wrong | 214 / 69 / 17 | 257 / 24 / 19 |
| Median, p95, slowest | 0.39 s, 0.68 s, 1.6 s | 0.46 s, 1.99 s, 2.5 s |
| Under 2 s | 100% | 95% |

- Without the reader's help the common path is fast: 235 questions, median 0.38 s, all under 2 s. The 65 questions that used the reader had a median of 1.8 s; 77% were under 2 s.
- The reader turned 43 "asked" into correct and 2 "asked" into wrong ("list all messages around the cooling event", "Will driving through heavy rain affect any of your systems?"). The other 17 wrong answers are identical in both cases (cause questions, long off-topic text, "average" answered with a different calculation).
- Short questions (12 words or fewer, 227): 97% under 2 s; 194 of the 208 answered (not asked) were correct.
- Memory: assistant 617 MB + reader in Ollama 703 MB = about 1.33 GB at peak; whole machine in use 1.70 GB at peak (the OS included). Startup 11 s; reader load 2.6 s.
- CAN on vcan0: 1000 of 1000 frames decoded (about 516 frames/s). Wording/unit checks: all passed.
- Measurement fix: the first quick run recorded 0 MB for the reader because Ollama lists the model as `vehicle-reader-v2b:latest`. Fixed in `pi3_run.py`; the figures above are from the fixed version.
- Limits: the Pi 5 (Cortex-A76) is roughly 2-3 times faster than the Cortex-A5x class named in the brief, so the reader path would be slower on the target; the questions are our own sets, not real drivers'.
