# README: what each file in this pack says

Team HackPulse, Amrita Vishwa Vidyapeetham, Coimbatore (leader: Srishanth S). Project: **VehicleGPT, a safety-first on-device vehicle assistant** for TELIPORT Season 4, Case Study 5. Pack written 2026-10-20.

This page tells you, file by file, **what is inside and what it says**, so you can open the right file straight away. The short project summary is in `00_README_START_HERE.md`.

## Which file for which job

| I want to... | Open |
|---|---|
| Know exactly what the organizers asked | `00_PROBLEM_STATEMENT.md` and `case_study/` (the original PDF) |
| Understand the whole project | `01_PROJECT_DOCUMENTATION.md` (start with parts 1-3) |
| Draw or explain the architecture | `02_ARCHITECTURE.md` and `diagrams/` |
| Write any number on a slide | `03_KEY_NUMBERS.md` |
| Make or edit the slides | `04_DECK_GUIDE.md`, `submission_files/` and the template in `case_study/` |
| Prepare to present or answer judges | `05_GLOSSARY_AND_JUDGE_QA.md` |
| Explain "why did you design it this way?" | `06_DESIGN_DECISIONS_AND_WHAT_WE_DROPPED.md` |
| Read the code | `code_snapshot/pi3_bundle.zip` |

---

## 00_PROBLEM_STATEMENT.md (about 1,000 words, 6 minutes)
**Says:** Case Study 5 in plain words. The idea (a small AI model inside the car answering questions from the car's data, with no cloud); the five example questions and what kind of question each is; the three things you must explain (scenarios, data collection, retention); the **five constraints** with the document's exact wording; the 7 expected outputs; the 7 judging criteria with what the judges look at; what the problem does *not* ask for (our reading); a table showing how our project answers each requirement; and a short note on how the three rounds work. The original PDF is in `case_study/`.

## 00_README_START_HERE.md (about 2 minutes)
**Says:** The project in five minutes: the task, our "careful librarian" idea in five steps, the headline Raspberry Pi results, a table of the pack, the reading order, four ground rules for everything we write, and the submission file name. **Read it first.**

## 01_PROJECT_DOCUMENTATION.md (the main document, about 4,300 words, 30 minutes)
**Says**, section by section:
- **1. The problem we were given:** what Case Study 5 asks, the example questions, the 5 constraints (no cloud, about 2 GB and 2 ARM cores, under 2 seconds, weeks of history, safety isolated), the judging criteria and the 7 expected outputs.
- **2. Our idea in plain words:** the librarian picture and the **seven design rules** (the model understands but does not answer; understand first then fetch; ask or decline instead of guessing; one message is one question; the cache stores "how to fetch"; knowledge files only grow by adding; accuracy before speed).
- **3. The pipeline step by step:** a 12-step walk-through of one real question, plus three more examples (off-topic request, unclear question, a topic we have no data for).
- **4. The data side:** the five read-only collectors (CAN, VHAL, SOME/IP, UDS, logs), how they were tested (9,060 of 9,060 rows rebuilt), the SQLite store with 28 days of data, retention, append-only growth, and the limits.
- **5. The front end in detail:** domain gate, fixed rules, views, recipe cache, the 0.5B reader, cue checks, multiple choice, follow-ups, and why a message is not split.
- **6. The back end in detail:** lexicon, FAQ, the 15-rule signed rulebook, retrieval, verified answer, causes with calibrated effect sizes (explaining about 31% of real change), guards, text safety, why the AI rewrite is off, and the presentation layer.
- **7. The AI model:** Qwen2.5-0.5B with LoRA fine-tuning in three versions (v1, v2a, v2b), 8-bit 531 MB file, why not the 1.5B, and the six-model comparison.
- **8. Results:** the Raspberry Pi 5 table (86% correct, 0.38 s median, about 1.3 GB), the PC accuracy progress, what the numbers do and do not mean, and the real-data check on about a year of trips.
- **9. What we did NOT do:** ten honest limits (no real vehicle, no camera or QNX, no real drivers' questions, Pi 5 is a best case, about 6% wrong, no speech, and more).
- **10. How we got here:** the dated history from 9 Oct to 20 Oct.
- **11. Where everything is:** the folder map and how to rerun the checks.
- **12. Using this for the deck:** which pack files to use.

## 02_ARCHITECTURE.md (about 1,600 words, 10 minutes)
**Says:** The architecture as diagrams you can copy:
- **1.** The whole system (front end, back end, data collection, knowledge files), as a Mermaid diagram and a plain-text version.
- **2.** How five different kinds of question travel through the system, with Pi timings.
- **3.** The data collection layer, protocol by protocol.
- **4.** A table mapping every case-study requirement to how we meet it and the evidence; **4b.** the deployment on the device (processes, model server, memory).
- **5.** How PIP1, PIP2 and PIP3 relate, and exactly what changed from the old PIP2 picture.
- **6.** The code file map.
- **7.** The five safety-isolation checks and their honest limit.

## 03_KEY_NUMBERS.md (about 1,450 words, 8 minutes)
**Says:** Every number we may quote, in tables with its **source and caveat**: **A** Raspberry Pi 5 results, **B** data and storage, **C** the model, **D** accuracy progress on the PC, **E** speed history, **F** safety and trust, and **G** a "do not quote" list (100% on tuned sets, speeds on the real target board, real-vehicle claims, the effect sizes as proven causes, a speed-up from the recipe cache). **Use this before writing any number.**

## 04_DECK_GUIDE.md (about 1,900 words, 10 minutes)
**Says:**
- **1.** The competition rules: Round 1 is one slide (PDF or PPT, under 5 MB, a fixed file name, only the leader uploads, deadline 24 Oct 2026 23:59 IST), Round 2 is a 10-slide PPT, and the idea becomes Tata Elxsi's property.
- **2.** What the slide must show: the 7 expected outputs and the judging criteria.
- **3.** The exact text of our submitted slide (10 two-line blocks), plus the draft "diagram on the left, 7 outputs on the right" content.
- **4.** Practical steps to build a slide, and how to rebuild ours with the script.
- **5.** A suggested 10-slide Round 2 outline with content and roadmap ideas.
- **6.** Wording rules (what to say and not to say) and **7.** a checklist before the leader uploads.

## 05_GLOSSARY_AND_JUDGE_QA.md (about 1,700 words, 10 minutes)
**Says:** **Part A** explains every technical term in plain words (vehicle and protocol words, AI words, our own terms, measurement words). **Part B** gives 18 likely judge questions with honest answers: why a 0.5B model, how we stop made-up facts, how we meet 2 seconds, real vehicle or real questions, protocols, isolation, privacy, causes, learning from more data, accuracy, scaling, CARLA, weak points, what is unique, why SQLite, and who benefits.

## 06_DESIGN_DECISIONS_AND_WHAT_WE_DROPPED.md (about 1,100 words, 6 minutes)
**Says:** **A** fifteen decisions we kept, each with the reason and the result; **B** things we tried and dropped (the waves, own-first routing, sentence splitting, AI rewrite, parallel retrieval as a speed trick, the plain recipe cache, a trained no-data class, the highway rule, the 1.5B model, a 4-bit file); **C** mistakes we made and fixed; **D** open items for a future version. Most of the architecture came from the team leader's suggestions, and this file explains why.

---

## Folders

| Folder | What is in it |
|---|---|
| `case_study/` | `Case Study 5_TBU_Vehicle Information using On-Device SLM or LLM.pdf` (the original 3-page brief) and `Teliport S4_Submission Template.pptx` (the organizers' slide template: a cover slide and a content slide with the TELIPORT and Tata Elxsi logos). |
| `diagrams/` | `architecture_only.png` (the architecture picture without logos or text blocks), `slide_pointwise_version.png` (the submitted slide), `slide_architecture_version.png` (the alternative diagram slide). 2560x1440 or cropped from it. |
| `submission_files/` | The one-slide **PDF and PPTX** named for the portal (`Srishanth_HackPulse_Amrita Vishwa Vidyapeetham Coimbatore`), `build_slide.py` that rebuilds it, and `alt_diagram_version/` with the diagram version of the slide and its script. |
| `code_snapshot/` | `pi3_bundle.zip`: the PIP2 back end and PIP3 front end code, test sets, the demo database and the Raspberry Pi test scripts (0.6 MB; no private keys; the 531 MB model file is not included). |

## What is not in the pack
The model files (531 MB), the training data, the chat history and the private signing key. The other four case studies from the organizer package (only Case Study 5 is relevant to us).

## Before you quote or present
1. Numbers only from `03_KEY_NUMBERS.md`, with their caveats.
2. Say what is simulated: the vehicle data, and our own test questions.
3. The Raspberry Pi 5 results are a best case, because the Pi 5 is faster than the target board.
4. The model understands the question; it never writes the answer.
