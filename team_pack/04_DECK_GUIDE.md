# Deck guide: how to build the TELIPORT slides yourself

For teammates who want to make or improve the presentation. Everything here is based on the portal text, the case study PDF and our results.

---

## 1. The competition rules for the slides

| Round | What to submit | Dates (IST) |
|---|---|---|
| **Round 1: Idea Submission** (the one we are in) | **1-slide** submission, PDF format (.ppt, .pptx and .pdf are accepted), on ONE chosen problem statement (ours is Case Study 5). Top teams are shortlisted. | 23 Sep to **24 Oct 2026, 23:59** |
| **Round 2: Detailed Submission** (only if shortlisted) | **10-slide PPT** with an implementation roadmap, plus supporting multimedia or a prototype if any | 14 Nov to 13 Dec 2026, 23:59 |
| **Round 3: Grand Finale** | Present to Tata Elxsi senior leaders | To be announced |

**Submission rules (from the portal):**
- File type: .ppt / .pptx / .pdf. **File size under 5 MB.**
- **File name format:** `Leader's First Name_Team Name_Institute Name`. Ours: `Srishanth_HackPulse_Amrita Vishwa Vidyapeetham Coimbatore`.
- **Only the team leader can upload.** The leader can change the submission (Submission, then Change Submission) any time before the deadline. Submit early.
- Extra Excel sheets or details go in **annexures**. How annexures are attached is not explained in the text we have; check the upload page before adding anything, because the Round 1 rule says one slide.
- **Upon submission the idea becomes the exclusive property of Tata Elxsi.** So describe the approach and the results; do not put internal code or word lists on the slide.
- Teams are 2-3 members from the same college.

---

## 2. What the slide must show (from the case study)

The **7 expected outputs**, each of which should be visible on the slide:
1. High-level system architecture (hardware and software)
2. Vehicle data collection strategy
3. SLM/LLM selection rationale
4. Search and retrieval workflow
5. Historical data storage approach
6. Edge deployment architecture
7. User interaction design

with engineering justification for the AI model, OS, architecture and communication protocols.

The judges score: system architecture, AI capability, data integration, search and analytics (including explaining causes), edge performance, privacy and security, and innovation and practicality. Tick each one off.

**Hard limits to respect:** no cloud, about 2 GB RAM and 2 ARM cores, under 2 seconds for common questions, weeks of history, safety functions isolated.

---

## 3. Our submitted slide (version now in `submission/`)

Built on the organizers' template (`case_study/Teliport S4_Submission Template.pptx` in this pack). It has 10 numbered stages, each with two lines (input to output):

| # | Subheading | Line 1 | Line 2 |
|---|---|---|---|
| 1 | Input layer: vehicle data collection | Read-only collectors read CAN/CAN-FD, VHAL, SOME/IP, UDS faults and logs. | A simulated 28-day drive history stands in for a real car. |
| 2 | Storage layer: searchable history | One SQLite store holds telemetry, events, logs and findings. | 28 days stay searchable; the assistant can only read it, never write. |
| 3 | Domain gate and rules | A domain gate declines everyday requests (music, navigation) at once. | Topics with no recorded data get a clear "no data" reply. |
| 4 | Understanding: views and a 0.5B model | Rules, a classifier and a cache vote on the topic, statistic and time. | On a split vote a 0.5B model fills a form; it never writes the answer. |
| 5 | Confidence check | Cue words confirm tricky topics, e.g. battery temperature versus charge. | If still unsure, the driver gets a multiple-choice question, not a guess. |
| 6 | Retrieval and analytics | Verified rulebook and FAQ answers come first (0.1 s), then SQLite trends. | Causes use calibrated effect sizes from a signed per-car rulebook. |
| 7 | Answer layer: user interaction | Yes/No first, plain wording, and a note when the data is stored, not live. | Guards allow only numbers, dates and causes found in the data. |
| 8 | Edge deployment: measured on a Raspberry Pi 5 | 64-bit Linux, 2 cores: 0.38 s median for common questions, 1.3 GB memory. | 300 questions: 86% correct, 8% asked, 6% wrong (a best case, Pi 5). |
| 9 | Safety and privacy | No cloud calls; a read-only path with no route to vehicle actuators. | Five isolation checks pass (process level); collected data is untrusted. |
| 10 | Learning and updates | Knowledge files (FAQ, lexicon, signed rulebook) grow by adding only. | Updates never replace good entries, so accuracy does not regress. |

Header: title, "Case Study 5 | Team HackPulse | Amrita Vishwa Vidyapeetham, Coimbatore | Team leader: Srishanth S". Footer: "Value for drivers, service engineers, fleet operators and validation teams. Results use simulated data; the Pi 5 is faster than a Cortex-A5x board, so its timings are a best case."

A second design (architecture diagram on the whole slide) is in `submission/alt_diagram_version/`.

### Option being considered: diagram on the left, the 7 expected outputs on the right (2 points each)
Use the architecture picture from `diagrams/` (or redraw from `02_ARCHITECTURE.md`) on the left, and on the right:

1. **High-level system architecture**: Front end understands the question; back end answers from stored data. Collectors fill one SQLite store; no route to vehicle controls.
2. **Vehicle data collection strategy**: Read-only collectors for CAN/CAN-FD, VHAL, SOME/IP, UDS faults and logs. Simulated ECUs and a 28-day history recreate drives and fault sequences.
3. **SLM selection rationale**: Qwen2.5-0.5B, LoRA fine-tuned, 8-bit (531 MB): fits the 2 GB limit. It only fills a form, so a small model suffices; the 1.5B was too heavy.
4. **Search and retrieval workflow**: Verified rulebook and FAQ answers first (0.1 s), then SQLite lookups. Trends and causes come from calibrated effect sizes in a signed rulebook.
5. **Historical data storage approach**: One SQLite store (telemetry, events, logs, findings); 28 days searchable. The assistant reads only; new knowledge is added, never overwritten.
6. **Edge deployment architecture**: 64-bit Linux, no cloud: 1.3 GB in use against the 2 GB limit. Pi 5, 2 cores: 0.38 s median for common questions (a best case).
7. **User interaction design**: Plain questions in; Yes/No first, plain words, and a stored-data note. Unsure or off-topic: it asks a choice or declines. 86% correct on 300 tests.

---

## 4. How to make the slide yourself (the practical steps)

1. **Start from the organizers' template** (`case_study/Teliport S4_Submission Template.pptx` in this pack). It has 2 slides: a cover and a content slide with the TELIPORT and Tata Elxsi logos. For Round 1 we kept only the content slide, as "1-slide" says. Check the portal if the cover is also needed.
2. **Pick the content** from section 3 above. One idea per block, two short lines each. Do not shrink text below about 11 pt on a one-slide submission; cut words instead.
3. **Add a picture** of the architecture if there is room (the pictures in `diagrams/`).
4. **Export to PDF** (PowerPoint: File, Save As, PDF) and check the size is under 5 MB (ours is about 0.24 MB).
5. **Check it zoomed out**: can a judge read it in about a minute?
6. **Name the file** exactly as the portal asks, and let the **team leader upload** it, well before 24 Oct 23:59.

**Rebuild with code (optional):** `submission/build_slide.py` uses python-pptx. Install with `pip install python-pptx lxml`, then run `python submission_files/build_slide.py` from the pack folder (it finds the template in `case_study/` by itself). Change the team details at the top (`LEADER`, `LEADER_FIRST`, `TEAM`, `COLLEGE`) if a spelling needs fixing.

---

## 5. Suggested outline for the Round 2 deck (10 slides, only if shortlisted)

These are suggestions. Each slide has one message.

| Slide | Message | Content (from this pack) |
|---|---|---|
| 1 | Title | VehicleGPT, team, college, case study 5 |
| 2 | The problem and the limits | Section 1 of the documentation: questions to answer; no cloud, 2 GB, 2 cores, under 2 s, weeks of history, safety isolated |
| 3 | Our idea | "A careful librarian that never makes things up": understand first, answer only from stored data, ask when unsure (7 design rules) |
| 4 | Architecture | The big diagram (`02_ARCHITECTURE.md` section 1) |
| 5 | Data collection and storage | The collection layer table, 28-day SQLite store, protocols, simulated ECUs, test results |
| 6 | Understanding the question | Gate, rules, views, 0.5B form-filling reader, cue checks, multiple choice; why a small model is enough |
| 7 | Search, analytics and causes | Verified answer first, rulebook (15 rules), calibrated effect sizes and the stated unexplained share, example answers |
| 8 | Results on the edge | The Pi 5 table, the memory figure, accuracy; the honest caveats |
| 9 | Safety, privacy and practicality | 5 isolation checks, read-only data path, signed rulebook updates, add-only knowledge, value for drivers/engineers/fleets/validation teams |
| 10 | Roadmap and limits | What we did not do (camera, real vehicle, real drivers' questions, A55 timing); next steps: real CAN data, real driver questions, wire follow-ups into the front end, retention policy, OS-level isolation, fleet rulebook updates |

**Implementation roadmap ideas** (the portal asks for one in Round 2): (1) test on a real vehicle or CARLA-driven simulation; (2) collect real drivers' questions and retrain the reader; (3) add camera/ADAS metadata ingestion; (4) OS-level isolation (separate user, read-only mount or gateway, hypervisor partition); (5) retention and deletion controls, key custody; (6) fleet rollout of signed rulebook updates; (7) speech input.

---

## 6. Wording rules for the deck

**Do say:**
- "Measured on a Raspberry Pi 5 limited to 2 cores" and "a best case, because the Pi 5 is faster than the target board".
- "Our test questions" and "simulated data" where that is the case.
- "The model understands the question and never writes the answer."
- "Asks or declines instead of guessing."

**Do not say:**
- "Tested on a real vehicle" (it was not).
- "100% accurate" (about 6% of answers were wrong in the Pi test).
- That camera feeds or QNX are supported (they are not).
- That the effect sizes prove causes (they explain about 31% and come from a regression).
- That the recipe cache speeds things up (no hit so far).
- Any speed on the real target board (not measured).

---

## 7. Checklist before the leader uploads

- [ ] One slide only (Round 1). Cover included only if the portal wants it.
- [ ] All 7 expected outputs visible (architecture, data collection, model rationale, retrieval workflow, storage, edge deployment, user interaction).
- [ ] The criteria are covered: architecture, AI capability, data integration, search/analytics/causes, edge performance, privacy/security, innovation/practicality.
- [ ] Every number is in `03_KEY_NUMBERS.md` and carries its caveat.
- [ ] Team details correct: Srishanth S (leader), HackPulse, Amrita Vishwa Vidyapeetham Coimbatore.
- [ ] File type PDF (or PPTX), **under 5 MB**.
- [ ] File name: `Srishanth_HackPulse_Amrita Vishwa Vidyapeetham Coimbatore`.
- [ ] Text readable zoomed out; no overflow; logos visible.
- [ ] No internal code or private keys shown (idea becomes Tata Elxsi's property).
- [ ] Uploaded by the team leader, well before **24 Oct 2026, 23:59 IST**.
