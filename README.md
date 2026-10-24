# Tata Elxi folder: VehicleGPT (Case Study 5, TELIPORT Season 4)

Team HackPulse, Amrita Vishwa Vidyapeetham, Coimbatore. Team leader: Srishanth S. Organised 2026-10-20.

This page is the map of the folder. **Round 1 deadline: 24 Oct 2026, 23:59 IST.**

## Folder map

| Folder | What is in it | Open this when you want... |
|---|---|---|
| `submission/` | The Round 1 deck in versions: `v0_first_build/` (my first build), `v1_team_edited/` (the team's own edit, untouched), `v2_cover_plus_slide/` (v1 with small readability edits), `v3_key_phrases_bold/` (v2 plus bold key phrases), `v4_plain_wording/` (v3 in plainer words, bigger text), `v5_simple_plain/` (plain sentences and a "What is new" line), `v6_plain_diagram_helpers/` (plain-word diagram and an Extra helpers panel; the latest). `README.md` there explains each. | the file to upload |
| `team_pack/` | The team handover pack: documentation in simple words, architecture, key numbers, deck guide, glossary and judge Q&A, diagrams, code snapshot | material to share with teammates (the zip is in `share/`) |
| `share/` | `HackPulse_team_pack.zip`, ready to send | sending the pack |
| `docs/` | All written documents (see below) | results, plans, decisions, the project record |
| `case_study/` | The Case Study 5 PDF, the slide template, and the original organizer package (all five case studies) | the brief and the template |
| `research/` | Research papers and the Qwen chat notes used at the start | background reading |
| `chat_history/` | Readable chat logs (`chat_logs/`, `chat_logs_full/`), the full conversation file, and `export_chat_logs.py` | finding what was decided and when |
| `pip2_build/` | **Code:** the PIP2 back end, rulebook, FAQ, lexicon, demo database, tests | the answer pipeline |
| `pip3_build/` | **Code:** the PIP3 front end, training scripts, test sets, models | the understanding pipeline |
| `ingest_build/` | **Code:** the data collection layer (CAN, VHAL, SOME/IP, UDS, logs) | the collectors |
| `Raspberry Pi/` | The Pi test package (`PIP3/pi3_bundle.zip`, the model, the guide) and laptop scripts | repeating the Pi test |
| `archive/` | Older packages kept for safety (the first Raspberry Pi zip) | rarely |
| `private_do_not_share/` | The private rulebook signing key | **never share or upload this** |

## Inside `docs/`

| Path | What it holds |
|---|---|
| `docs/00_INDEX.md` | The index of every document with a one-line description (start here for documents) |
| `docs/PROJECT_RECORD.md` | The master record: pipeline, who proposed what, decisions, results, file map, Pi lessons, open issues |
| `docs/USER_SUGGESTIONS.md` | The team leader's suggestions and decisions, in order |
| `docs/pipelines/` | PIP1, PIP2, their issues list, and the PIP3 test results |
| `docs/tasks_and_results/` | Each task's plan and results (speed, understanding, real data), issue write-ups, independent test, waves |
| `docs/data_collection/` | The design and tests of the data collection layer |
| `docs/raspberry_pi_tests/` | The Pi guide, the independent Pi review, and the raw Pi result zips (2026-10-15, 10-16, 10-19) |

## Quick answers
- **What do I upload?** The PDF of the chosen version in `submission/versions/` (currently `v6_plain_diagram_helpers`; the team's own edit is kept as `v1_team_edited`). Under 5 MB, file name as the portal requires. Only the team leader uploads. See `submission/README.md`.
- **What do I send teammates?** `share/HackPulse_team_pack.zip`. Start with its `README.md`.
- **Where are the numbers I can quote?** `team_pack/03_KEY_NUMBERS.md`.
- **Where is the history of decisions?** `docs/PROJECT_RECORD.md` and `chat_history/`.

## Rules to keep it tidy
1. **Do not move `pip2_build/`, `pip3_build/`, `ingest_build/` or `Raspberry Pi/`.** Several scripts and model checkpoints have these folder locations written into them; moving them can break the code.
2. New written documents go in `docs/` (pipelines, tasks_and_results, data_collection or raspberry_pi_tests); new raw result files go next to their write-up.
3. Anything from the organizers goes in `case_study/`; papers go in `research/`.
4. Anything to hand to teammates goes into `team_pack/`; rebuild the zip into `share/`.
5. The private key stays in `private_do_not_share/`. It must never be added to a zip, a bundle or an upload.
6. Chat logs refresh automatically before every compaction (a hook runs `chat_history/export_chat_logs.py`). To refresh by hand: `python chat_history/export_chat_logs.py`.
7. When you move or rename something, update `docs/00_INDEX.md` and this README.
