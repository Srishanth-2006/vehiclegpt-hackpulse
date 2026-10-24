# Task 3b plan: fix the real-data findings, validate on held-out vehicles

Written 2026-10-14 BEFORE any calibration or held-out evaluation was run. Follows `TASK3_realdata_results.md` (problems T3-1 ... T3-9).
Results will go to `TASK3b_results.md`.

## Problems addressed
| ID | Problem | Fix |
|---|---|---|
| T3-1 | Highway-share rule wrong direction | Replace with factors chosen from data (see Method) |
| T3-2 | Thresholds uncalibrated, many false alarms | Calibrate on calibration vehicles, report on held-out vehicles |
| T3-3 | PHEV battery-only energy shown as consumption | Efficiency over electric-only trips (engine off), stated in the answer |
| T3-4 | "0 events" when no such data source exists | "I have no ADAS / fault-code data for this vehicle" |
| T3-5 | No plausibility filter | Ingestion-time filter; counts recorded in `meta` |
| T3-6 | Generator exaggerates temperature sensitivity | Recalibrate to the real temperature and heater sensitivity |
| T3-8 | Current sign only inferred | Trip-level agreement stored as confidence |

Already done before this plan (data side only, no outcome inspected): adapter v2 with plausibility filter, engine-trip detection, sign confidence, `meta` table; databases rebuilt.

## Split (fixed, `pip2_build/results/ved_split.json`, seed 2026)
Eligible = at least 40 electric-only trips and 300 km. EVs: larger -> calibration. PHEVs: random 2/3 vs 1/3.
| Role | Vehicles |
|---|---|
| Calibration | 455 (EV), 11, 371, 457, 537, 550, 569 (PHEV) |
| Held-out (never used to choose anything) | 10 (EV), 388, 492, 561 (PHEV) |
| Excluded (too little electric driving or no battery data) | 398, 417, 431, 443, 449, 453, 536, 542, 554, 560 |

## Method (fixed in advance)
1. Windows: 14 days vs the preceding 14 days, stepped by 7 days. A window is usable if each half has >= 3 electric trips and >= 15 km.
2. Window features: fall in outside temperature (C), change in heater/A-C power (kW), change in share of time below 20 km/h, change in share of distance above 90 km/h.
3. On calibration windows only: fit change in Wh/km (%) against these features. Keep a feature only if its sign is physically plausible (colder = more, more heater = more, more stop-and-go = more) and |t| >= 2. Drop the rest.
4. Each kept feature becomes a rule. Its threshold is the smallest value for which precision (efficiency worse when it fires) is >= 70% on calibration windows with at least 10 firings; if no threshold qualifies the rule is dropped.
5. The fitted coefficients also give a per-factor contribution of each window's change ("temperature ~a%, heater ~b%, ..."), reported as an estimate.
6. Freeze rules and thresholds, then evaluate once on held-out vehicles.

## Pass marks (held-out vehicles; pooled and EV/PHEV separately)
| ID | Test | Pass mark | If fewer than 10 events |
|---|---|---|---|
| H1 | Precision of every rule that fires (efficiency got worse when it fired) | >= 70% | inconclusive |
| H2 | Coverage: windows with efficiency worse by >= 10% where at least one rule fired | >= 60% | inconclusive |
| H3 | False alarms: windows with |change| < 3% where any rule fired | <= 30% | inconclusive |
| H4 | The old highway-share rule is no longer used | Removed or replaced; replacement meets H1 | - |
| H5 | Contribution model: correlation of predicted vs actual change in Wh/km on held-out windows | >= 0.4 | inconclusive |
| H6 | No data vs zero events; plausibility; PHEV scope note | Unit tests pass on synthetic and real databases | - |
| H7 | Regression | `run_all_checks.py` passes; snapshot differences limited to documented changes | - |

## Verdict scale
| Verdict | Meaning |
|---|---|
| Fixed | H1, H2, H3, H5 pass on held-out (or are inconclusive only because of sample size, stated) and H4, H6, H7 pass |
| Partly fixed | Correctness fixes (H4, H6, H7) pass but one or more of H1, H2, H3, H5 fail on held-out |
| Not fixed | H6 or H7 fail |

## Limits stated in advance
- Held-out = 1 EV and 3 PHEVs; window counts will be small, so many results may be inconclusive.
- PHEV electric-only trips are selected by engine use, which may correlate with weather (cold starts use the engine); this can bias the PHEV temperature effect.
- No ground-truth diagnoses exist; precision/coverage measure consistency with measured efficiency change.
- The remaining rules (battery temperature, tires, 12 V, ADAS, DTC, sequence) stay untested on real data.
