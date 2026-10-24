# Design decisions: why the project looks the way it does

Most of the architecture came from the **team leader's suggestions** (Srishanth S) during the build; the code, tests and measurements were built to test and implement those ideas. This file explains each decision, why it was taken, and what the result was. Useful if a judge asks "why did you do it this way?".

## A. Decisions we kept

| # | Decision | Why | Result |
|---|---|---|---|
| 1 | **A rulebook of sensor problems** (single sensors and combinations) as the core knowledge for the RAG | Facts and causes should live in data we can read and sign, not in model weights | 15 rules, each `sourced` or `assumption`; signed per car |
| 2 | **Verified answer first; the model is not on the answer path** | A model writing an answer took 4-17 s on 2 threads in every test | Common answers in about 0.1 s (PIP2) and a median of 0.38 s in PIP3 on a Pi 5 |
| 3 | **The small model is a router/reader that fills a form** (not a writer) | A form is easy for a small model and cannot invent facts; rule-based keyword mapping could not understand unusual wording | Fine-tuned 0.5B reader raised correct answers a lot (214 to 257 of 300 on the Pi) |
| 4 | **Understand before you fetch, with several independent views that must agree** | One wrong understanding sends the whole answer wrong; independent opinions are safer | Cut confident wrong answers (for example 21 to 6 on the 100 pasted questions) |
| 5 | **Ask a multiple-choice question when unsure** (with "no data" and "not about the car" options) | Better to ask than to guess | "Asked" cases are visible in every result table; the options still sometimes miss the right topic |
| 6 | **The cache stores how to fetch, not values** | So live data is always read fresh | Designed and tested for routing; it has not produced a hit yet, so do not claim a speed benefit |
| 7 | **One message is one question** (no splitting into sentences) | Splitting made some results worse (wrong answers 4 to 11 on one set) | Simpler and more reliable |
| 8 | **Domain gate and cue checks** | Everyday requests (music, weather) were answered with car topics, and the word "battery" alone picked the wrong battery topic | Non-car requests: wrong 8 to 2 of 150; battery confusion fixed on the tests |
| 9 | **Scope: satisfy what the available data supports, not every parameter** | A clear "no data" is better than a plausible guess | A no-data list (service, warranty, charging cost, GPS, fuel, ...) |
| 10 | **Accuracy before speed; only common crisp questions must be under 2 s** | Chasing time everywhere would cost accuracy | Reader questions take about 1.8 s; common questions about 0.4 s |
| 11 | **Knowledge files grow by adding only** (lexicon, FAQ, rulebook, stored data) | An update must never replace something that already works | Lexicon regression gate (18 checks), append-only ingester (10 checks), signed rulebook updates |
| 12 | **Honest evaluation**: separate test sets, accepted answers written before running, caveats stated | Avoid fooling ourselves by tuning on test sets | Results tables label which sets were looked at |
| 13 | **Fine-tune for generalisation, using public data** (MASSIVE, CLINC150, NHTSA) in two ways (v2a continued from v1, v2b from the base) | Avoid a model that only knows our own wording | Run B (v2b) is the one on the Pi |
| 14 | **Real-data validation before the hardware test** (Vehicle Energy Dataset) | Our synthetic data could be circular | Found and fixed a wrong-direction highway rule and an exaggerated temperature effect |
| 15 | **One local SQLite store, one read-only collection layer** | Simple, exact, local; collectors can only listen | 9,060 of 9,060 rows rebuilt from simulated traffic |

## B. Things we tried and dropped (be honest about these too)

| Tried | What happened | Decision |
|---|---|---|
| **"Waves" of understanding changes** (Wave 1) | Limited gain, and the pipeline was getting heavier | Reverted at the team leader's request; went back to the small-model router checkpoint |
| **Routing lists "own-first"** | Wrong answers rose from 11 to 21 | Reverted |
| **Splitting a message into sentences** | Sometimes made answers worse | Replaced by one-message-one-query |
| **AI rewrite of the verified answer** | The 0.5B model added unsupported "Yes" claims, advice and a wrong unit | Switched off; the verified text is the answer |
| **Parallel retrieval as a speed trick** | About 1.04 times faster at our data size | Kept as a hook, not claimed |
| **Plain embedding recipe cache** | Same-topic and different-topic similarity overlap, so the cache never hit | Open: needs real confirmed questions and a different key |
| **A trained "no data" class** | Did not generalise to themes it was not trained on | Replaced by a no-data word list plus a short-message rule |
| **A "highway share" rule for range** | Pointed the wrong way on real vehicles | Removed |
| **The 1.5B model for the Pi** | Needs about 2.35 GB with the OS, does not fit 2 GB | Use the fine-tuned 0.5B |
| **4-bit model file** | Could not be produced with the tools we had | 8-bit (531 MB) used |

## C. Mistakes we made and fixed (shows engineering honesty)
- The Pi setup package forgot to download the embedding model; the Pi run found it (fixed).
- The first Pi memory figure recorded 0 MB for the model because Ollama names it `...:latest`; fixed and re-measured.
- A guard counted time fragments as numbers; fixed with 7 unit tests.
- A first version of the no-data and value rules hurt long real complaints; limited to short messages.
- A first version of the domain gate refused normal engineer phrasing (logs, SOC, distance); vocabulary widened (set6 71 correct, 8 wrong).
- A simulator bug that read a fault value from the wrong number; fixed, round trip then 144 of 144.

## D. Open items (what a future version would do)
Real drivers' questions; real vehicle or CARLA-driven data; camera and ADAS metadata; wire follow-ups into the front end; learning log of unsure questions; retention and deletion controls; OS-level isolation; fleet rulebook updates; speech input and more languages; a 4-bit model; measuring on a Cortex-A5x-class board.
