# Architecture of VehicleGPT (PIP3 front end + PIP2 back end)

Diagrams below are written in **Mermaid** (they draw themselves in GitHub, VS Code with a Markdown preview extension, Notion and many other viewers). Every diagram also has a plain-text version, so you can still read it anywhere. Ready-made pictures are in `diagrams/`.

---

## 1. The whole system in one picture

```mermaid
flowchart TD
    Q["Driver or service engineer asks a question"] --> G

    subgraph FE["PIP3 FRONT END: understand the question"]
        G["1 Domain gate<br/>about the car?"] --> R["2 Fixed rules<br/>nav, shop, no-data, plain values"]
        R --> V["3 Views vote<br/>keywords, classifier, cache"]
        V -->|"views agree: fast path 0.38 s"| C
        V -->|"views disagree"| M["0.5B reader<br/>fills a form: topic, statistic, time"]
        M --> C["4 Cue checks<br/>battery and compare topics"]
        C --> K{"5 Confident?"}
    end

    G -->|"not about the car"| X1["Polite decline"]
    R -->|"unrecorded topic"| X2["'No data' reply"]
    K -->|"no"| X3["Ask a multiple-choice question<br/>or decline"]
    K -->|"yes"| B1

    subgraph BE["PIP2 BACK END: answer from stored data only"]
        B1["Verified answer<br/>rulebook + FAQ, about 0.1 s"] --> B2["Fetch stored data<br/>SQLite"]
        B2 --> B3["Causes and trends<br/>calibrated effect sizes"]
        B3 --> B4["Guards<br/>only stored facts allowed"]
        B4 --> P["Presentation layer<br/>Yes/No first, plain words, time note"]
    end

    P --> A["Answer to the driver"]

    subgraph DATA["DATA COLLECTION: runs separately, read-only"]
        E["Vehicle ECUs / simulators"] --> CL["Collectors<br/>CAN, VHAL, SOME/IP, UDS, logs"]
        CL --> DB[("SQLite store<br/>telemetry, events, logs, findings")]
    end

    DB --> B2

    subgraph KF["KNOWLEDGE FILES: grow by adding only"]
        L["Lexicon"]
        F["FAQ"]
        RB["Signed per-car rulebook"]
    end

    KF -.-> B1
    KF -.-> V
```

**Plain-text version**

```text
Question
  -> [1 Domain gate] ---- not about the car ----> polite decline
  -> [2 Fixed rules] ---- no recorded data -----> "no data" reply
  -> [3 Views vote: keywords, classifier, cache]
        agree    -> fast path (about 0.38 s)
        disagree -> [0.5B reader fills a form: topic, statistic, time]
  -> [4 Cue checks: battery and compare]
  -> [5 Confident?] -- no --> multiple-choice question or decline
        yes
  -> PIP2 back end
       [Verified answer: rulebook + FAQ (0.1 s)]
       [Fetch stored data from SQLite]
       [Causes and trends: calibrated effect sizes]
       [Guards: only stored facts]
       [Presentation: Yes/No first, plain words, "stored data" note]
  -> Answer

Data collection (separate, read-only):
  ECUs / simulators -> collectors (CAN, VHAL, SOME/IP, UDS, logs) -> SQLite
Knowledge files (add-only): lexicon, FAQ, signed rulebook
```

---

## 2. What happens to different kinds of questions

```mermaid
flowchart LR
    A["'What is my battery percentage?'"] --> A1["gate passes, value rule"] --> A2["instant value from SQLite"]
    B["'Why did that warning disappear?'"] --> B1["views disagree, reader fills form"] --> B2["fault-code log, then explanation"]
    C["'How was my battery today?'"] --> C1["topic unclear"] --> C2["multiple-choice question"]
    D["'Play some music'"] --> D1["domain gate"] --> D2["declined"]
    E["'How much did charging cost?'"] --> E1["no-data list"] --> E2["'I don't have that data'"]
```

| Question | Route | Time on the Pi 5 |
|---|---|---|
| "What is my battery percentage?" | gate, value rule, SQLite | about 0.4 s |
| "Why did that warning disappear after I restarted the car?" | views disagree, reader, fault log | about 1.8 s |
| "How was my battery today?" | unclear topic, multiple-choice | asks |
| "Play some music" | domain gate | declined at once |
| "How much did charging cost?" | no-data list | "no data" at once |

---

## 3. The data collection layer

```mermaid
flowchart LR
    subgraph SRC["Vehicle data sources"]
        S1["CAN / CAN-FD"]
        S2["Android Vehicle HAL"]
        S3["SOME/IP"]
        S4["UDS fault codes"]
        S5["System logs"]
    end
    S1 --> D1["python-can + cantools<br/>DBC: 5 messages, 15 signals"]
    S2 --> D2["Property IDs (AOSP):<br/>outside temp, tire pressure"]
    S3 --> D3["16-byte header codec<br/>ADAS, battery, OTA, system events"]
    S4 --> D4["0x19 ReadDTCInformation<br/>fault codes + freeze frame"]
    S5 --> D5["Text line parser"]
    D1 --> T["telemetry"]
    D2 --> T
    D3 --> EV["events"]
    D4 --> EV
    D5 --> LG["logs"]
    T --> DB[("SQLite")]
    EV --> DB
    LG --> DB
    DB --> FD["findings<br/>(built by the rule engine)"]
```

- Collectors **only listen**. No code path writes to a vehicle network.
- Unknown or malformed frames are counted, never fatal.
- Tested with simulated ECUs: 9,060 of 9,060 telemetry rows rebuilt exactly; assistant answers identical on both databases for 144 of 144 questions; 1000 of 1000 CAN frames on a virtual bus on the Pi.
- Not built or tested: camera feeds, real QNX, a real car.

---

## 4. Where each case-study requirement is met

| Case study requirement | How we meet it | Evidence |
|---|---|---|
| No cloud | Everything runs locally (Ollama, SQLite, local embedding model); the isolation test saw no network connection leaving the device while answering (the model server is on the same machine) | isolation check 4 |
| About 2 GB RAM, 2 ARM cores | 0.5B 8-bit model (531 MB); assistant about 617 MB + model about 703 MB = about 1.3 GB | Pi 5, 2 cores pinned: whole machine peak 1.70 GB |
| Under 2 s for common queries | Verified answer first; model only when needed | median 0.38 s, 100% under 2 s on the fast path (Pi 5) |
| Weeks of history searchable | SQLite with 28 days (9,060 readings) in the demo; also ran on about a year of real trips offline | demo data and real-data check |
| Safety isolation | Read-only data path, no route to actuators, fault containment | 5 isolation checks pass (process level) |
| Multiple protocols | CAN/CAN-FD, Android VHAL, SOME/IP, UDS, logs | round-trip tests |
| Understand natural language | Gate, rules, views, fine-tuned reader, cue checks, multiple choice | 86% correct on 300 Pi questions (our sets) |
| Explain causes | Signed rulebook with calibrated effect sizes; states the unexplained share | calibrated on real trips; explains about 31% |
| Privacy and security | Local only; signed rulebook updates; sanitised log text; untrusted data; optional AES-256-GCM at rest | tests in `pip2_build` |
| Scalability to a vehicle computer | Same design; bigger model or longer history on bigger hardware | claimed, not measured |

---

## 4b. Deployment on the device

```mermaid
flowchart TB
    subgraph DEV["Raspberry Pi 5 (stand-in for the in-vehicle computer), 64-bit Linux, no cloud"]
        subgraph PROC["Assistant process (about 617 MB, pinned to 2 cores)"]
            APP["PIP3 front end + PIP2 back end<br/>Python"]
            EMB["Embedding model bge-small-en-v1.5"]
        end
        subgraph SRV["Model server: Ollama (about 703 MB)"]
            MOD["vehicle-reader-v2b<br/>Qwen2.5-0.5B, LoRA, 8-bit GGUF, 531 MB"]
        end
        DB2[("SQLite store")]
        KF2["Lexicon, FAQ, signed rulebook"]
        APP --- EMB
        APP -->|"form-filling only"| MOD
        APP -->|"read-only"| DB2
        APP --- KF2
    end
    VEH["Vehicle networks and ECUs (safety-critical)"] -->|"read-only collectors"| DB2
```

---

## 5. How the three versions relate (PIP1, PIP2, PIP3)

| Version | What it is | Main change |
|---|---|---|
| **PIP1** | Base idea: SQLite + vector search + rulebook, all passed to a small model | The rulebook idea |
| **PIP2** | Hybrid RAG: cache, FAQ, adaptive router, parallel retrieval, feedback, verified answer first | Fast verified answers; guards; real-data calibration |
| **PIP3** | PIP2 back end + a new understanding front end | Small model moved from writing answers to filling a form; domain gate; cue checks; multiple choice; add-only updates |

What PIP3 changed compared with the old PIP2 picture:

| PIP2 stage | In PIP3 |
|---|---|
| Normalize (lexicon, fuzzy match) | Kept |
| Cache (repeat questions) | Off in PIP3 (`use_cache=False`); the recipe cache stores instructions, not answers, and has not yet produced a hit |
| FAQ | Kept |
| Router (rule-based intent) | **Replaced** by the PIP3 front end (this is the team leader's "small model as router" idea) |
| Parallel retrieval | Kept |
| Context builder | Kept |
| Verified answer | Kept, always first |
| AI rewrite by a model | **Off** in PIP3 (tests showed it adds unsupported claims) |
| Guard | Kept (matters if the rewrite is ever switched on) |
| Presentation layer | **New** |

---

## 6. File map of the code

```text
Tata Elxi/
  pip2_build/                  PIP2 back end
    vehicle_rag.py             main pipeline (retrieval, verified answer, guards)
    rulebook.yaml              15 rules (sourced or assumption)
    faq.yaml  lexicon.yaml     FAQ and word dictionary
    data/vehicle.db            28-day demo database (SQLite)
    rulebook_update.py         signed rulebook updates with rollback
    secure_store.py            optional AES-256-GCM store
    datatrust.py  units.py  proactive.py  isolation_demo.py
    run_all_checks.py          one-command regression checks
  pip3_build/                  PIP3 front end, training, tests
    pip3.py                    the router (gate, rules, views, reader, cue checks)
    pip3_guard.py              domain gate, battery cues, no-data list, rules
    pip3_single.py             one-message-one-query handling
    pip3_answer.py             presentation layer
    pip3_dialog.py             follow-ups
    pip3_app.py                end to end: front end -> back end -> presentation
    ft_reader.py ft_reader2.py training scripts (LoRA)
    models/                    v1, v2a, v2b, GGUF files (large)
    set4_100.json set5_40.json set6_standalone.json real_test.json  test sets
    lexicon_update.py          add-only lexicon updates with a regression gate
    pi3_run.py pi_can_test.py run_pi3_tests.sh   Raspberry Pi test
  ingest_build/                data collection layer (CAN, VHAL, SOME/IP, UDS, logs)
  Raspberry Pi/PIP3/           pi3_bundle.zip, pi3_model/, PI3_GUIDE.md
  submission/                  one-slide Round 1 deck and its builder
  team_pack/                   this pack (zip in share/)
  docs/                        all written documents (pipelines/, tasks_and_results/, data_collection/, raspberry_pi_tests/)
  case_study/                  the case study PDF, the slide template, the original organizer package
  research/                    research papers
  chat_history/                readable chat logs and the export script
  archive/                     older packages
  private_do_not_share/        the private signing key (never share)
```

---

## 7. Evidence that the safety isolation holds (5 checks, `pip2_build/isolation_demo.py`)

1. The assistant's data connection cannot write, delete or alter anything (plain and encrypted store).
2. Hostile text in questions cannot change data (SQL fragments, column names).
3. The runtime source has no route to a vehicle actuator: no serial/CAN/bus imports, no subprocess, no non-loopback URL.
4. While answering 30 imperative commands and 20 normal questions the process opens no network connection and starts no process, and every command is refused.
5. Fault containment: a simulated vehicle-side writer keeps writing on time while the assistant works hard, and keeps writing after the assistant process is killed or hangs.

**Honest limit:** this is process-level isolation on a PC. A real vehicle needs OS-enforced separation (a separate user, a read-only mount or a one-way gateway, resource quotas, a hypervisor or ASIL partition). The checks show the assistant needs nothing more than a read-only file and a text output.
