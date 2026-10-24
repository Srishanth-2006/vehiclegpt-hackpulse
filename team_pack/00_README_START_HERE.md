# HackPulse team pack: VehicleGPT (Case Study 5, TELIPORT Season 4)

Team HackPulse, Amrita Vishwa Vidyapeetham, Coimbatore. Team leader: Srishanth S. Pack written 2026-10-20.

This pack lets every teammate understand what we built and make slides without asking anyone. **Round 1 deadline: 24 Oct 2026, 23:59 IST.** Only the team leader uploads.

---

## The project in five minutes

**The task:** put a small AI model inside a car so a driver or service engineer can ask questions in plain English ("why did my range drop?") and get answers from the car's own data, with no cloud, about 2 GB RAM, 2 ARM cores, answers under 2 seconds for common questions, weeks of history, and safety functions kept isolated.

**Our idea (a careful librarian who never makes things up):**
1. Check the question is about the car at all (otherwise politely decline).
2. Work out exactly what is being asked: topic, statistic, time. Several independent checks vote. A small fine-tuned 0.5B model fills a form when they disagree; **it never writes the answer**.
3. If still unsure, **ask a multiple-choice question** or say "no data". Never guess.
4. Answer **only from stored, verified data** (a signed rulebook, FAQ and a local SQLite database), with causes from calibrated effect sizes, in plain words, Yes/No first, with a note when the data is stored.
5. A separate read-only layer collects data from CAN, Android VHAL, SOME/IP, UDS fault codes and logs. The assistant has no route to vehicle controls.

**What we measured on a Raspberry Pi 5 (2 cores, 300 of our own test questions):**
- Common questions: median **0.38 s**, all under 2 s.
- Memory: about **1.3 GB** (limit 2 GB).
- Accuracy: **86% correct**, 8% asked the driver to choose, 6% wrong.
- CAN on a virtual bus: 1000 of 1000 frames decoded.
- Caveats: the Pi 5 is faster than the target board (a best case); data is simulated; questions are ours, not real drivers'.

---

## What is in this pack

| File | What it is | Read it if you are... |
|---|---|---|
| `00_PROBLEM_STATEMENT.md` | **The case study explained in plain words**: what is asked, the constraints, what to hand in, how we are judged, and how our project answers each point | everyone (read this right after the summary above) |
| `README.md` | A detailed guide to **what each file says**, section by section, and which file to open for which job | everyone |
| `01_PROJECT_DOCUMENTATION.md` | **The main document**: problem, idea, pipeline with examples, every component, model, results, limits, history, file map | everyone (start here) |
| `02_ARCHITECTURE.md` | Architecture diagrams (Mermaid and plain text), data flow, requirement mapping, code map, safety checks | building the architecture slide |
| `03_KEY_NUMBERS.md` | Every number we may quote, its source and caveat; what not to quote | writing any slide with numbers |
| `04_DECK_GUIDE.md` | Round 1 and 2 rules, the text of our submitted slide, a 10-slide outline for Round 2, wording rules, upload checklist | making or editing the deck |
| `05_GLOSSARY_AND_JUDGE_QA.md` | Plain-word glossary and 18 likely judge questions with honest answers | preparing to present |
| `06_DESIGN_DECISIONS_AND_WHAT_WE_DROPPED.md` | Why each design decision was made, what we tried and dropped, mistakes fixed | answering "why did you do it this way?" |
| `case_study/` | The original **Case Study 5 PDF** and the organizers' **slide template** (PPTX) | checking the exact wording; starting a slide |
| `diagrams/` | `architecture_only.png`, `slide_pointwise_version.png`, `slide_architecture_version.png` | putting pictures in slides |
| `submission_files/` | The one-slide PDF and PPTX, the builder script, the alternative diagram version | seeing or rebuilding the submission |
| `code_snapshot/pi3_bundle.zip` | The code, data and tests (0.6 MB; no private keys) | reading the code |

**Reading order:** this page, then `01_PROJECT_DOCUMENTATION.md` parts 1-3, then whichever file matches your job.

**Not included (too large or private):** the model files (531 MB), the training data, the chat logs and the private signing key. (The case study PDF and the slide template **are** included, in `case_study/`.)

---

## Four ground rules for everything we write

1. **Only quote numbers from `03_KEY_NUMBERS.md`**, with their caveats.
2. **Say what is simulated.** The vehicle data is simulated; the questions are ours; the Pi 5 is a best case.
3. **The model understands; it never answers.** Do not describe it as writing answers.
4. **Do not claim** a real-vehicle test, camera or QNX support, 100% accuracy, or speeds on the real target board.

## How to view the diagrams
`02_ARCHITECTURE.md` uses Mermaid diagrams. They draw automatically on GitHub, in VS Code (Markdown preview with a Mermaid extension) and in Notion. If your viewer shows code instead, read the plain-text version under each diagram, or use the pictures in `diagrams/`.

## Quick facts for the cover and header
- Project: **VehicleGPT: a safety-first, on-device vehicle assistant**
- Case Study 5: Natural Language Vehicle Information using On-Device SLM/LLM
- Submission file name: `Srishanth_HackPulse_Amrita Vishwa Vidyapeetham Coimbatore`
