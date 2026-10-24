# VehicleGPT: full project documentation (for the HackPulse team)

Team HackPulse, Amrita Vishwa Vidyapeetham, Coimbatore. Team leader: Srishanth S.
Case Study 5 of TELIPORT Season 4 (Tata Elxsi): "Natural Language Vehicle Information using On-Device SLM/LLM (VehicleGPT)".
Written 2026-10-20 from the project's own documents, test results and chat history. Everything here was checked against those files.

**How to read this document:** Parts 1-3 give the whole idea in simple words (read these first, 15 minutes). Parts 4-8 explain every piece in detail. Part 9 is the honest list of what we did NOT do. Parts 10-12 tell you where things are and how to use this for the deck. The glossary and a judge Q&A are in `05_GLOSSARY_AND_JUDGE_QA.md`.

---

## 1. The problem we were given

Modern cars (called software-defined vehicles) produce a huge amount of data: battery, temperature, speed, warnings, driver-assistance (ADAS) events, logs and more. The case study asks us to put a **small AI language model inside the car** so a driver or a service engineer can ask questions in plain English and get answers from the car's own data.

Examples from the case study:
- "Why has my driving range reduced over the last two weeks?"
- "When did fuel efficiency show the largest drop?"
- "Show all ADAS disengagement events from yesterday."
- "What happened before the battery overheating warning?"
- "Compare energy consumption between city and highway driving."

**The rules we must follow (the constraints):**
1. No cloud. Everything runs inside the car.
2. Small hardware: about **2 GB of RAM and about 2 ARM A5x cores** (a Raspberry Pi 4/5, a car board or an ARM virtual machine can be used to demonstrate).
3. **Common questions answered in under 2 seconds.**
4. **Several weeks** of history must be searchable.
5. **Safety-critical car functions must stay isolated** from the AI.

**What the judges score (evaluation criteria):**
- System architecture (completeness, how simulation and user interface fit together)
- AI capability (understands natural-language questions, accuracy)
- Data integration (several automotive protocols and data sources)
- Search and analytics (find past events, trends, anomalies, explain causes)
- Edge performance (memory, speed, scalability)
- Privacy and security (local only, protecting data)
- Innovation and practicality (easy to deploy; value for drivers, engineers, fleets, validation teams)

**What we must deliver (the "Expected Output"):** a high-level architecture with engineering reasons for the AI model, OS, architecture and protocols, covering: (1) system architecture, (2) vehicle data collection strategy, (3) SLM/LLM selection rationale, (4) search and retrieval workflow, (5) historical data storage, (6) edge deployment architecture, (7) user interaction design.

---

## 2. Our idea in plain words

Think of a **careful librarian who never makes things up**:
- The librarian first checks that the question is about this car at all. If someone asks for music or the weather, the librarian says "that's not about this car".
- Then the librarian works out exactly what is being asked: which topic (battery? tires? warnings?), which number (average? highest? latest?) and which time ("this week", "yesterday").
- If the librarian is not sure, they ask you ("Did you mean battery temperature or battery charge?") instead of guessing.
- Only then does the librarian go to the records (the car's stored data) and read out what is written there, with the reason if you asked "why".
- The librarian never invents a number, a date or a cause that is not in the records.

The small AI model is only a **helper for understanding the question**. It fills in a small form (topic, statistic, time). It does **not** write the answer. The answer always comes from verified data and rules. This is the main idea of our project, and it is why we call it "safety-first".

### The seven design rules (what makes us different)
1. **The model understands, it does not answer.** Answers come from verified data, so no made-up facts.
2. **Understand first, then fetch.** Several independent checks must agree before any data is looked up.
3. **Ask or decline instead of guessing.** A multiple-choice question or a clear "I don't have that data" / "not about the car".
4. **One message is one question.** We do not chop a message into sentences.
5. **The cache stores "how to fetch", not values.** So live data is always read fresh.
6. **Knowledge files only grow by adding.** An update can never replace something that already works.
7. **Accuracy comes before speed.** Only common, short questions have to be under 2 seconds.

(These design rules come from the team leader's suggestions. See `docs/USER_SUGGESTIONS.md` in the project folder for the full list of who suggested what.)

---

## 3. The pipeline step by step, with an example

We call the whole system **PIP3**. It has two big stages:
- **The front end (PIP3 part): understand the question.**
- **The back end (PIP2 part): answer from stored data.**
- Plus a **data collection layer** running separately that fills the stored data.

### Example A: a normal question
The driver asks: **"Why does my battery drain faster in cold weather?"**

1. **Domain gate.** The message has car words ("battery", "cold"), so it passes. (A message like "play some music" stops here with a polite decline.)
2. **Fixed rules.** Not navigation, not shopping, and we do have data about battery energy, so it continues.
3. **Views vote.** Keyword rules, a small classifier (a trained matcher on sentence meaning) and a cache each say what the topic is. If they agree, the question is understood immediately (the "fast path", about 0.4 seconds).
4. **Reader (only if the views disagree).** A small fine-tuned 0.5B model fills in a form: topic = range/energy change, statistic = change, time = recent. It does not write any answer.
5. **Cue checks.** For tricky topics like battery, cue words must confirm the exact topic (battery temperature is different from battery charge).
6. **Confident?** Yes, so we continue. (If not, the driver gets a multiple-choice question or a decline.)
7. **Back end, verified answer first.** The rulebook and FAQ are checked first (about 0.1 s). A rule says low ambient temperature reduces range.
8. **Fetch stored data.** The system reads the stored data (the SQLite database) for the chosen time window and finds, for example, that average outside temperature dropped and heater use rose.
9. **Causes.** A calibrated split says roughly how much of the change is explained by temperature and by cabin heating, and it also says how much is **unexplained** (we state the unexplained share honestly).
10. **Guards.** Only numbers, dates and causes that exist in the data are allowed in the answer.
11. **Presentation.** The answer starts with Yes/No where it fits, uses plain words, and says when the data is stored and not live.
12. **The driver sees the answer.**

### Example B: an off-topic request
"What's the weather in Paris?" has no car words, so the **domain gate** declines immediately. The reader is not called and nothing is looked up.

### Example C: an unclear question
"How was my battery today?" could mean charge, temperature, health or usage. The cue checks cannot decide, so the driver gets a **multiple-choice question** (with extra options "no data" and "not about the car") instead of a guess.

### Example D: a question we have no data for
"How much did charging cost?" is on our **no-data list** (service, warranty, charging cost, GPS, fuel, ...). The answer is a clear "I don't have that data".

---

## 4. The data side

### 4.1 Where the data comes from (collection layer)
Five **read-only collectors** turn vehicle traffic into rows in a database. They only listen; no code path writes to a vehicle network.

| Source | How it is read | What it produces |
|---|---|---|
| CAN / CAN-FD | python-can + cantools with a DBC file (5 messages, 15 signals) | telemetry readings |
| Android Vehicle HAL | property values, IDs checked against AOSP (outside temperature, tire pressure) | telemetry |
| SOME/IP (over UDP) | our own 16-byte header decoder; ADAS, battery, OTA and system events | events |
| UDS diagnostics (ISO 14229) | ReadDTCInformation (0x19) fault codes with freeze-frame value | events (fault codes) |
| System logs (QNX/syslog style) | text lines | logs |

**How we tested it:** simulated ECUs turned our test database into protocol traffic (45,300 CAN frames, 45,300 VHAL values, 30 SOME/IP notifications, 2 UDS responses, 49 log lines). The collectors rebuilt the database: telemetry 9,060 of 9,060 rows matched, events 32 of 32, logs 49 of 49, findings 39 of 39. The assistant gave identical answers on both databases for 144 of 144 questions. On the Raspberry Pi, CAN over a virtual bus decoded **1000 of 1000 frames** (about 516 frames per second).

**Honest limit:** the ECU side is simulated from our own database. This proves the decoding and storage path, not behaviour on a real vehicle's signals and noise. Camera feeds are not ingested (camera state reaches us only as ADAS events). VHAL is replayed property values, not a running Android Automotive instance.

### 4.2 Where it is stored
One local **SQLite** database with four tables: **telemetry** (numbers over time, every 10 seconds), **events** (warnings, ADAS, fault codes), **logs** (text lines) and **findings** (conclusions the rule engine builds from telemetry).

- Demo data: **28 days**, 9,060 telemetry rows, 32 events, 49 logs, 39 findings. That covers the "several weeks" requirement in the demo.
- The data is **synthetic but grounded in research**: scenarios such as range loss in the cold, battery over-temperature, cell imbalance, a 12 V fault and ADAS disengagements were encoded using published knowledge (see `pip2_build/research_notes.md`). We also checked our rules against **real data** (see section 6).
- **Retention** (a rolling window with daily compaction) is a design choice described in the documents; it is not built.
- **Growth without damage:** new data is added by an append-only ingester. Before and after, SQLite refuses UPDATE/DELETE/DROP/ALTER on stored rows, old rows are re-read and must be identical (otherwise a backup is restored), and the findings are rebuilt. 10 of 10 checks passed.
- **At rest:** an AES-256-GCM encrypted store option exists (`secure_store.py`); key custody and deletion rules are still open.

---

## 5. The front end in detail (PIP3: understand the question)

All of this is in `pip3_build/`.

| Stage | What it does | Why |
|---|---|---|
| **Domain gate** (`pip3_guard.py`) | Refuses messages with no vehicle word (a vehicle vocabulary plus the lexicon). 1-3 word messages get a clarifying question. | Keeps the assistant on the car. Stops "play music", weather, jokes. |
| **Fixed rules** | Navigation/shopping/calls/media are declined. A medium-sized **no-data list** gives "no data" (service, maintenance, warranty, idling, parking sensors, charging cost, brake wear, tread, harsh driving, cabin temperature, fuel, GPS, door/seat). Plain value questions ("highest speed this week") go straight to a value lookup. | Honesty about scope, and speed. The no-data and value rules apply only to short messages (they hurt long complaint text when we tried them on everything). |
| **Views** | Keyword rules, an embedding classifier, the recipe cache and a round-trip check each give an opinion on the topic. | Several independent opinions are safer than one. |
| **Recipe cache** | Stores "how to fetch" for a kind of question (keywords to fetch recipe), never answers or values. | The team leader's design so live data is fresh. **Honest note:** in our tests it never produced a hit, because plain embedding similarity cannot separate same-topic from different-topic questions at any threshold. Its benefit is unproven. |
| **Reader (0.5B model)** | Called only when the views disagree. Fills a constrained form (topic, statistic, time). Accepted only if another view agrees (in the "gated" setting). | Gives understanding of unusual wording that rules cannot. It never writes the answer. |
| **Cue checks** | Battery topics (charge, health, temperature, range/energy, 12 V) must be confirmed by cue words of that topic; other cues switch the topic; none or conflicting cues make us ask. Compare questions need compare cues. | Fixed the most common confusion ("battery" alone pointing to the wrong battery topic). |
| **Confidence and multiple choice** | If still unsure, show 2-4 options plus "no data" and "not about the car". | Never guess. |
| **Follow-ups** (`pip3_dialog.py`) | "And yesterday?", "what about P0AFA?", "when was the last one?" reuse the earlier topic. 23 of 25 test turns worked (plain PIP2: 19). | Natural conversation. **Honest note:** the follow-up wrapper is not yet wired into the PIP3 front end, so chains scored only 17 of 30 in one test. |

**Single query, not split.** We tried splitting messages into sentences (`pip3_multi.py`). It sometimes made things worse (wrong answers 4 to 11 on one set), so by the team leader's decision a message is treated as one question.

---

## 6. The back end in detail (PIP2: answer from stored data)

All of this is in `pip2_build/`, mainly `vehicle_rag.py`.

1. **Normalize** the question with a **lexicon** (a dictionary of words and phrases clustered by meaning) and fuzzy matching.
2. **FAQ** (`faq.yaml`): fixed answers for static knowledge.
3. **Rulebook** (`rulebook.yaml`, signed): **15 rules**. Each says what a condition means and its likely causes, and is marked `sourced` (from published knowledge) or `assumption` (a planning value, not an OEM limit). Examples: low temperature reduces range; high climate-control load reduces range; low tire pressure raises rolling resistance; battery over-temperature; cell imbalance with fault code P0A80; low 12 V with fault code P0AFA; four ADAS disengagement causes (camera obscured, lane markings unclear, driver override, system fault); events preceding a warning; battery health trend.
4. **Retrieval:** the SQL lookups, the rulebook search (keyword BM25 plus embeddings with `bge-small-en-v1.5`) and the events/logs lookup. Parallel retrieval exists but at our data size it gives almost nothing (about 1.04 times faster), so we do not claim it as a speed win.
5. **Verified answer first** (about 0.1 s): a template answer built from retrieved facts and triggered rules. It is always ready.
6. **Causes with calibrated effect sizes.** We calibrated how much temperature and heater use change energy per km using **real public trip data** (the Vehicle Energy Dataset, about a year of trips from real vehicles). Temperature and heater explain only about **31%** of the real change, and our answer states the unexplained share. The fake-data generator was also corrected because it exaggerated the temperature effect by about 1.5 times; after the fix it is -2.7% per degree C against -2.3% in the real data. **Careful wording:** these are evidence-based explanations from a regression, not proven causes.
7. **Guards:** numbers, dates, units and causes are checked against the supplied facts; invented years, shares and causes are rejected. A check catches reassurance such as "cooling is working properly" when the data shows a fault, and wrong event order ("warning before its cause").
8. **Text safety:** event and log text is sanitised before it becomes a fact (prompt-injection test: 8 of 24 answers leaked an injected claim before, 0 after).
9. **AI rewrite (optional, OFF in PIP3):** PIP2 could ask a model to rewrite the verified answer in nicer words. Our tests showed the 0.5B model adds claims the data does not state (an unsupported "Yes, ...", advice, a wrong unit), so we recommend it stays **off**. PIP3 calls the back end with the rewrite off, so the verified text is the answer.
10. **Other features that exist:** proactive alerts (`proactive.py`), unit conversion km/miles and C/F (`units.py`), stuck-sensor and data-gap flags (`datatrust.py`), signed rulebook updates with rollback (`rulebook_update.py`).

### The presentation layer (`pip3_answer.py`)
Yes/No first where it fits, plain wording instead of jargon, and a **stored-data note** ("based on data up to ..."). 9 of 9 wording checks pass; on 100 test questions the layer changed 18 answers, only by a headline, the time note or two jargon phrases, never by changing verified facts.

---

## 7. The AI model: what, why and how

**Used model:** Qwen2.5-0.5B-Instruct, **fine-tuned with LoRA** (a light way to teach a model a narrow job), converted to an **8-bit GGUF file (531 MB)** and run by Ollama as `vehicle-reader-v2b`.

**Its job:** read a question and fill a small form: topic, statistic (latest/average/highest/lowest) and time. A form is much easier for a small model than free writing, and it cannot make up facts.

**Why 0.5B and not bigger?** PIP2's model comparison (6 models) picked Qwen2.5-1.5B (best accuracy), but on the Raspberry Pi it needs about 2.35 GB with the operating system, which does **not** fit 2 GB, while the 0.5B needs about 1.7 GB, which fits. After fine-tuning, the 0.5B reads questions about as well as the 1.5B (it was compared on the same test sets).

**Model comparison (PIP2, 25 questions, 2 threads):** qwen2.5:1.5b 0.93, gemma3:1b 0.91, qwen3:1.7b 0.90, phi3:mini 0.85, qwen2.5:0.5b 0.81 (with guard), llama3.2:1b 0.68. No model wrote an answer in under 2 seconds on 2 threads, which is why the verified answer comes first and the model is not on the answer path.

**Training (three versions, separate folders):**
- **v1:** 1,977 synthetic rows (seeds, variants, model paraphrases), 2 epochs, 153 minutes on CPU.
- **v2a:** continued from v1 with 1,830 rows including public data (MASSIVE and CLINC150 everyday requests as "not about the car", NHTSA vehicle complaints, plus "no data" examples).
- **v2b:** trained from the base model on 2,944 rows. **v2b is the one used and tested on the Pi.**
- Test sets were kept out of training (the test partitions of the public sets, the 100 pasted questions, earlier sets), and themes that mirror the test set were deliberately not trained.

**A new model never replaces the old one directly:** it goes in a new folder and is promoted only after the test sets.

---

## 8. Results (what we measured)

**Tip for the deck: use the Raspberry Pi results. They are the cleanest.**

### 8.1 On a Raspberry Pi 5 (2026-10-19), the headline result
Pi 5 (8 GB), Raspberry Pi OS 64-bit, the assistant pinned to **2 cores** with a **2 GB cap**, 300 questions (mix of our sets and held-out real public data).

| | Without the reader | With the reader (real setup) |
|---|---|---|
| Correct / asked / wrong | 214 / 69 / 17 | **257 / 24 / 19** (86% / 8% / 6%) |
| Median time | 0.39 s | 0.46 s |
| Under 2 seconds | 100% | 95% |

- Common questions that do not need the reader (235 of 300): **median 0.38 s, all under 2 s**.
- Questions that used the reader (65): median 1.8 s, 77% under 2 s. By the team leader's rule, only common, short questions must meet 2 seconds; accuracy comes first for long or unclear ones.
- Short questions (12 words or fewer, 227): 97% under 2 s; 194 of the 208 answered (not asked) were correct.
- **Memory:** assistant about 617 MB + reader about 703 MB = **about 1.3 GB**; the whole machine in use peaked at 1.7 GB (OS included), under 2 GB.
- Startup 11 s; reader load 2.6 s. No throttling; 68.6 C at the end.
- **CAN on a virtual bus: 1000 of 1000 frames decoded.** All wording and unit checks passed.

### 8.2 On the PC (accuracy progress), correct / asked / confidently wrong
| Test | PIP2 (before) | PIP3 final | Notes |
|---|---|---|---|
| 100 pasted questions | 61 / 18 / 21 | 89 / 5 / 6 | Tuned on while fixing, so somewhat optimistic |
| 40 fresh questions (set5) | 32 / 4 / 4 | 36 / 3 / 1 | Written before the rules; the cleanest set |
| 90 AI-written persona questions (set6) | 55 / 19 / 16 | 71 / 11 / 8 | Synthetic stress test; vocabulary widened after seeing it |
| 219 real public-data items | 95 / 104 / 20 | 188 / 20 / 11 | 150 everyday non-car requests (MASSIVE), 60 driver-assist complaints and 9 tire complaints (NHTSA) |
| Follow-up turns (25) | 19 | 23 | |

### 8.3 What these numbers do and do not mean
- The questions are **ours** (written by us or by AI), not real drivers'. We built a prompt to collect real questions from friends but no answers came back yet.
- The Pi 5 is **2-3 times faster** than the Cortex-A5x class named in the brief, so its times are a **best case**; on the target board the reader path would probably take 4-5 seconds. The fast path would still be well under 2 seconds.
- About **6% of answers are still wrong**: cause questions about things we do not record, long off-topic text answered with a car fact, and "average" answered with a different calculation.
- Several test sets were looked at while fixing, so their results are optimistic. The Pi test and set5 are the fairest.

### 8.4 Real-data checks (Task 3, Vehicle Energy Dataset)
We ran the assistant on about **1 year of real trips (3.0 million rows, 21 vehicles)** without problems. The real data corrected two things: a "highway share" rule that pointed the wrong way (removed), and the synthetic generator's temperature sensitivity (fixed). Rules for battery temperature, tires, 12 V, ADAS, fault codes and sequences could **not** be tested on real data because that dataset lacks those signals.

---

## 9. What we did NOT do (be honest about these)

1. **No real vehicle.** All vehicle data is simulated or replayed; the ECU side is simulated from our own database.
2. **No camera feeds, no QNX services, no real SOME/IP discovery.** SOME/IP is a simplified payload; UDS has no ISO-TP/DoIP transport; VHAL is replayed values.
3. **Real drivers' questions are not tested yet.** All test questions are ours or AI-written.
4. **The Pi 5 is faster than the target board.** Times on an A55-class board are estimates (about 2-3 times slower).
5. **About 6% wrong answers** remain; the recipe cache never hit in tests; the follow-up wrapper is not wired into the PIP3 front end.
6. **Speech input is untested** (design only). English only.
7. **Retention policy** (rolling window) and key custody/deletion are designed, not built. Fleet rollout of rulebook updates is not built.
8. **Safety isolation is process-level on a PC** (5 checks pass: read-only data connection, hostile text cannot change data, no route to an actuator, no network/process spawn while answering, fault containment). A real vehicle needs OS-level separation (separate user, read-only mount or one-way gateway, hypervisor/ASIL partition).
9. **Causal claims are limited.** The effect sizes explain about 31% of real change; we state the unexplained share.
10. **A 4-bit model file was not produced** (the 8-bit file is used).

If a judge asks about any of these, say so plainly. Honest limits are better than a claim that falls apart.

---

## 10. How we got here (short history)

| Date (2026) | Step |
|---|---|
| Oct 9 | The team leader proposes a rulebook of sensor problems for the RAG; first pipeline PIP1 (SQLite + vector DB + small model). |
| Oct 12 | PIP2: hybrid RAG with cache, FAQ, adaptive routing, parallel retrieval and feedback. Six models compared; synthetic 28-day data built. |
| Oct 13-14 | Tasks 1-3: speed work (verified answer first), understanding work (lexicon, clarification, follow-ups), real-data test on the Vehicle Energy Dataset, then fixes (3b), data trust and security. First independent questions from two people (35% passed at first; later fixed). |
| Oct 15 | PIP2 tested on a Raspberry Pi 5 (common answers about 86 ms). |
| Oct 16 | "Waves" of understanding changes tried, then reverted at the team leader's request. Go back to the small-model router. PIP3 designed (design 1 before retrieval, design 2 after). First fine-tuning started. |
| Oct 17 | Fine-tune runs (v1, v2a, v2b); tests on 100 pasted questions and real public data. |
| Oct 18 | Domain gate, battery cues, no-data and navigation rules; data collection layer; end-to-end app; add-only update tools; Pi package built. |
| Oct 19 | PIP3 tested on the Raspberry Pi 5 (300 questions); one-slide submission built. |
| Oct 20 | This documentation pack. |

---

## 11. Where everything is (project folder `Tata Elxi/`)

| What | Where |
|---|---|
| Master record and index | `docs/PROJECT_RECORD.md`, `docs/00_INDEX.md` |
| Pipeline write-ups and results | `docs/pipelines/` (`PIP1_pipeline.md`, `PIP2_pipeline.md`, `PIP2_issues.md`, `PIP3_results.md`, `PIP3_final_results.md`) |
| Task plans and results | `docs/tasks_and_results/` |
| Data collection design | `docs/data_collection/INGESTION_design.md` |
| Raspberry Pi guide, review and raw results | `docs/raspberry_pi_tests/` |
| The team leader's suggestions, who proposed what | `docs/USER_SUGGESTIONS.md` |
| Back end (PIP2) | `pip2_build/` (`vehicle_rag.py`, `rulebook.yaml`, `faq.yaml`, `lexicon.yaml`, `data/vehicle.db`) |
| Front end (PIP3), training, tests | `pip3_build/` (`pip3.py`, `pip3_guard.py`, `pip3_single.py`, `pip3_answer.py`, `pip3_app.py`, `pip3_dialog.py`, test sets, `models/`) |
| Data collection layer | `ingest_build/` |
| Raspberry Pi package and guide | `Raspberry Pi/PIP3/` (`pi3_bundle.zip`, `pi3_model/`, `PI3_GUIDE.md`) |
| Submission slide and its builder | `submission/` |
| Case study and template | `case_study/` (the case study PDF, the slide template, the original organizer package) |
| Research papers | `research/` |
| Full readable chat logs | `chat_history/` (`chat_logs/`, `chat_logs_full/`, `CHAT_FULL_this_conversation.md`, `export_chat_logs.py`) |
| This pack and its zip | `team_pack/`, `share/HackPulse_team_pack.zip` |

**How to rerun the checks (on the PC):** `python pip2_build/run_all_checks.py` runs the PIP2 regression checks; `python pip3_build/tests_pip3.py` runs the PIP3 wording checks. **Never share `private_do_not_share/dev_signing_keys/`** (the private key for signing the rulebook).

---

## 12. Using this for the deck

- Read `04_DECK_GUIDE.md`: it has the Round 1 rules, ready-made slide text, the numbers you may quote, and a 10-slide outline for Round 2.
- Use `03_KEY_NUMBERS.md` for every number and its caveat. **Never quote a number that is not in that file.**
- Use the pictures in `diagrams/` and the architecture in `02_ARCHITECTURE.md`.
- The idea becomes the property of Tata Elxsi once submitted, so describe the approach and results, not every internal detail.
