# Glossary and likely judge questions

## Part A: Glossary (plain words)

**Vehicle and protocols**
- **SDV (software-defined vehicle):** a car whose features are mostly controlled by software.
- **ECU:** a small computer in the car that controls one function (battery, brakes, doors...).
- **CAN / CAN-FD:** the main wired network that ECUs use to send short messages to each other. CAN-FD is the faster version.
- **DBC file:** a "dictionary" that says which bytes of a CAN message mean which signal (for example battery temperature).
- **Android Vehicle HAL (VHAL):** the layer in Android Automotive that gives apps car properties such as outside temperature or tire pressure.
- **SOME/IP:** a network protocol cars use to send events and services over Ethernet (for example ADAS events).
- **UDS (ISO 14229) and DTC:** the standard for reading diagnostics. A **DTC** is a fault code such as P0A80.
- **ADAS:** driver-assistance features such as lane keeping and adaptive cruise control.
- **QNX:** a real-time operating system used in many cars.
- **Telemetry:** the stream of sensor readings over time.
- **ASIL:** the automotive safety level scale; "ASIL partition" means a protected area for safety-critical software.

**AI words**
- **LLM / SLM:** a large / small language model, an AI that reads and writes text. We use a *small* one (0.5 billion parameters) so it fits a small device.
- **RAG (retrieval-augmented generation):** first look up relevant facts, then let a model use them. Our system uses retrieval but the model does not write the answer.
- **Embedding:** a way to turn a sentence into numbers so that sentences with similar meaning end up close together. Used for meaning-based matching.
- **Classifier:** a small trained matcher that picks a label (here, a topic) for a question.
- **Fine-tuning / LoRA:** teaching a model a narrow job with examples. LoRA does this cheaply by training a small add-on.
- **Quantization (8-bit):** shrinking a model's file by storing its numbers with fewer bits. Our model is 531 MB.
- **GGUF / Ollama:** a model file format and the local program that runs it on the device.
- **Hallucination:** when a model makes up facts. Our design avoids it by never letting the model write the answer.
- **Prompt injection:** hidden instructions in text (for example inside a log line) that try to trick a model. We clean log text before using it.
- **BM25:** a classic keyword search score.

**Our own terms**
- **PIP1 / PIP2 / PIP3:** our three pipeline versions. PIP3 = new understanding front end + the PIP2 back end.
- **Front end / back end:** the front end understands the question; the back end fetches data and builds the answer.
- **Domain gate:** the first check: is this message about the car?
- **Fixed rules:** simple always-on checks (navigation, no-data topics, plain value questions).
- **Views:** several independent opinions on the topic (keywords, classifier, cache, round-trip check).
- **Reader:** the fine-tuned 0.5B model that fills a form; it never writes the answer.
- **Cue checks:** extra words that must confirm tricky topics such as battery temperature versus battery charge.
- **Recipe cache:** remembers *how to fetch* for a kind of question, never answers or values.
- **Multiple-choice fallback:** when unsure we ask the driver to pick, instead of guessing.
- **Verified answer:** the answer built from stored data and the rulebook, always the first thing produced.
- **Rulebook:** our file of 15 rules (what a condition means and likely causes), signed so it cannot be changed unnoticed.
- **Lexicon:** our dictionary of words and phrases grouped by meaning.
- **Effect size (calibrated):** how much a factor such as temperature changes energy use per km, estimated from real trip data.
- **Unexplained share:** the part of a change that the known factors do not explain; we state it.
- **Guards:** checks that block numbers, dates, units or causes that are not in the data.
- **Add-only:** updates may add new knowledge but can never overwrite or delete good entries; a regression gate refuses harmful updates.
- **Presentation layer:** puts the answer in plain words, Yes/No first, with a "stored data" note.

**Measurement words**
- **Latency / median (p50) / p95:** how long an answer takes. p50 is the typical time; p95 is the time that 95% of answers beat.
- **Cortex-A5x vs A76:** families of ARM cores. A5x (the brief's target) is slower; the Raspberry Pi 5 has A76 cores, about 2-3 times faster.
- **Pinned to 2 cores / memory cap:** we forced the test to use only 2 cores and at most 2 GB, to mimic the target.
- **vcan (virtual CAN):** a software CAN bus on Linux for testing without a car.

---

## Part B: Likely judge questions, with honest answers

**1. Why a small 0.5B model?**
It must run on about 2 GB with 2 cores. The 1.5B model needs about 2.35 GB on the Pi with the operating system, so it does not fit; the 0.5B fits (about 1.3 GB for assistant plus model). The model only fills a form, which a small fine-tuned model does well.

**2. How do you stop the model from making things up?**
It never writes the answer. Answers come from verified rules and stored data, guards block any number, date, unit or cause not in the data, and when unsure we ask or decline. We tested model-written rewrites and they added unsupported claims, so we keep them off.

**3. How do you meet "under 2 seconds"?**
The common path does not call the model at all: median 0.38 s on a Raspberry Pi 5 limited to 2 cores, all under 2 s. The model is used for about 22% of questions (median 1.8 s). Our rule: common, short questions must be fast; for long or unclear ones accuracy comes first. The Pi 5 is faster than the target board, so we call it a best case.

**4. What if the question is unclear or the car has no such data?**
It asks a multiple-choice question (which includes "no data" and "not about the car") or gives a clear "I don't have that data". It never guesses.

**5. Did you test on a real vehicle or real driver questions?**
No. The vehicle data is simulated (28 days, plus a check on about a year of real trip data for energy rules), and the test questions are ours or AI-written. We have a prompt ready to collect real driver questions; it is the first item on our roadmap.

**6. Which protocols do you support?**
CAN/CAN-FD (DBC), Android Vehicle HAL, SOME/IP, UDS fault codes and system logs, round-trip tested with simulated ECUs (9,060 of 9,060 rows rebuilt; 1000 of 1000 CAN frames on a virtual bus on the Pi). Camera feeds and real QNX are not ingested; camera state arrives only as ADAS events.

**7. How do you keep safety-critical functions isolated?**
The assistant has a read-only path to the data and no route to vehicle controls (no bus or serial code, no subprocesses, no outside network). Five checks pass, including fault containment: a simulated vehicle-side writer keeps writing on time while the assistant is busy or killed. This is process-level on a PC; a real vehicle needs OS-level separation (separate user, read-only mount or one-way gateway, hypervisor), which is in our roadmap.

**8. What about privacy?**
Everything is local; no cloud. The rulebook is signed so it cannot be silently changed; collected data is treated as untrusted and log text is cleaned before use; an AES-256-GCM encrypted store option exists. Key custody and deletion rules are still open.

**9. Live data versus stored data?**
The recipe cache stores *how to fetch*, never values, so the data is read fresh each time. Answers that depend on "now" say the data is stored and show how recent it is.

**10. How does it explain causes?**
A rulebook of 15 rules plus effect sizes calibrated on real trip data (temperature and heater use). They explain about 31% of the real change, and we state the unexplained share. These are evidence-based explanations, not proven causes.

**11. Does it improve with more data?**
Yes, safely. New data is appended by an ingester that cannot change stored rows. Knowledge files (FAQ, lexicon, rulebook) grow by adding only; a regression gate runs our test sets and refuses an update that would change a previously correct answer. We have not built the learning log of unsure questions yet.

**12. How accurate is it?**
On the Raspberry Pi test (300 of our own questions): 86% correct, 8% asked the driver to choose, 6% wrong. Wrong answers are mostly cause questions about things we do not record, long off-topic text, and "average" calculated differently. On held-out public data it also refuses everyday non-car requests well.

**13. How does it scale to a vehicle computer or a fleet?**
The design is the same: a bigger model or longer history on stronger hardware, with the same read-only data path. We have not measured scaling. Fleet rollout of signed rulebook updates is designed but not built.

**14. Why not use CARLA?**
We used a research-grounded generator for 28 days of scenarios (range loss in the cold, battery over-temperature, cell imbalance, 12 V fault, ADAS disengagements) and simulated ECUs for the protocols. CARLA integration is a roadmap item.

**15. What are your weak points?**
About 6% wrong answers; no real vehicle or real driver questions; no camera feeds; English only and no speech input yet; Pi 5 timing is a best case; the recipe cache has not produced a hit yet; follow-ups are not wired into the new front end. We say this openly.

**16. What is unique?**
The small model *understands* but never *answers*; several independent checks must agree before any lookup; it asks or declines instead of guessing; the cache stores instructions not values; knowledge grows add-only; and it was measured on edge hardware. The building blocks are standard; the combination and the strictness for an in-vehicle assistant are ours.

**17. Why SQLite and not a vector database?**
Numbers and events are exact data, so they belong in plain tables. Embeddings are used only for meaning-based matching (the rulebook and the classifier), never for numbers.

**18. Who benefits?**
Drivers (plain answers), service engineers (history, fault codes, what happened before a warning), fleet operators (compare drives, trends) and validation teams (replay and search of logs).
