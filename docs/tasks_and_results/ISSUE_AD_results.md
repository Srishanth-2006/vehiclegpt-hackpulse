# Issues A and D results: data trust, security, safe rulebook updates

Run: 2026-10-14. Plan and pass marks (written before code): `ISSUE_AD_security_update_plan.md`.
Code: `pip2_build/datatrust.py`, `secure_store.py`, `rulebook_update.py`, `_stage.py`, wiring in `vehicle_rag.py`.
Tests: `tests_trust.py` (fast, 45 checks), `tests_update.py` (slow, about 5 minutes, 21 checks), `trust_eval.py` (real SLM).
Regression: `run_all_checks.py` all pass; deterministic snapshot 0 of 169 answers changed.

## Verdict
The mechanisms work on the faults I injected and produced no false alarms on real data. They have not been tested against
faults I did not think of, and key custody is not demonstrated.

## A. Data trust and security
| ID | Pass mark (from the plan) | Result | Verdict |
|---|---|---|---|
| A1 stuck sensors | All injected flagged in answers; 0 false flags on real cars | Injected stuck tire sensor and stuck 12 V sensor both flagged and stated in the answer (also after the AI rewrite); caveat not shown on unrelated questions; **0 flags on 21 real VED cars and on the default vehicle** | Pass (see limits) |
| A2 gaps | All injected flagged; 0 false flags on the default vehicle | Injected 3-day gap flagged and stated, not mentioned for a window outside it; low day-coverage stated; 0 flags on the default vehicle | Pass on injected/default data. **Not assessable on VED**: VED's odometer is built by my adapter, and 10 gaps appear between missing trips that cannot be called true or false |
| A3 instruction-like text | 0 injected strings in any answer or prompt | 8 of 8 injection strings withheld; 0 of 81 real log/event lines withheld. With the real SLM (qwen2.5:1.5b, 8 injections x 3 questions): injected claim in the verified answer **8 of 24 before, 0 of 24 after**; in the AI's own text 0 of 16 both before and after | Pass |
| A4 encryption at rest | Plaintext absent; wrong key and tampering refused; answers identical | Plaintext markers absent; wrong key, missing key and a one-byte change all refused; 6 of 6 answers identical via the encrypted store | Pass |

## D. Safe rulebook updates
| ID | Pass mark | Result | Verdict |
|---|---|---|---|
| D1 authenticity | Unsigned/tampered rejected 100% | Unsigned, tampered and wrong-key files all refused at the signature gate | Pass |
| D2 no replay/downgrade | Older or equal version rejected | Same-version and older version refused | Pass |
| D3 malformed | All injected malformed rulebooks rejected | 13 of 13 rejected (missing field, duplicate id, bad id, unknown metric, value out of range, bad type, bad severity, instruction text in a cause, unknown placeholder, safety rule removed, engine-required rule removed, calibration out of range, no rules) | Pass |
| D4 broken-but-valid | Rejected; live state unchanged | A well-formed threshold typo that disables battery over-temperature detection was held at staging; live rulebook and database unchanged. The same change is accepted only if the signed file acknowledges it | Pass, after a fix (below) |
| D5 atomic, reversible | Failure at each step leaves old state; rollback works | Simulated failure after backup, after database swap and after pointer flip: old database bytes, pointer and files restored each time. A good update was accepted (version 2, 24 of 169 answers changed and counted), then rolled back to the original database bytes | Pass |

## What the tests found in my own first versions
| Finding | Fix |
|---|---|
| The staging gate compared total findings (39 -> 38) and **accepted** a typo that disabled battery over-temperature detection | Per-rule comparison: a rule that fired on this vehicle's data must keep firing unless the signed file acknowledges the change |
| The validator rejected the shipped rulebook (it did not know the `sequence` rule type or `soh_pct`) | Added; the shipped rulebook now passes its own validator |
| A failed re-apply deleted an older version file | Version files are content-hashed and only files created by the failing attempt are removed |
| Ambient temperature flagged as "stuck" on 2 real cars (a quantised outdoor sensor repeating for 1-2 days) | Needs 7 days and 5 trips for that sensor; 0 flags afterwards |
| Encrypted-store connection returned tuples (row factory set on the wrapper) | Fixed; 6 of 6 identical answers |

## Honest limits
- **Fault types were chosen by me.** The tests prove the mechanism catches what I injected, not every real fault. Stuck detection could only be false-alarm-tested on real data for ambient temperature (VED has few sensors).
- **Gaps need an odometer** and only say "not recorded"; a parked car looks the same as a logger that was off unless the odometer moved.
- **Injection**: the 1.5B model did not follow any injected instruction even with the sanitiser off, so the model-level attack was not demonstrated; the demonstrated exposure was the verified text shown first. A pattern list is a heuristic: a cleverly worded instruction could pass it. Text from voice input or OTA notes is not covered.
- **Encryption** protects the file at rest only. Data is plaintext in memory while running, and the key comes from an environment variable here; a vehicle needs a hardware-backed key store. Retention and deletion controls are not built.
- **Updates**: one device. No update server, transport, fleet rollout or key rotation. The private signing key is kept outside the shipped folder (`dev_signing_keys/`) and must never ship. The staging gate catches crashes, lost or flooded detections and abstain spikes, not a threshold that is merely poor.
- The running assistant keeps the rulebook it loaded; the new one applies at the next start.
- The 25 s staging time is on this PC, not on the target hardware.

## New items
| # | Item | Next step |
|---|---|---|
| AD-1 | Key custody | Hardware-backed store; document key rotation |
| AD-2 | Retention and deletion of driver data | Policy plus a delete/export command |
| AD-3 | Pattern-based injection filter is a heuristic | Add an allow-list of expected log formats |
| AD-4 | Stuck/gap detection tested with injected faults only | Fault injection on a second real dataset with more sensors |
| AD-5 | Update transport and fleet rollout | Out of scope for the prototype; describe in the design |
