# Task 3 plan: validate the pipeline on real vehicle data

Written 2026-10-13, BEFORE running. The pass marks below were fixed before any real data was opened.
Results will be written to `TASK3_realdata_results.md`.

## Why
Every earlier test used data produced by my own generator and questions written by me. The rules detect what the generator
planted, so passing is partly circular (issue 15). Real trips test whether the range-related rules and signal lookups hold up.

## Data
| | |
|---|---|
| Source | `github.com/gsoh/VED`, Vehicle Energy Dataset (IEEE T-ITS 2020), Apache-2.0 |
| Files | `VED_DynamicData_Part1.7z` (82.7 MB), `VED_DynamicData_Part2.7z` (93.7 MB), `VED_Static_Data_PHEV&EV.xlsx`, `VED_Static_Data_ICE&HEV.xlsx` |
| Content | 383 vehicles in Ann Arbor, Nov 2017 - Nov 2018; 27 PHEV/EV of which 3 are Nissan Leaf EVs |
| Signals present | speed, outside air temperature, A/C power, heater power, HV battery current / voltage / SOC |
| Signals absent | battery temperature, tire pressure, 12 V, coolant, cell voltages, ADAS, DTC, logs |

## What this test can and cannot cover
| Can test | Cannot test |
|---|---|
| Range factors: ambient temperature, heater/A-C power, highway share | Battery over-temperature, imbalance, 12 V, tire, ADAS, DTC rules |
| Signal lookups against a direct calculation | Sequence ("what happened before the warning") |
| Robustness to missing sensors and foreign dates | Protocols (values only, not CAN/SOME-IP) |
| Whether cold really costs energy per km, and how much | Question understanding on real users |

PHEVs burn fuel as well, so battery-only Wh/km understates their consumption. Conclusions are therefore based on the 3 EVs first; PHEVs are secondary.

## Steps
1. Download the four files into `pip2_build/data/ved/` and unpack with the built-in `tar`.
2. Convert EV/PHEV trips to the pipeline schema with `ved_adapter.py` (one database per vehicle).
3. Per vehicle, compute daily efficiency (Wh/km), mean outside temperature, heater/A-C power, highway share.
4. Analysis R1: relation of efficiency to temperature.
5. Analysis R2: run the pipeline's range-factor logic on rolling windows (14 days vs the preceding 14 days).
6. Analysis R3: ask the pipeline 40 signal-lookup questions per vehicle and compare with pandas.
7. Analysis R4: data quality (missing rates, gaps) and crashes.
8. Analysis R5: false alarms on windows where efficiency did not change.
9. Write the verdict and update `PIP2_issues.md` statuses.

## Pass marks (fixed in advance)
| ID | Test | Pass mark |
|---|---|---|
| R1 | Correlation between daily mean outside temperature and Wh/km is negative (colder = more energy) for the EVs | Negative in at least 2 of 3 EVs; slope reported and compared with the synthetic assumption (about 0.9% per degree C below 20 C) |
| R2a | Precision: when the cold rule (ambient fell by >= 4 C) fires and efficiency is measured, efficiency got worse | >= 70% of firings |
| R2b | Coverage: when efficiency worsened by >= 10%, at least one range-factor rule fired | >= 60% of cases |
| R3 | Signal lookups match pandas within tolerance | 100% on the sampled questions |
| R4 | Pipeline runs on every converted database without errors; absent sensors reported as "no data" | No crashes; no invented values |
| R5 | Rules fire on windows where efficiency changed by less than 3% | <= 30% of such windows |

## Verdict scale
| Verdict | Meaning |
|---|---|
| Supported | All of R1-R5 pass |
| Partly supported | R3-R4 pass but one or more of R1, R2, R5 fail: lookups are sound, diagnostic rules need recalibration |
| Not supported | R3 or R4 fail: the pipeline cannot be trusted on foreign data |

## Honest limits
- Real driving only for an American city and a single year; the rule thresholds may still be wrong elsewhere.
- Sign convention of the battery current is not documented; the adapter infers it from SOC.
- Effect sizes on 3 EVs are indicative, not statistically strong.
- No ground-truth "diagnoses" exist in VED; R2 measures consistency between the rules and the measured efficiency change, not diagnostic accuracy.
