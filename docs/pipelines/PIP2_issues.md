# PIP2 issues list (as discussed) with current status

Source: the problem list given on 2026-10-12/13, plus items found later. Status legend:
**Task 1** = speed work, **Task 2** = understanding work, **Task 3** = real-data test, **Open** = not addressed.
Detailed results: `TASK1_speed_results.md`, `TASK2_understanding_results.md`, `TASK3_realdata_results.md`.

## A. Speed
| # | Issue | Status |
|---|---|---|
| 1 | AI answer is slow (4-17 s on 2 threads; target 2 s for common queries) | Task 1: verified answer first (60 ms median); AI wording still ~6 s |
| 2 | Real hardware untested (A53/A55 board) | Partly: measured on a Raspberry Pi 5 (Cortex-A76, 2 cores pinned, 8 GB): common answers 86 ms p50 / 154 ms p95, 100% under 2 s; AI answer 1.9 s (0.5B) / 8.2 s (1.5B). A76 is faster than the brief's A5x, so a best case; A55 figures are estimates (`PI_RESULTS_review.md`) |
| 3 | Parallel retrieval gives almost no gain (1.04x) | Measured; retrieval is not the bottleneck |

## B. Understanding the question
| # | Issue | Status |
|---|---|---|
| 4 | Matches nearest example; does not truly reason | Task 2: lexicon + intent source tracking; still example-based |
| 5 | Only ~11 fixed topics | Task 2: general signal lookup over 14 signals |
| 6 | One topic per question | Task 2: basic multi-part splitting |
| 7 | No conversation memory | Task 2: `converse()` follow-ups |
| 8 | Unusual wording falls under threshold and is refused | Task 2: clarification instead of refusal |
| 9 | Thresholds tuned on author-written questions | Confirmed by the independent run: 7 of 20 PASS, 6 PARTIAL, 7 FAIL on first run (`INDEPENDENT_first_run_results.md`). Fixes pending |

## C. Answer quality
| # | Issue | Status |
|---|---|---|
| 10 | Cause attribution is correlation only, no per-factor contribution | Partly fixed: calibrated rough split now leads the range answer and states the unexplained share (Issue 4, `ISSUE4_answer_quality_results.md`); only temperature and heater are modelled |
| 11 | Answers are template text, can be long | Partly: multi-part questions give one merged answer with duplicates removed; single answers are still long (UI/phrasing) |
| 12 | Guard is word-based; wrong cause that reuses supplied words passes | Mostly fixed: causes/units/dates checked, and a completeness + fault-code check now catches omissions (Issue 4). Check lists are hand-written: new rules need entries |
| 13 | Guard can replace good answers (safe but plainer) | Partly: date wording false positives fixed (a context year / 'October 10' may be said; invented years and shares still caught). On the 96 questions the remaining rejections were correct |
| 14 | English only | Open |

## D. Data
| # | Issue | Status |
|---|---|---|
| 15 | All data synthetic; rules detect what the generator planted (circular) | **Task 3 done for range rules**: cold/heater directionally right on real EVs; highway rule wrong; other rules untested |
| 16 | CAN, SOME/IP, VHAL, QNX simulated only | Open (scope statement) |
| 17 | Rule thresholds marked "assumption" are not OEM limits | **Task 3**: range-factor thresholds uncalibrated (53% false alarms on PHEVs); see T3-2 |
| 18 | Retention only 4 weeks of generated data | **Task 3**: ran on about 1 year of real trips (3.0 M rows, 21 vehicles) without issue |

## E. The model (SLM)
| # | Issue | Status |
|---|---|---|
| 19 | SLM invents details (24-29% replaced by guard) | Task 1: 5% after compact prompt |
| 20 | One model prefixed correct answers with a false "not enough data" | Open (model-specific) |
| 21 | Small errors: wrong counts, invented timestamps | Guard catches numbers/dates |
| 22 | Top three models tied on accuracy | Open (needs larger independent test) |
| 23 | Memory measured loosely (Ollama size, not whole-system RSS) | Measured whole-system on the Pi: 0.5B 1,199 MB, 1.5B 1,866 MB (assistant ~614 MB + model server's loaded size). Adding the OS (~485 MiB): 0.5B ~1.7 GB fits 2 GB, 1.5B ~2.35 GB does not |
| 24 | Qwen3 needs thinking disabled | Handled in harness |
| 25 | No fine-tuning | Decision: not needed so far |
| 26 | Embedding model not compared with alternatives | Open |

## F. Testing
| # | Issue | Status |
|---|---|---|
| 27 | Author wrote all questions | Open (independent file pending); Task 3 adds real data |
| 28 | Small samples, one run each | Open |
| 29 | Only first-run numbers are fair; tuned sets read 100% | Documented in all result files |
| 30 | No real users, other languages or voice | Open |

## G. Gaps against the case study document
| Requirement | Status |
|---|---|
| Under 2 s for common queries | Met by the verified-first path (laptop) |
| ~2 GB RAM, ~2 ARM A5X cores | Likely on memory; unproven on the board |
| Camera feeds | Not handled |
| Real protocols (CAN-FD, SOME/IP, VHAL, QNX) | Simulated only |
| Safety isolation | Argued by design, not demonstrated |
| Scalability to HPC | Claimed, not measured |

## H. Items found later
| # | Issue | Status |
|---|---|---|
| H1 | Prompt injection via retrieved log text | Fixed for event/log text (sanitised before it becomes a fact; 8 of 24 verified answers leaked the injected claim before, 0 after). Rulebook text is validated at update. Other text sources (voice, OTA notes) not covered |
| H2 | No voice input | Open (design: speech-to-text in front of `converse`; not built) |
| H3 | Reactive only (no proactive alerts) | Fixed (`proactive.py`, deterministic, ranked, announced once; unit-converted) |
| H4 | Units and locale (km/miles, C/F) | Fixed for distance, speed, temperature, efficiency (`units.py`; difference vs absolute temperatures handled; per-question 'in miles'). Tire pressure stays PSI; language is English only |
| H5 | Vehicle clock and time zone for "yesterday" | Partly: 'yesterday' tested either side of midnight; live clock option (VEHICLE_LIVE=1). Time zones and daylight-saving changes not handled |
| H6 | Stored driver data not encrypted; no retention or deletion control | Partly: AES-256-GCM at rest (`secure_store.py`); key custody and retention/deletion still open |
| H7 | Missing or stuck sensor data not flagged | Fixed for stuck sensors and unlogged-distance gaps, with a caveat in the answer (`datatrust.py`); slow sensors only, and gaps need an odometer |
| H8 | No safe way to update rulebook on a deployed car | Fixed on one device: signed, validated, staged, atomic, rollback (`rulebook_update.py`). Fleet rollout and transport not built |
| H9 | Single vehicle only (fleet in the document's value section) | Open |
| H10 | AI rewrite can drop information (T1-1), guard misses omissions (T1-2) | Fixed on the 96-question set (3 worse-than-verified -> 0 after tuning); needs an unseen set to confirm |
| H11 | Wrong facts on unusual wording (~9% first run) (T2-2) | Reduced: independent first run 7 of 20 PASS; after fixes 18 of 20 PASS, 2 PARTIAL, 0 FAIL (tuned on the same questions, so not blind). Cause check rejects invented causes (unit-tested) |
| H12 | Several robustness bugs on foreign data (fixed before Task 3: absent sensors, empty logs, fixed DB/date, FAQ misrouting of "my ...") | Fixed |
| H13 | SLM double-checks or replaces the matcher (verify / first modes) | Measured on Pi 5: verify keeps the first answer at 70-102 ms and adds the check ~3.2-3.9 s later (1 false alarm in 17 checks); SLM-reads-every-question puts the first answer at ~3.3 s (15% under 2 s). Both off by default. The 0.5B is not a usable reader (26/36 and 13/20 correct as first reader vs 33/36 and 18/20 for the 1.5B): reader modes are refused for models under 1B |
| H14 | AI rewrite said "cooling is working properly" while the data showed a fault (0.5B, found in the Pi review) | Fixed: reassurance check + fact groups for sequence answers; 0.5B final AI answers 80% -> 93% (n = 15, tuned). Event-order check added: a rewrite placing the warning before its cause is replaced by the verified text (caught the observed failure, no false rejections) |
| H15 | Setup package never downloaded the embedding model (offline mode forced) | Fixed in `setup_on_pi.sh` and `run_pi_tests.sh` preflight; found by the Pi run, missed by a same-machine clean-folder test |
| H16 | First reader call after a model load takes about 30 s (verify and "SLM reads" modes), found in the 2026-10-16 Pi re-run | Open, opt-in modes only: send one dummy reader request at start-up so the example prompt is loaded before the first user question. The default path makes no reader call |
| H17 | The AI-written explanation of the flagship questions takes 3-8 s (0.5B) and 4-11 s (1.5B) on a Pi 5 | By design: the verified answer is shown at about 0.1 s and the AI text follows. Must be described that way in the submission; on A55-class cores expect 2-3x longer (estimate) |

## I. Items found by Task 3 (real data)
| # | Issue | Status |
|---|---|---|
| T3-1 | Highway-share rule has the wrong direction on real EVs (22% precision) | **Fixed (Task 3b)**: rule removed; stop-and-go and high-speed factors not significant |
| T3-2 | Range-rule thresholds uncalibrated; high false-alarm rate | **Partly fixed (3b)**: calibrated; false alarms 22% on held-out, heater precision 53% and coverage 41% below marks |
| T3-3 | PHEV battery-only energy presented as consumption | **Fixed (3b)**: electric-only trips, scope stated |
| T3-4 | "0 ADAS events" / "0 fault codes" reported when no such data source exists | **Fixed (3b)** |
| T3-5 | No plausibility filter on readings (e.g. SOC 0%) | **Fixed (3b)**: ingestion filter, counts in meta |
| T3-6 | Synthetic generator exaggerates temperature sensitivity (about 1.5x) | **Fixed (3b)**: -2.7%/C vs real -2.3%/C |
| T3-7 | Only 2 EVs, one city and year | Open |
| T3-8 | Battery-current sign convention inferred, 1 of 21 vehicles opposite | **Fixed (3b)**: trip-level confidence stored |
| T3-9 | Battery temperature, tire, 12 V, ADAS, DTC, sequence rules untested on real data | Open |

## J. Items found by Task 3b
| # | Issue | Status |
|---|---|---|
| T3b-1 | Temperature and heater explain only about 31% of real change; coverage 41% | Open |
| T3b-2 | Threshold rules generalise worse than the continuous estimate | Open |
| T3b-3 | Held-out sample small (4 cars) | Open |
| T3b-4 | PHEV electric-only selection may bias temperature effect | Open |
| T3b-5 | One coefficient set applied to every car | Evaluated, not adopted: on later windows of 4 held-out real cars the per-car fit was worse (MAE own 11.5, blended 9.8, fleet 8.9). Too few windows per car |
| T3b-6 | "No data" depends on declared event feeds | Open (real deployment must declare feeds) |
| T3b-7 | SOC 0 treated as "not reported" (may be legitimate in PHEVs) | Open |
| T3b-8 | Stuck-sensor cars only caught indirectly | Partly: stuck detection added (0 false flags on 21 real cars; VED has few sensors to test it on) |


## K. Items found and handled in PIP3 (2026-10-16 to 2026-10-18)
| # | Issue | Status |
|---|---|---|
| K1 | The word "battery" alone picked the wrong battery topic (charge, health, temperature, range, 12 V) | Fixed on tests: a battery topic must be confirmed by cue words, otherwise the driver is asked (pip3_guard.py) |
| K2 | Everyday requests (route, date, weather, music) answered with a car topic | Fixed on tests: domain gate for messages without a vehicle word, navigation/shop rule; 2 of 150 real everyday requests still leak |
| K3 | Things the log does not record answered with a car topic | Partly: medium-length no-data word list; the trained "no data" class did not generalise to unseen themes |
| K4 | Multiple-choice options missed the right topic | Reduced: options now include "no data" and "not about the car"; still a guess for the topics |
| K5 | Answers did not start with Yes/No and used jargon | Fixed (pip3_answer.py, 9 unit checks) |
| K6 | Answers about "now" did not say the data is stored | Fixed (time of the newest reading added) |
| K7 | Follow-ups: day before, a new fault code, "when was the last one" | Mostly fixed: 23 of 25 test turns (plain PIP2: 19); window moves tested |
| K8 | AI rewrite let unsupported "Yes" claims, advice and a unit error through | Stricter filter added; recommendation: AI rewrite off by default |
| K9 | No data collection from CAN / HAL / SOME/IP / UDS / logs | Built and round-trip tested on simulated traffic (ingest_build/); not tested on a real car or on the Pi |
| K10 | Open: PIP3 not measured on the Raspberry Pi; no real drivers' questions; speech input untested; recipe cache never fired; the fine-tuned reader is tied to this car's sensor list; the deck is blank | Open |
