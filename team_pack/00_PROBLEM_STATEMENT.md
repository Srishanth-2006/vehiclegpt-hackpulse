# The problem statement: Case Study 5, explained in plain words

**Official title:** Natural Language Vehicle Information using On-Device SLM or LLM ("VehicleGPT").
**Organizer:** Tata Elxsi, TELIPORT Season 4 ("Script your future").
**The original document** is in this pack: `case_study/Case Study 5_TBU_Vehicle Information using On-Device SLM or LLM.pdf` (3 pages). This file explains what it says, so every teammate can read it quickly. If this file and the PDF ever differ, the PDF is right.

---

## 1. The idea in one paragraph

A modern car (a "software-defined vehicle") produces a huge amount of data every second: battery, temperature, speed, warnings, driver-assistance events, logs and more. Today an engineer needs special tools to dig through it. The organizers want a **small AI language model that lives inside the car**, continuously takes in this data, and lets a driver or a service engineer simply **ask questions in plain language** and get a clear, correct answer, with no internet connection needed.

## 2. What the assistant should be able to do

It should act as an intelligent vehicle assistant that can:
- **understand** the user's question,
- **retrieve** the relevant vehicle information,
- **identify trends and anomalies**,
- **present understandable explanations**,
- all **without cloud connectivity**.

**Example questions given in the document:**
1. "Why has my driving range reduced over the last two weeks?"
2. "When did fuel efficiency show the largest drop?"
3. "Show all ADAS disengagement events from yesterday."
4. "What happened before the battery overheating warning?"
5. "Compare energy consumption between city and highway driving."

Notice the kinds of question: a **why** question (causes), a **when** question (finding an event in history), a **show all** question (searching events), a **what happened before** question (sequence of events) and a **compare** question (analytics).

## 3. The challenge: three things you must explain

1. **Scenarios:** how will different driving situations and error sequences be **recreated** (for example with CARLA or another driving simulator, or with simulated or recorded data)?
2. **Vehicle data collection:** how will the system **collect and store** vehicle information from CAN / CAN-FD, SOME/IP services, Android Vehicle HAL, QNX services/logs, ADAS, camera feeds and diagnostic logs?
3. **Retention:** how will **real-time and historical data** be kept for analysis?

## 4. The five constraints (the hard rules)

| # | Constraint | Exact wording in the document |
|---|---|---|
| 1 | No cloud | "The solution must operate without cloud dependency." |
| 2 | Small hardware | "about 2 GB RAM, about 2 ARM A5x cores." Automotive-grade ARM boards, a Raspberry Pi 4 or 5 (with AI HAT), an ARM virtual environment such as Cuttlefish or QEMU, or AWS Graviton may be used to **demonstrate** it. |
| 3 | Speed | "Response time under 2 seconds for common queries." |
| 4 | History | "Historical vehicle data should be searchable for at least several weeks." |
| 5 | Safety | "Vehicle safety-critical functions must remain isolated from the AI system." |

## 5. What you must hand in (the "Expected Output")

A **high-level system architecture and key components (hardware and software)**, with **engineering justification** and reasoning for the AI model, the operating system, the architecture choices and the communication protocols. Seven parts:
1. High-level system architecture
2. Vehicle data collection strategy
3. SLM/LLM selection rationale
4. Search and retrieval workflow
5. Historical data storage approach
6. Edge deployment architecture
7. User interaction design

## 6. How you are judged (the evaluation criteria)

| Area | What the judges look at |
|---|---|
| **System architecture** | Completeness of hardware and software components, and the logical integration of the simulation and the interface to the user |
| **AI capability** | Understanding natural-language vehicle questions; accuracy of responses and summaries |
| **Data integration** | Support for multiple automotive protocols and data sources |
| **Search and analytics** | Finding historical events, trends and anomalies; explaining the causes behind observed vehicle behaviour |
| **Edge performance** | Memory footprint; query latency; scalability from a reference board / Raspberry Pi / virtual machine to a vehicle HPC (high-performance computer) |
| **Privacy and security** | Local-only processing; protection of vehicle and driver data |
| **Innovation and practicality** | Ease of deployment in production vehicles; value for drivers, service engineers, fleet operators and validation teams |

## 7. What the problem does NOT ask for (our reading of the document; it does not say this in words)
- It does **not** ask for an assistant that knows every vehicle parameter. It asks for a **practical, well-reasoned design** that works for the data available and can be explained and defended.
- It does **not** require a real vehicle. Simulated or recorded data is allowed; what matters is how the scenarios are recreated and the data collected and stored.
- It does **not** ask for a polished product. It asks for architecture plus justification, shown on a slide (Round 1) and later in a 10-slide deck (Round 2).

## 8. How our project answers it (short version)

| The document asks | Our answer | Where to read more |
|---|---|---|
| Understand natural-language questions | A front end with a domain gate, rules, several independent views and a small fine-tuned 0.5B model that fills a form; it asks a multiple-choice question when unsure | `01_PROJECT_DOCUMENTATION.md` part 5 |
| Retrieve relevant data, find trends, explain causes | A back end that answers only from verified stored data: signed rulebook, SQLite history, calibrated effect sizes | part 6 |
| Multiple protocols | Read-only collectors for CAN/CAN-FD, Android VHAL, SOME/IP, UDS fault codes and logs | part 4 |
| Recreate scenarios | A research-grounded generator for 28 days of scenarios (range loss in cold, battery over-temperature, cell imbalance, 12 V fault, ADAS disengagements) and simulated ECUs for the protocols | part 4 and `06_DESIGN_DECISIONS...` |
| No cloud, 2 GB, 2 cores | Everything local; about 1.3 GB in use on a Raspberry Pi 5 pinned to 2 cores | part 8 |
| Under 2 seconds | Verified answer first; model only when needed; median 0.38 s for common questions | part 8 |
| Weeks of history | 28 days searchable in the demo; also run on about a year of real trips offline | part 4 |
| Safety isolation | Read-only data path, no route to vehicle controls, five isolation checks pass (process level) | `02_ARCHITECTURE.md` part 7 |
| Privacy and security | Local only, signed rulebook updates, sanitised log text, optional encryption at rest | part 6 |

**What we do not cover (be honest):** camera feeds and QNX services are not ingested (camera state reaches us only as ADAS events); no real vehicle or CARLA was used; real drivers' questions are untested. See part 9 of `01_PROJECT_DOCUMENTATION.md`.

## 9. How the competition itself works (short)
Round 1 is a **one-slide** submission (PDF, under 5 MB, deadline **24 Oct 2026, 23:59 IST**); shortlisted teams then submit a **10-slide PPT** and, finally, present to Tata Elxsi leaders. Full rules, the file-name format, and our slide text are in `04_DECK_GUIDE.md`. The organizers' slide template is in `case_study/`.
