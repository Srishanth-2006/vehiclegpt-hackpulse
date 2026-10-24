# Task 3b results: fixes for the real-data findings

Run: 2026-10-14. Plan and pass marks (written before any calibration or held-out run): `TASK3b_plan.md`.
Code: `pip2_build/ved_adapter.py` (v2), `ved_calibrate.py`, `ved_heldout_eval.py`, `tests_adapter.py`, `run_all_checks.py`.
Raw outputs: `pip2_build/results/ved_calibration.json`, `ved_heldout_report.json`, `ved_split.json`.

## Verdict: PARTLY FIXED
| Verdict scale (from the plan) | Result |
|---|---|
| Fixed: H1, H2, H3, H5 pass on held-out vehicles and H4, H6, H7 pass | No |
| **Partly fixed: correctness fixes (H4, H6, H7) pass, one or more of H1, H2, H3, H5 fail on held-out** | **Yes** |
| Not fixed: H6 or H7 fail | No |

Plain words: the data-handling and honesty problems are fixed and verified, the wrong rule is gone, the false-alarm
rate is now acceptable, and the contribution model generalises. But the **threshold rules explain too little** of the real
efficiency changes on unseen cars, and the heater rule's precision is below the mark.

## What was fixed
| ID | Problem | Fix | Verified by |
|---|---|---|---|
| T3-1 | Highway-share rule had the wrong direction | Stop-and-go and high-speed factors tested on calibration cars: not significant (t = 1.8 and 1.3). Rule removed, nothing replaces it | Calibration model; H4 |
| T3-2 | Thresholds uncalibrated, many false alarms | Cold >= 6 C, heater/A-C >= 0.2 kW, chosen on calibration cars only | Held-out false alarms 22% (was 53% on PHEVs) |
| T3-3 | PHEV battery-only energy shown as consumption | Efficiency computed over electric-only trips; answers state "Measured on electric-only trips" | `tests_adapter.py`; real data: engine use flagged in 100 of 389 trips for car 371, 253 of 369 for car 388, all 382 for car 560 |
| T3-4 | "0 events" when no data source exists | "I have no driver-assist (ADAS) event data for this vehicle." | `tests_adapter.py` |
| T3-5 | No plausibility filter | Ingestion filter, counts stored in `meta` (tested with a 400 km/h speed and SOC 0%) | `tests_adapter.py`; on real data only "SOC reported as 0" triggered materially (421,427 readings on car 560, 93,209 on car 388); speeds, currents and voltages were clean |
| T3-6 | Generator exaggerated temperature sensitivity | Recalibrated: -2.7% per C (real EV: -2.3%), was about -3.3% | Regenerated data, all suites pass |
| T3-8 | Current sign only inferred | Trip-level agreement stored; 20 of 21 cars "high", the one "low" car has no usable battery data | Adapter rebuild |

## Calibration (calibration cars only: 455, 11, 371, 457, 537, 550, 569; 229 windows)
| Factor | Effect on Wh/km | t | Kept? |
|---|---|---|---|
| Outside temperature fall (per C) | +0.74 points | +4.5 | Yes |
| Heater/A-C power rise (per kW) | +12.5 points | +7.6 | Yes |
| Share of time below 20 km/h | +19.7 points per 1.0 | +1.8 | No (t < 2) |
| Share of distance above 90 km/h | +9.9 points per 1.0 | +1.3 | No (t < 2) |

Model R-squared 0.31: temperature and heater explain about a third of real window-to-window variation.

**Amendment A1** (decided after seeing calibration results and before opening held-out cars): the plan chose thresholds
by precision only. That gave 36% false alarms on the calibration set, so I added the plan's own false-alarm (<= 30%) and
coverage (>= 60%) limits to the threshold search. Result: cold >= 6 C and heater >= 0.2 kW (calibration precision 76% and 81%,
false alarms 21%, coverage 61%).

## Held-out results (frozen rules, single run; 4 cars, 100 windows)
| ID | Test | Mark | Result | Verdict |
|---|---|---|---|---|
| H1 | Cold rule precision | >= 70% | 67% (6 of 9; interval 35-88%); fewer than 10 firings | Inconclusive |
| H1 | Heater rule precision | >= 70% | **53% (8 of 15; interval 30-75%)** | **Fail** |
| H2 | Coverage of real worsenings >= 10% | >= 60% | **41% (9 of 22; interval 23-61%)**; EV 75% (6 of 8), PHEV 21% (3 of 14) | **Fail** |
| H3 | False alarms on flat windows | <= 30% | 22% (5 of 23; interval 10-42%) | **Pass** |
| H4 | Old highway rule gone | removed or replaced | Removed | **Pass** |
| H5 | Predicted vs actual change, correlation | >= 0.4 | **0.58** pooled (EV 0.67, PHEV 0.47) | **Pass** |
| H6 | No data, plausibility, PHEV scope | tests pass | 11 of 11 | **Pass** |
| H7 | Regression | suites pass | All suites 100%; snapshot differences all intended | **Pass** |

### Per vehicle
| Car | Type | Windows | Cold fired (precision) | Heater fired (precision) | Coverage | False alarms | Correlation |
|---|---|---|---|---|---|---|---|
| 10 | EV | 32 | 3 (67%) | 6 (67%) | 6 / 8 | 1 / 5 | 0.67 |
| 388 | PHEV | 21 | 2 (100%) | 2 (0%) | 1 / 6 | 0 / 5 | 0.78 |
| 492 | PHEV | 12 | 1 (100%) | 6 (50%) | 1 / 2 | 2 / 4 | 0.65 |
| 561 | PHEV | 35 | 3 (33%) | 1 (100%) | 1 / 6 | 2 / 9 | 0.29 |

### Calibration vs held-out (generalisation gap)
| | Calibration cars | Held-out cars |
|---|---|---|
| Cold rule precision | 76% | 67% |
| Heater rule precision | 81% | **53%** |
| Coverage | 61% | **41%** |
| False alarms | 21% | 22% |
| Prediction correlation | 0.55 | 0.58 |

The two rule-based marks fell by 10-30 points on unseen cars; the continuous model did not. That is the usual gap between
tuning on 7 cars and meeting 4 new ones, plus the fact that PHEV electric-only windows are noisy.

## Exploratory (post-hoc on held-out; NOT a pass mark, not used for any decision)
"Fire when the calibrated model predicts a worsening of at least X points":
| X | Held-out: firings | Precision | Coverage | False alarms | Calibration: precision / coverage |
|---|---|---|---|---|---|
| 3 | 21 | 57% | 27% | 26% | 77% / 57% |
| 5 | 10 | **80%** | 27% | 4% | 83% / 51% |
| 8 | 7 | 71% | 18% | 0% | 80% / 33% |
| 10 | 5 | 80% | 14% | 0% | 95% / 31% |

Mean absolute error of the model on held-out windows: 8.9 points (spread of actual change: 14.1 points).
Reading: a model-based trigger is cleaner (precision about 80% at X = 5, false alarms near 0) but still covers only about a
quarter of real worsenings. Temperature and heater alone cannot explain most real efficiency losses.

## Analysis
1. **The correctness work is solid.** The pipeline now says "no data" instead of "0 events", filters impossible readings, labels PHEV efficiency as electric-only, and no longer ships a rule that was wrong on real EVs.
2. **The rules are honest but weak explainers.** Two factors account for about a third of window-to-window change. The rest (trip length, traffic, route, wind, payload, driver) is not in the data we have. A 60% coverage mark is probably unreachable with temperature and heater alone.
3. **Threshold rules generalise worse than the model.** Precision dropped from 81% to 53% for the heater rule, while the model's correlation stayed at 0.55-0.58. A narrated "rough split" built on the model is more trustworthy than a binary rule.
4. **PHEVs are a weaker test than EVs.** Electric-only trips are a selected subset (cold starts use the engine more), and electric coverage was 21% on held-out PHEVs against 75% on the held-out EV.
5. **The synthetic data is now more realistic.** Sensitivity -2.7%/C vs real -2.3%/C. The earlier synthetic scenario (+27% over 7.6 C) is now +16%.

## Problems found
| # | Problem | Evidence | Next step |
|---|---|---|---|
| T3b-1 | Temperature and heater explain only about 31% of real change | R-squared 0.31; coverage 41% | Add per-trip context (trip length, speed profile) as explanatory factors; say "other factors" explicitly |
| T3b-2 | Threshold rules generalise worse than the continuous estimate | 81% -> 53% heater precision | Narrate from the model estimate; keep rules only as labels |
| T3b-3 | Held-out sample is small (4 cars, 100 windows, some tests < 10 events) | Wide intervals | More vehicles or another dataset |
| T3b-4 | PHEV electric-only selection may bias the temperature effect | Engine use correlates with cold starts | Compare with EV-only calibration |
| T3b-5 | One coefficient set is applied to every car | Car 561 correlation 0.29 | Per-vehicle recalibration once a car has enough history |
| T3b-6 | "No data" depends on declared event feeds | `meta.event_feeds` | Record available feeds at ingestion on a real vehicle |
| T3b-7 | SOC reported as 0 is treated as "not reported" | PHEVs may show 0 when depleted | Check per vehicle before filtering |
| T3b-8 | A car with a stuck sensor (560) was only caught as "no electric trips" | 421,427 readings removed | Add a per-vehicle data-quality score at ingestion |
| T3b-9 | Still untested on real data: battery temperature, tires, 12 V, ADAS, DTC, sequence | VED lacks them | A second dataset (optional) |

## Honest limits
- 4 held-out cars (1 EV, 3 PHEV), one city, one year. All conclusions are indicative.
- Several marks could not be judged because fewer than 10 events occurred (cold rule, per-type).
- Amendment A1 was made after seeing calibration results; held-out cars were not seen at that point.
- The exploratory table was computed after the held-out run and is reported only as exploratory.
- The rough split in answers uses real-vehicle coefficients; it is labelled as an estimate.
