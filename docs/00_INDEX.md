# Project document index (Case Study 5: on-device vehicle assistant)

Paths are relative to the `Tata Elxi` folder. The folder map is in the top-level `README.md`.

Updated 2026-10-20.

| # | Document | What it is | Status |
|---|---|---|---|
| 1 | `docs/pipelines/PIP1_pipeline.md` | Baseline pipeline | Saved |
| 2 | `docs/pipelines/PIP2_pipeline.md` | PIP2: rulebook-grounded hybrid RAG with cache, FAQ, adaptive routing, parallel retrieval, feedback | Saved |
| 3 | `docs/pipelines/PIP2_issues.md` | The issues of PIP2 discussed (30 + later items) with status | Saved |
| 4 | `docs/tasks_and_results/TASK1_speed_plan.md` | Task 1 pointwise plan | Saved |
| 5 | `docs/tasks_and_results/TASK1_speed_results.md` | Task 1 results and new problems | Saved |
| 6 | `docs/tasks_and_results/NEXT_STAGE_understanding_plan.md` | Task 2 plan | Saved |
| 7 | `docs/tasks_and_results/TASK2_understanding_results.md` | Task 2 results and new problems | Saved |
| 8 | `docs/tasks_and_results/STAGE2_results.md` | Task 2 detailed log | Saved |
| 9 | `docs/tasks_and_results/TASK3_realdata_plan.md` | Task 3 plan (real-data validation) with pass marks fixed in advance | Saved |
| 10 | `docs/tasks_and_results/TASK3_realdata_results.md` | Task 3 results, verdict (partly supported) and analysis | Saved |
| 11 | `docs/tasks_and_results/TASK3b_plan.md` | Task 3b plan: fixes for the real-data findings, vehicle-level split, pass marks fixed in advance | Saved |
| 12 | `docs/tasks_and_results/TASK3b_results.md` | Task 3b results, verdict (partly fixed) and analysis | Saved |
| 13 | `docs/tasks_and_results/ISSUE4_answer_quality_results.md` | Issue 4: answer quality fixes (sized split, unexplained share, AI completeness/entity check) and results | Saved |
| 14 | `docs/tasks_and_results/ISSUE_AD_security_update_plan.md` | Issues A and D plan: data trust, text safety, encryption, safe rulebook updates; pass marks fixed in advance | Saved |
| 15 | `docs/tasks_and_results/ISSUE_AD_results.md` | Issues A and D results and limits | Saved |
| 16 | `docs/tasks_and_results/INDEPENDENT_first_run_results.md` | First-run results on 20 independent questions from 2 writers (35% PASS), causes and timing | Saved |
| 17 | `docs/tasks_and_results/UNDERSTANDING_V3_results.md` | Fixes after the independent run, SLM-as-classifier test, token-cap experiment, minor issues, memory | Saved |
| 18 | `docs/raspberry_pi_tests/PI_GUIDE.md` | Step-by-step Raspberry Pi test (bundle, install, three pinned runs, what to send back) | Saved |
| 19 | `docs/raspberry_pi_tests/PI_RESULTS_review.md` | Independent review of the Raspberry Pi 5 results: verified numbers, corrections, model decision; section 8 = the 2026-10-16 quick re-run | Saved |
| 20 | `docs/raspberry_pi_tests/pi_test_results_2026-10-15.zip` | Raw Pi 5 results (3 runs, per-question JSON, logs, report) | Saved (read-only) |
| 21 | `docs/raspberry_pi_tests/pi_test_results_2026-10-16_quick.zip` | Raw Pi 5 re-run with the rebuilt package (5 cases, 20 questions each, per-question JSON, logs) | Saved (read-only) |
| 22 | `docs/tasks_and_results/WAVES_plan.md` | Plan of the "waves" of understanding improvements with pass marks; the Wave 1 code was applied then reverted on 2026-10-16 (backup in `pip2_build/_waves_backup`) | Saved (reverted) |
| 23 | `docs/pipelines/PIP3_results.md` | First PIP3 front-end test (domain gate, views, SLM mentor, cache), multi-part splitting, follow-up carry-over | Saved |
| 24 | `docs/pipelines/PIP3_final_results.md` | Fine-tuned 0.5B reader (v1, round-2 runs A and B), tests on 100 pasted questions, real public data and fresh sets, gate/cue/rule fixes of 2026-10-18, AI-rewrite test | Saved |
| 25 | `docs/data_collection/INGESTION_design.md` | Data collection layer (CAN, Android HAL, SOME/IP, UDS, logs): design, round-trip test, limits | Saved |
| 26 | `docs/PROJECT_RECORD.md` | Master record: pipeline, who proposed what, decisions, results, file map, Pi lessons, open issues, working preferences, where old chats are | Saved |
| 27 | `docs/raspberry_pi_tests/pi3_test_results_2026-10-19_full.zip` | Raw Raspberry Pi 5 results of PIP3 (300 questions per case with and without the reader, memory, CAN, logs); summary in `docs/pipelines/PIP3_final_results.md` | Saved (read-only) |
| 28 | `docs/USER_SUGGESTIONS.md` | The team leader's suggestions and decisions from the first message (2026-10-09) to 2026-10-19 | Saved |
| 29 | `team_pack/` and `share/HackPulse_team_pack.zip` | Team handover pack (2026-10-20): documentation in simple words, architecture, key numbers, deck guide, glossary and judge Q&A, design decisions, diagrams, submission files, code snapshot | Saved |

Code and data live in `pip2_build/` (PIP2), `pip3_build/` (PIP3 front end, training, tests) and `ingest_build/` (data collection). Supporting files: `pip2_build/RESULTS.md` (model selection), `pip2_build/VALIDATION.md`
(validation record), `pip2_build/research_notes.md` (sources), `pip2_build/results/` (raw outputs).
One-command regression check: `python pip2_build/run_all_checks.py`.
