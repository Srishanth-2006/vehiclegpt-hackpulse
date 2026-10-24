# Task 3 results: real-data validation (Vehicle Energy Dataset)

> Follow-up with fixes and held-out validation: `TASK3b_results.md`.

Run: 2026-10-13. Plan and pass marks (fixed before the data was opened): `TASK3_realdata_plan.md`.
Code: `pip2_build/ved_adapter.py`, `ved_real_test.py`, `tests_adapter.py`. Raw report: `pip2_build/results/ved_real_report.json`.

## Verdict: PARTLY SUPPORTED
| Verdict scale (from the plan) | Result |
|---|---|
| Supported: R1-R5 all pass | No |
| **Partly supported: R3-R4 pass, one or more of R1, R2, R5 fail** | **Yes** |
| Not supported: R3 or R4 fail | No |

In plain terms: on real vehicles the pipeline is **sound** (it ran everywhere, its lookups matched an independent calculation on all 840 checks,
it never invented a value for a missing sensor), and its **cold and heater range rules point the right way** on real EVs.
But the **highway rule is wrong in direction**, the rules **fire too often when nothing changed**, and for **plug-in hybrids the battery-only view misleads**.

## Data used
| | |
|---|---|
| Source | `github.com/gsoh/VED` (Apache-2.0): 4 files, 176 MB, 3.0 GB unpacked, 54 weekly CSVs |
| Vehicles | 27 EV/PHEV in the static file; 21 met the 20,000-reading minimum: **2 EVs (Nissan Leaf) and 19 PHEVs** |
| Period | Nov 2017 - Nov 2018, Ann Arbor, about 3.0 million readings |
| Signals present | speed, outside air temperature, A/C and heater power, HV battery current/voltage/SOC (coverage about 100% for the 21 vehicles) |
| Signals absent | battery temperature, tire pressure, 12 V, coolant, cell voltages, ADAS, DTC, logs (so those rules were not tested) |

Deviation from the plan: it assumed 3 EVs; only 2 had enough data. R1 was therefore judged on 2 of 2 EVs.

## Results against the pre-registered marks
| ID | Test | Pass mark | Result | Verdict |
|---|---|---|---|---|
| R1 | Colder = more Wh/km (EVs) | Negative in >= 2 of 3 EVs | 2 of 2 EVs negative: r = -0.64 and -0.59 | **Pass** |
| R2a | Cold rule: when it fires, efficiency got worse | >= 70% | EVs pooled 75% (9 of 12); heater rule 87% (13 of 15) | **Pass** (small n) |
| R2b | Efficiency worsened >= 10%: a range rule fired | >= 60% | EVs 82% (9 of 11); PHEVs 48% (42 of 88) | **Pass on EVs, fail on PHEVs** |
| R3 | Signal lookups equal direct calculation | 100% | 840 of 840 (40 questions x 21 vehicles) | **Pass** |
| R4 | Runs everywhere; absent sensors not invented | No crashes, no invented values | No errors; battery temperature reported as "no readings" on all 21 | **Pass** |
| R5 | Rules do not fire when efficiency is flat (< 3% change) | <= 30% | EVs 33% (1 of 3 windows, inconclusive); PHEVs 53% (10 of 19) | **Fail on PHEVs; inconclusive on EVs** |
| extra | Highway-share rule: when it fires, efficiency got worse | (no mark set) | EVs 22% (2 of 9); PHEVs 44% | **Wrong direction** |

## Analysis

### 1. The central physical assumption holds, but my synthetic data was off
| | Efficiency change per degree C colder |
|---|---|
| Real EVs (trip level, speed-controlled) | **+2.0 to +2.4% per C** (Leaf 455: 2.4%, Leaf 10: 2.1%) |
| Real PHEVs (battery only, diluted by engine use) | -0.2 to -1.95% per C for 12 of 13 vehicles (median 1.1%); one vehicle came out opposite (+0.4%) |
| Cold-penalty parameter in my generator | 0.9% per C |
| Total temperature-linked effect in my generator (cold + heater, about +27% over 7.6 C) | about 3.2% per C |

The direction is right, so the rulebook's logic is sound. But the generator's *total* effect was about 1.4 to 1.6 times the real one, and its split between "cold" and "heater" does not match a real EV, where the 2% includes heater use. The synthetic range-loss scenario therefore exaggerated the signal. Earlier accuracy figures were not wrong, but the scenario was easier than reality.

### 2. Which rules hold up
| Rule | Real-data evidence | Assessment |
|---|---|---|
| R_RANGE_COLD (ambient fell >= 4 C) | Precision 75% on EVs, 54% on PHEVs | Directionally right; moderate precision |
| R_RANGE_HVAC (heater/A-C power +30%) | 87% on EVs, 48% on PHEVs | Good on EVs |
| **R_RANGE_HIGHWAY (highway share +10 points)** | **22% on EVs**: more high-speed driving usually came with *lower* Wh/km | **Wrong direction; do not ship as is** |
| Coverage of real efficiency losses | 82% on EVs, 48% on PHEVs | Good on EVs; PHEV is a measurement problem |

The highway result is the most useful finding. In real EV data the cheapest driving is steady mid-speed driving; stop-and-go city driving with heater use is expensive per km. The rule encodes the textbook idea "high speed costs more" and applies it to a *share* of distance, which on real trips is dominated by the city/heater effect.

### 3. False alarms are the weakest point
When efficiency did not change (< 3%), rules still fired in 53% of PHEV windows and 1 of 3 EV windows. The thresholds (4 C, +30% heater, +10 points highway) were chosen by judgement, not calibrated. Real temperature and heater use fluctuate day to day, so the rules fire on normal variation. The EV sample is far too small (3 windows) to conclude anything.

### 4. Plug-in hybrids break the measurement
Battery-only Wh/km for a PHEV is not its consumption: vehicle 560 has a median of 21 Wh/km because the engine does most of the work, and its "efficiency" moved -23% (53 to 41 Wh/km) with no meaningful change in the car's behaviour. Precision and coverage fall sharply for PHEVs for this reason. For PHEVs the pipeline would need fuel-rate data (present in VED, unused here) or must label such vehicles as "battery energy only".

### 5. The pipeline is robust where it matters
| Check | Result |
|---|---|
| Lookups vs independent calculation | 840 / 840 |
| Absent sensors | Reported as "I have no battery temperature readings"; never invented |
| Natural-language spot check (2 vehicles, 8 questions each) | Correct and well-formed on every question |
| Runtime | 21 vehicles, 3.0 million rows, about 2.5 minutes |

## Problems found by this task
| # | Problem | Evidence | Action |
|---|---|---|---|
| T3-1 | Highway-share rule has the wrong direction on real EVs | 22% precision | Replace with a speed-bin or "stop-and-go time share" factor; re-test with a train/test split by vehicle |
| T3-2 | Thresholds uncalibrated; high false-alarm rate | 53% (PHEV), 1 of 3 (EV) | Calibrate on a subset of vehicles, evaluate on the rest |
| T3-3 | PHEV battery-only energy presented as consumption | Vehicle 560: 21 Wh/km median | Use fuel rate for PHEVs, or label as battery-only and suppress range-drop diagnoses |
| T3-4 | "0 ADAS events" and "0 fault codes" returned for vehicles with no ADAS or DTC data | Both vehicles in the spot check | Distinguish "no data source" from "zero events" |
| T3-5 | No plausibility filter on readings | Lowest battery charge "0.0 %" for vehicle 560 | Add range/glitch filters (SOC 0% mid-trip, impossible jumps) before aggregation |
| T3-6 | Synthetic generator exaggerates the temperature effect (about 1.5x) | Section 1 | Recalibrate the generator to 2 to 2.4% per C total, with the heater split from real A/C power |
| T3-7 | Only 2 EVs and one city/year; small windows | R2 EV windows = 40 | Treat as indicative; add more vehicles or datasets before claiming accuracy |
| T3-8 | Sign convention of battery current is undocumented | Adapter infers it from SOC; 1 of 21 vehicles came out opposite | Verify per vehicle; flag low-confidence cases |
| T3-9 | Rules for battery temperature, tires, 12 V, ADAS, DTC and sequences remain untested on real data | VED lacks those signals | Say so in the scope statement; need a dataset with those signals |

## Robustness bugs found and fixed while preparing and running this test
| Bug | Cause | Fix |
|---|---|---|
| Database path and "today" hard-coded | Written for the synthetic set | `VEHICLE_DB`, `VEHICLE_NOW` |
| Crash when a sensor column is entirely missing | Rules engine compared None | Numeric coercion; NaN means "no match" |
| Crash with empty log table | Keyword index on zero documents | Skipped when no logs |
| Crash formatting None values in range explanations and single-signal answers | Assumed every sensor exists | "No X readings" facts; per-factor guards |
| "What is my battery temperature?" answered with a definition | FAQ matching ignored "my" | Personal questions use the data path |
| Crash on all-NULL column inside a populated window | `COUNT(*)` vs `COUNT(col)` | Count and filter non-NULL values |
| Crash when the findings table was missing | Created only by the ingestion step | Created by the adapter; pipeline tolerates absence |
| Current sign detection failed its own self-test | Correlation of near-constant series | Compare signs of net current and net SOC change |

## Honest limits
- Two EVs, nineteen PHEVs, one city, one year. Effect sizes are indicative.
- No ground-truth diagnoses exist in VED; R2 measures consistency of rules with measured efficiency, not diagnostic accuracy.
- Pass marks were fixed in advance, but the highway-rule failure was not one of them (it was an additional measurement).
- The remaining rulebook (battery temperature, tire, 12 V, ADAS, DTC, sequence) was not exercised by real data.
- Real vehicle protocols (CAN, SOME/IP, VHAL, QNX) were not exercised: VED provides values, not bus traffic.

## Recommended next steps (by expected value)
1. T3-1 and T3-2: replace the highway factor and calibrate thresholds with a vehicle-level train/test split.
2. T3-4 and T3-5: distinguish "no data" from "zero events"; add plausibility filters. Both are small.
3. T3-3: handle PHEVs honestly (fuel rate or an explicit label).
4. T3-6: recalibrate the synthetic generator to real temperature sensitivity.
5. Obtain a dataset that contains battery temperature, tire and fault data to test the remaining rules.
