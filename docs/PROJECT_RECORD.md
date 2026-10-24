# Project record: on-device vehicle assistant (Case Study 5, "VehicleGPT")

Written 2026-10-19 as the one-page-per-topic master record, so nothing important lives only in a chat.
This file only adds; it replaces no other document. Details and raw numbers stay in the documents listed in `00_INDEX.md`.

## 1. The task and how it is judged
- Tata Elxi hackathon, Case Study 5: a vehicle assistant that runs on the device with a small language model.
- Limits: about 2 GB RAM, about 2 ARM cores, under 2 seconds for the common queries, everything local, safety isolation.
- Judged on: architecture, natural-language understanding, accuracy, multi-protocol data integration, search/analytics/causes, edge performance, privacy, practicality.
- Agreed scope: satisfy what the available data supports, not every parameter. Only the common, short questions must be under 2 seconds; accuracy comes before speed for the long or unclear ones.

## 2. The pipeline (PIP3 = front end + PIP2 back end)
```
Driver question
 -> PIP3 front end (understand first)
      1 Domain gate      no car keyword -> "not about this car" (everyday requests are refused)
      2 Fixed rules      navigation/shop, "no data" topics, plain value questions
      3 Views + reader   keyword rules, classifier, recipe cache, round trip; the fine-tuned 0.5B model
                         only FILLS A FORM (topic, statistic, time); it never writes the answer
      4 Cue checks       battery and compare questions must be confirmed by cue words
      -> unsure / no data / off-topic: multiple-choice question or a decline (nothing is looked up)
 -> PIP2 back end (answers only from stored data)
      verified answer first (rulebook, FAQ, ~0.1 s) -> causes with calibrated effect sizes -> SQLite data
 -> Presentation layer: Yes/No first, plain wording, a note when the data is stored (not live)
 -> Answer to the driver
Data collection (separate): CAN (python-can + cantools DBC), Android VHAL, SOME/IP, UDS DTCs, syslog -> SQLite
Knowledge files (lexicon, FAQ, signed rulebook, event log): grow by ADDING only; good entries are never replaced
```
Rules that hold across the design: one message = one query (no per-sentence routing); the reader fills a form, it does not answer;
the cache stores instructions, not values (live data is read fresh each time); AI rewrite of answers is OFF (recommended).

## 3. Who proposed what (provenance, as far as the logs show)
- The user's: the rulebook idea (first message of the earliest session, 2026-10-10); the small model as a router/form-filling reader; understand-before-retrieval with several verification views; multiple-choice when unsure;
  "instructions, not values" in the cache; one message = one query; domain gate for everyday requests; several cue words for battery confusion; add-only updates; the honest-evaluation habits (no tuning on test sets).
- Pasted in from another AI (a Qwen chat): the starting layout (sources -> ingestion daemon -> SQLite + vector DB).
- Built by Claude: the code for all of the above, the fine-tuning of the reader, the presentation layer, the data collection layer, tests, the calibrated effect sizes and signing in the rulebook, the Pi package.
- Standard parts, not ours: SQLite, retrieval, LoRA, python-can, cantools, the Qwen model.
- Safe wording: the rulebook-grounded, safety-first small-model front end is the team's design, built on standard components.

## 4. Decisions and why
- Wave 1 code (understanding improvements) was applied and reverted on 2026-10-16 after limited gain; the SLM-router checkpoint is the base (`pip2_build/_waves_backup`).
- Own-first routing for lists made wrong answers go from 11 to 21: reverted.
- 0.5B model fine-tuned (LoRA on Qwen2.5-0.5B-Instruct, CPU) and served as an 8-bit GGUF (531 MB) in Ollama as `vehicle-reader-v2b`; a 4-bit file could not be made here.
- The 1.5B model was too big for the 2 GB target; the 0.5B is used.
- Training data: public sets (CLINC, MASSIVE, NHTSA complaints, AOSP VHAL) plus our own seeds; test sets are kept separate and de-duplicated; accepted answers were fixed in advance.
- Downloaded data is untrusted data. Never ship `dev_signing_keys/` (private key).

## 5. Results
- PC test sets (set3, set4_100, set5_40, set6 standalone/chains, real public data): see `PIP3_results.md` and `PIP3_final_results.md`. Examples: set6 standalone 71 correct / 11 asked / 8 wrong; real-data score flat at 188 / 20 / 11.
- Raspberry Pi 5 (8 GB), 2 cores pinned, 2 GB cap on the assistant, 2026-10-19, 300 questions per case (mix of set4/set5/set6/real):

| | Without reader | With reader |
|---|---|---|
| Correct | 214 | 257 (86%) |
| Asked | 69 | 24 |
| Wrong | 17 | 19 |
| Median time | 0.39 s | 0.46 s |
| Under 2 s | 100% | 95% |

  - Common questions that did not need the reader (235): median 0.38 s, 100% under 2 s, slowest 1.65 s.
  - Reader path (65): median 1.8 s, 77% under 2 s, slowest 2.5 s. Short questions (12 words or fewer, 227): 97% under 2 s.
  - Memory: assistant 617 MB + reader in Ollama 703 MB = about 1.33 GB at peak; whole machine in use peaked at 1.70 GB (under 2 GB). Startup 11 s, reader load 2.6 s.
  - CAN on a virtual bus (vcan0): 1000 of 1000 frames decoded, about 516 frames/s. Wording/unit checks all passed. No throttling; 68.6 C at the end.
  - Raw files: `docs/raspberry_pi_tests/pi3_test_results_2026-10-19_full.zip`. The earlier quick run of 60 questions (53 correct / 4 asked / 3 wrong, 12 reader questions at 1.9 s median) is quoted here only; its zip stayed on the Pi card as `~/pip3/pi3_results_quick.zip`.
- Caveats: the Pi 5 (Cortex-A76) is about 2-3 times faster than the Cortex-A5x class in the brief, so the reader path would be slower on the target; the test questions are our own, not real drivers'.

## 6. Where things are
- Folder map: see `README.md` in the Tata Elxi folder. Documents are in `docs/`, the case study files in `case_study/`, papers in `research/`, chat history in `chat_history/`, the one-slide submission in `submission/`, the team pack in `team_pack/` (zip in `share/`), old packages in `archive/`, the private signing key in `private_do_not_share/`.
- `pip2_build/` PIP2 back end, rulebook, lexicon, FAQ, data, tests (`python pip2_build/run_all_checks.py`).
- `pip3_build/` PIP3 front end (`pip3.py`, `pip3_guard.py`, `pip3_single.py`, `pip3_multi.py`, `pip3_answer.py`, `pip3_app.py`, `pip3_dialog.py`), training scripts, test sets, models (`models/v2b.q8.gguf`), Pi package builder `make_pi3_bundle.py`, Pi scripts `setup_pi3.sh`, `run_pi3_tests.sh`, `pi3_run.py`, `pi_can_test.py`.
- `ingest_build/` data collection layer (`ingest_lib.py` and tests).
- `Raspberry Pi/PIP3/` the built package (`pi3_bundle.zip`, `pi3_model/`, `PI3_GUIDE.md`). Rebuild: `python pip3_build/make_pi3_bundle.py`.
- Word lists (gate, rules, cues) are still in code (`pip3_guard.py`), not in data files.

## 7. Raspberry Pi lessons (so the next run is quick)
- Pi 5 8 GB, Raspberry Pi OS 64-bit, Python 3.13, Ollama 0.40.6. Use a drive or card of 32 GB or more: a 7.2 GB pen drive ran out of space.
- Pen drive boot works if the SD slot is empty. Install Ollama without the CUDA parts: `curl -fsSL https://ollama.com/download/ollama-linux-arm64.tar.zst | sudo tar --zstd -x -C /usr/local --exclude='lib/ollama/cuda_*'`, then `nohup ollama serve &`.
- `pi5.local` did not resolve on the phone hotspot; use the IP from the hotspot or `Resolve-DnsName raj.local`. The Pi answers SSH but not ping. Replace placeholders (`IP`, `xxx`, `YOUR_USER`) with real values. The Pi's user and hostname were `raj`.
- The first memory figure missed the model server because Ollama names the model `vehicle-reader-v2b:latest`; fixed in `pi3_run.py` (matching without `:latest`, plus a whole-machine counter).
- The 2 GB cap (`systemd-run MemoryMax=2G`) covers the assistant only; Ollama runs outside it, so the reader is added by measurement.
- Copy results back from the laptop, not from inside the SSH session. Shut down with `sudo shutdown now` before unplugging.

## 8. Open issues (2026-10-19)
1. About 6% of answers are wrong (19 of 300 with the reader): cause questions about unrecorded things, long off-topic text answered with an energy fact, "average" answered with a different calculation.
2. No test on real drivers' questions yet (the prompt for friends was given; no answers returned).
3. The follow-up wrapper (`pip3_dialog.py`) is not wired into the PIP3 front end; set6 chains scored 17 of 30.
4. The presentation deck is blank.
5. Smaller: 4-bit reader file not produced; speech input untested; recipe cache never hits; learning log not built; Pi memory of a 4-bit reader unmeasured.

## 9. How the user wants to work (standing preferences)
- Honest verdicts; simple plain-language explanations; save results and plans as documents.
- Never tune on test sets or claim blind results; state caveats when failures were looked at.
- Ask before changing code or documents beyond what was asked. Updates to knowledge files are add-only.
- Keep session usage low; use background runs; keep the PC awake during long runs.
- Give shell commands one per block, with real values, not placeholders.

## 10. Where the old conversations are
- Readable exports: `chat_history/chat_logs/`, one markdown file per session plus `INDEX.md` (19 sessions exported on 2026-10-19). They hold what the user typed, Claude's text replies and the compaction summaries; tool results are left out.
- Automatic refresh: a `PreCompact` hook in `C:\Users\Srishanth S\.claude\settings.json` runs `chat_history/export_chat_logs.py --quiet` right before every compaction (manual or automatic), so the logs are saved before detail is compressed. To refresh by hand: `python chat_history/export_chat_logs.py`.
- Dates in `chat_history/chat_logs/INDEX.md` come from the first message time (UTC) and can be one day earlier than local dates.
- Raw originals (complete, including tool results):

Full transcripts stay on this PC in `C:\Users\Srishanth S\.claude\projects\C--Users-Srishanth-S-Desktop-Sri-folder-Tata-Elxi\` (the topics per file were not all checked):
`2ca1cb49...` (2026-10-10, earliest; the rulebook idea), `1c3ab051...` (10-10), `40e83867...` (10-12), `70283b0b...` (10-13), `7df13be9...` (10-15), `427de984...` (10-17), `4aa76887...` (10-18),
`1be56f46...` (10-18, PIP3 build and Pi package), `029f5bfb...` (10-18), `746f928f...` (10-19, Pi test).
