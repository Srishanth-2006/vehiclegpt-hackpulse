# PIP2 — Rulebook-Grounded Hybrid RAG with Cache, FAQ, Adaptive Routing and Feedback

Builds on PIP1 (see PIP1_pipeline.md). Case Study 5: on-device vehicle assistant.

## What PIP2 adds to PIP1
1. Answer cache (fast path for repeated questions)
2. FAQ answer sheet (fast path for static knowledge)
3. Adaptive router (less effort on easy questions, more on hard ones)
4. Parallel hybrid retrieval (fan-out / fan-in)
5. Feedback loop (updates scores around the model; never retrains the SLM on device)

## Principles (unchanged from PIP1)
- Facts and numbers live in data (SQLite, rulebook), not in model weights.
- Deterministic code decides what is true; the SLM only explains.
- Embeddings are used only for meaning-based search, never for numbers.
- Ingestion is read-only; feedback never changes safety rules or thresholds.

---

## Stage A: Setup (once, offline)

```text
rulebook.yaml ──► SQLite `rules`  (conditions, causes, severity, DTCs)
               └► Chroma          (embed `search_text` only; rule_id as metadata)
faq.yaml ───────► FAQ store       (question embeddings + answer templates)
Simulator (CARLA / Python generator) ──► scenarios + injected faults
Models: embedding (MiniLM) + SLM (Qwen2-1.5B / Phi-3-mini, 4-bit GGUF, llama.cpp)
```

## Stage B: Data path (always running, read-only)

```text
Vehicle data sources (simulated)
  CAN/CAN-FD (SocketCAN vcan0) | SOME/IP | Android VHAL | QNX logs | ADAS events | DTCs
      │
      ▼
Ingestion daemon (parse → validate → timestamp)       ← no write path to vehicle
      ├─► SQLite: telemetry table (plain values, timestamp-indexed)
      ├─► SQLite: events table (ADAS, DTC, warnings)
      ├─► Chroma: free-text log lines (embedded)
      ▼
Rules engine (evaluates rulebook conditions on new data)
      └─► findings → SQLite events (+ Chroma text); invalidates affected cache entries
Housekeeping: downsample old data, build daily summaries, trim cache (LRU)
```

## Stage C: Query path (the 2-second path)

```text
 1. User query (text/voice → text)
 2. Normalize + parse (intent, time range, sensors)            plain code, ~ms
 3. Answer cache lookup   ── fresh hit ───────────────────────► answer
 4. FAQ match (static knowledge, strict threshold) ── hit ────► answer
 5. Adaptive router (rule-based difficulty tier)
      ├─ EASY:   SQL lookup / single rule → template or tiny prompt
      ├─ MEDIUM: parallel hybrid retrieval → SLM
      └─ HARD:   parallel hybrid retrieval (wider) + re-rank + more rules/windows → SLM
 6. Parallel hybrid retrieval (see below)
 7. Merge → dedupe by rule_id → trim → context (text only, ~300–500 tokens)
 8. SLM generates short answer: cause, evidence, recommendation
 9. Guard: answer must cite retrieved facts, else "not enough data"
10. Store in cache (TTL + data version) → UI
```

### Parallel hybrid retrieval (step 6)

Fan-out: independent lookups start at the same time. Fan-in: wait for all (with a timeout), then merge.

```text
                     parsed query (time range, sensors, intent, embedding)
                                      │
        ┌─────────────────────────────┼─────────────────────────────┐
        ▼                             ▼                             ▼
 Branch A                      Branch B                      Branch C
 SQLite telemetry              SQLite rules/events           Chroma vector search
 aggregates for the            matched by sensor/tag         query embedding →
 time window (avg, max,        (exact lookup; fired          rule text + log lines
 trend, HVAC hours …)          findings, DTCs)               (meaning-based)
        │                             │                             │
        └─────────────────────────────┴─────────────────────────────┘
                                      ▼
                          Fan-in: merge + dedupe (rule_id), fuse ranks (RRF),
                          re-rank only on HARD tier, trim to context budget
```

Implementation notes:
- Use a small thread pool (3 workers). SQLite and the vector search spend most time in native code, so threads help even with the Python GIL.
- Compute the query embedding once, before the fan-out, and share it.
- Per-branch timeout (e.g. 300 ms). If a branch times out, continue with the others and note the gap in the context.
- Parallelism gains are modest on 2 cores. Keep it simple and measure; the SLM stage dominates latency.
- Never run SLM generation concurrently with retrieval for the same query. Retrieval must finish first.
- The rules fetched by Branch B (exact) and Branch C (semantic) are merged by rule_id, so a rule found by both is included once.

### Adaptive router tiers

| Tier | Typical question | Path | Effort |
|---|---|---|---|
| Easy | "What is DTC P0A80?", "current battery temp" | FAQ / one SQL / one rule | No SLM or tiny prompt |
| Medium | "Average HVAC load last week" | Parallel retrieval → SLM | Standard |
| Hard | "Why did range drop?", "what happened before the warning?" | Wider retrieval + re-rank + more rules/windows → SLM | Larger context budget |

Router is rule-based or a tiny classifier (no LLM call). Signals: question type, number of sensors, time span, keywords ("why", "before", "compare"). Each tier has a latency budget; if the hard path would exceed 2 s, return findings first.

### Cache rules
- Key: normalized query + time window + data version stamp.
- Value: final answer + evidence used.
- TTL: long for historical questions, very short or none for live-state questions.
- Invalidate entries when new data arrives for the sensors they used.
- Semantic matching only with a strict similarity threshold (different time windows are different questions).
- Bounded size, LRU eviction.

## Stage D: Feedback loop (learns around the model)

```text
UI: 👍 / 👎 (+ optional correction)
   ├─► rule confidence score ↑/↓      (rate-limited; needs several agreeing votes)
   ├─► retrieval boost/penalty for the chunks / FAQ entries used
   ├─► cache: 👎 evicts entry, 👍 extends TTL
   ├─► FAQ promotion for frequently approved questions
   └─► log (query, context, answer, rating) for later LoRA / threshold tuning on a PC
```
- The SLM weights are NOT updated on device.
- Safety rules and thresholds change only by editing the rulebook.

## Whole picture

```text
┌──────────────── VEHICLE / SIMULATOR (read-only boundary) ────────────────┐
│ CAN/CAN-FD · SOME/IP · Android VHAL · QNX logs · ADAS · DTC · Camera meta │
└──────────────────────────────┬────────────────────────────────────────────┘
                               ▼
                    Ingestion daemon ──► Rules engine ──► findings
                               │                             │
                ┌──────────────┴──────────────┐              │
                ▼                             ▼              │
         SQLite (telemetry,           Chroma (rule text,     │
          events, rules, FAQ)          log text vectors)     │
                └──────────────┬──────────────┘◄─────────────┘
                               │
User ► UI ► Normalize ► Cache ► FAQ ► Adaptive router ► Parallel hybrid retrieval
                                                              ▼
                                                    Context assembly → SLM
                                                              ▼
                                         Answer ► Cache ► UI ► Feedback ─┐
                                                              ▲          │
                                                              └──────────┘
```

## Storage rules
| Data | Stored as | Embedded? |
|---|---|---|
| Numeric telemetry | Plain values, SQLite | No |
| Events / DTCs | Plain values, SQLite | Description text only |
| Free-text logs | Text, SQLite | Yes (Chroma) |
| Rulebook | YAML → SQLite | `search_text` only |
| FAQ | Question embeddings + answer templates | Question text |

## Constraint mapping (from the Case Study 5 document)
| Requirement | How PIP2 meets it |
|---|---|
| No cloud dependency | All models, stores, UI local |
| ~2 GB RAM, ~2 ARM A5X cores | 4-bit SLM (~1–1.2 GB), MiniLM (~80 MB), SQLite, bounded Chroma and cache |
| Response < 2 s for common queries | Cache/FAQ short-circuit; rules and SQL do exact work; SLM only writes; small context; tiered effort |
| History searchable for several weeks | Full-rate recent data, downsampled older data, daily summaries |
| Safety isolation | Read-only ingestion, sandboxed container, feedback cannot touch safety rules |
| Accuracy of responses | Facts from SQL/rules; SLM restricted to supplied context; guard step |
| Explain causes behind behavior | Rulebook causal entries + multi-sensor findings |
| Scalability to HPC | Same design; larger model / longer history on bigger hardware |

## Metrics to measure and report
- p50 / p95 latency per tier; cache hit rate; FAQ hit rate
- Peak RAM (whole system)
- Answer accuracy on a defined query set (define "common queries" ourselves)
- Retrieval quality (rule found in top-k)
- Thumbs-up rate over time

## Open points
- Query parser coverage for vague phrasing.
- Rule thresholds must be sourced or labeled as assumptions.
- Latency on A53-class cores unverified; needs real benchmarking.
- Define the retention window explicitly (e.g. 4 weeks) and demonstrate it.
- Next build items: rulebook YAML, SQLite schema, simulator, benchmark harness.
