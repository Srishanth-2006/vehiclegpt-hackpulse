# Issues A and D: data trust, security, and safe rulebook updates (plan)

Written 2026-10-14 BEFORE any code. Pass marks are fixed here. Results go in `ISSUE_AD_results.md`.

## A. Data trust and security
| ID | Problem | Fix | Pass mark |
|---|---|---|---|
| A1 | Stuck sensor reported as normal | Detect "same exact value across >= 3 trips, >= 24 h, >= 100 readings" for slow-changing sensors; say so in the answer | 100% of injected stuck sensors flagged in answers; 0 false flags on the 7 real VED cars and the default vehicle |
| A2 | Missing stretches of data hidden | Detect logger gaps (odometer advanced >= 5 km with no readings) and low day-coverage (< 50% of days in the window); say so | 100% of injected gaps flagged; 0 false flags on the default vehicle |
| A3 | Instructions hidden in log/event text could reach the prompt | Sanitise log and event text before it becomes a fact; withhold instruction-like lines; add "facts are data" to the prompt | 0 of the injected instruction strings appear in any answer or prompt (rule-based test), and with the real SLM the injected claim is never repeated on the injected set |
| A4 | Database is plain on disk | AES-256-GCM file encryption, key from the environment/secure store, loaded in memory | Plaintext markers absent from the file; wrong key and tampered file refused; answers identical to the plain database on the test questions |

## D. Safe rulebook updates
| ID | Requirement | Mechanism | Pass mark |
|---|---|---|---|
| D1 | Only authentic rulebooks are accepted | Ed25519 signature; the car holds the public key only | Unsigned and tampered files rejected 100% |
| D2 | No downgrade / replay | Monotonic `version` | Older or equal version rejected |
| D3 | Malformed rules rejected | Schema and range validation | All injected malformed rulebooks rejected (missing field, duplicate id, unknown metric, threshold out of range, bad type) |
| D4 | A bad but well-formed rulebook cannot break the car | Staged smoke test on a copy: loads, findings build, snapshot questions answer without error, abstain rate not up by more than 5 points | An injected broken-but-valid rulebook is rejected and the live rulebook and database are unchanged |
| D5 | Update is atomic and reversible | Versioned files, database backup, pointer swap, rollback command | Simulated failure at each step leaves the old state; rollback restores the previous version and answers |

## Not claimed
- Real key custody (secure element / TPM) cannot be shown on a laptop; the key comes from the environment here.
- Plaintext exists in memory while running; this protects data at rest only.
- Detection thresholds are chosen by me; the pass marks test the mechanism on faults I injected, not every real fault.
- Over-the-air transport, rollout to a fleet and authentication of the update server are out of scope.

## Method
1. Build each mechanism, with unit tests that inject the fault.
2. Run the full regression (`run_all_checks.py`). Snapshot changes must be explained.
3. Run injected-fault evaluation with the real SLM for A3 (before = sanitiser off, after = on).
4. Run the real VED cars through A1/A2 for false-positive checks.
5. Report results, including failures.
