# Research notes (used to ground the rulebook and synthetic dataset)

Search date: 2026-10-12. These are findings from web search summaries, not primary-document reads.
Every threshold in `rulebook.yaml` carries `threshold_basis: sourced | assumption`.

## Range reduction factors
| Factor | Finding | Confidence | Source |
|---|---|---|---|
| Cold | AAA 2019: average EV range down ~12% below 20 °F (~-7 °C). Other sources claim up to ~30% in cold. | Medium (AAA solid; others secondary) | https://insideevs.com/news/342853/how-icy-cold-weather-impacts-electric-car-range/ |
| Cold mechanism | Cold slows Li-ion reactions, raises internal resistance, reduces usable energy; cabin heating also draws from HV battery (no engine waste heat). | Medium | https://ev-lectron.com/blogs/blog/ev-range-in-cold-weather |
| HVAC | SAE 2013 paper: A/C (cooling and heating) caused ~33% average range decrease in test cycles. | Medium (single test condition) | https://saemobilus.sae.org/content/2013-01-0040 |
| Highway speed | Aero drag rises with speed; constant-speed highway driving limits regen use. | Medium (qualitative) | https://saemobilus.sae.org/content/2013-01-0040 |
| Regen | Efficiency high above ~30 km/h in most vehicles; weak at low speed; limited when battery is cold. | Medium | https://www.eeworldonline.com/how-do-engineers-correlate-dynamometer-testing-with-real-world-ev-range/ |
| Tire pressure | ~0.2% energy per PSI below recommended (DOE figure, cited secondhand); cold-weather study ~0.18%/PSI after unit conversion. Range 0.2–0.5%/PSI. | Low-Medium | https://www.energytrend.com/news/20201106-19724.html |

## Battery temperature
| Item | Finding | Confidence | Source |
|---|---|---|---|
| Normal window | ~15–35 °C for best performance/longevity. | Medium | https://www.wevolver.com/article/battery-thermal-management-for-ev-battery-packs |
| Upper guidance | Keep pack below ~35 °C for life; max energy ~45 °C. A proposal limits max operating temp to 45 °C to reduce thermal runaway risk. | Medium | https://eepower.com/tech-insights/keeping-an-electric-vehicle-batteries-systems-cool/ |
| Runaway onset | Not given as a single number in sources found; cell-chemistry specific. Temperature can reach 900–1000 °C once underway. | Low (do not state a number) | https://www.evengineeringonline.com/what-is-thermal-runaway-and-why-does-it-matter-for-evs/ |
| BMS behavior | BMS should block charging below a cold threshold (dendrite risk) and above a hot threshold; limits move with temperature. | Medium | https://www.batterypoweronline.com/?p=2522 |

## ADAS disengagement
| Cause | Finding | Source |
|---|---|---|
| Camera/radar blockage | Dirt, frost, snow on windshield/sensor disables functions; "temporarily unavailable" messages; treated as intended protection, not a fault. | https://static.nhtsa.gov/odi/tsbs/2025/MC-11020513-0001.pdf , https://static.nhtsa.gov/odi/tsbs/2019/MC-10165872-9999.pdf |
| Lane markings | Unclear markings (intersections, construction, dirty roads) cause lane-keeping release. | https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11820427 |
| Weather | Snow, standing water, icy roads, faded lines, construction zones are listed conditions where features should be off. | https://oregon.gov/das/fleetpark/Documents/fleet-safety-notice-2024-12-02.pdf |
| Driver override | Steering input/torque hands control to the driver at any time. | https://gb.e-guide.renault.com/eng/node/6828 |
| Misalignment/aftermarket parts | Can cause persistent blockage warnings. | https://static.nhtsa.gov/odi/tsbs/2016/SB-10078737-7690.pdf |

## Diagnostic codes
| Code | Meaning (generic) | Notes | Source |
|---|---|---|---|
| P0A80 | Replace hybrid/EV battery pack | Typically module/cell imbalance (block voltage difference over standard), confirmed over several trips; often one weak module. | https://greenbeanbattery.com/blog-hybrid-battery-error-codes-what-they-mean-what-to-do-next/ |
| P0AFA | Low system voltage, 14V power module / DC-DC | Can lead to dead 12V battery. Sources vary on wording. | https://greenbeanbattery.com/blog-hybrid-battery-error-codes-what-they-mean-what-to-do-next/ |
| P0A0F | Engine failed to start (hybrid) | Not used in the EV dataset. | https://www.getjerry.com/car-repair/what-does-engine-code-p-zero-a-zero-f-mean |

## 12V system
- Weak/discharged 12V battery can leave EV undrivable even with a full traction pack.
- Below ~11.5 V, consequential faults in other systems are possible (Daimler smart ED TSB, cited secondhand).
- DC-DC converter failure is a common cause; leads to false DTCs across modules.
- Sources: https://www.autotrainingcentre.com/blog/ev-12v-battery-failures-symptoms-causes-fixes/ , https://www.midtronics.com/blog/ev-no-charge-complaints-low-12v-battery/

## Caveats for the project
- Thresholds are generic planning values. A real deployment must use OEM/cell-datasheet limits.
- "Thermal warning" is OEM-specific; the dataset uses a custom event type `BMS_THERMAL_WARNING`, not a standard DTC.
- Effect sizes (cold %, tire %/PSI) are ranges from secondary sources; the rulebook states them as ranges.
- The dataset is synthetic. It encodes these factors qualitatively; it does not claim physical accuracy.
