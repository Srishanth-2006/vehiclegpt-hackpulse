# PIP1 — Baseline Pipeline (Case Study 5: On-Device Vehicle Assistant)

Rulebook-grounded hybrid retrieval pipeline. Baseline for comparing other RAG approaches.

## Core principle
- Facts and numbers live in **data** (SQLite, rulebook), not in model weights.
- Deterministic code decides what is true; the **SLM only explains**.
- Embeddings are used only for meaning-based search, never for numbers.

## Flow

```text
OFFLINE / ONGOING
  Vehicle data (sim CAN, SOME/IP, Android HAL, QNX logs)
      → Ingestion daemon (parse, validate, timestamp; read-only)
      → SQLite: telemetry table (plain values, indexed by timestamp)
      → Rules engine (reads rulebook conditions) → findings/events → SQLite (+ Chroma text)
  rulebook.yaml (source of truth, plain values)
      → SQLite `rules` table  (exact conditions, causes, severity, DTCs)
      → Chroma (embed `search_text` only; rule_id as metadata)
  Free-text logs (ADAS/QNX) → Chroma (embedded) + SQLite (raw)

PER QUERY
  User query
    → Query parser (plain code: intent, time range, sensors)
    → in parallel:
        a) SQLite: telemetry aggregates for time range
        b) SQLite: rules/events matched by sensor/tag (exact)
        c) Chroma: embed query → semantic match on rules + log lines
    → Merge + dedupe by rule_id + trim (context assembly, text only)
    → SLM (Qwen2-1.5B / Phi-3-mini, 4-bit GGUF, llama.cpp; optional LoRA for answer format)
    → Local UI (Streamlit/Gradio)
```

## Storage rules
| Data | Stored as | Embedded? |
|---|---|---|
| Numeric telemetry | Plain values, SQLite | No |
| Events / DTCs | Plain values, SQLite | Description text only |
| Free-text logs | Text, SQLite | Yes (Chroma) |
| Rulebook | YAML → SQLite | `search_text` only |

## Roles
| Tool | Job |
|---|---|
| SQL / plain code | Exact numbers, trends, conditions |
| Embedding model | Find rules/log lines by meaning |
| Rules engine | Deterministic findings at ingestion |
| SLM | Write the answer from pre-verified context |
| Fine-tuning (optional) | Answer style/format only, not facts |

## Constraints addressed
- No cloud: all components local.
- ~2 GB RAM: 4-bit SLM + small embedding model + SQLite.
- <2 s: small context (~300–500 tokens), short answers, downsampled history, daily summaries.
- Safety isolation: ingestion is read-only; AI has no write path to vehicle.

## Known open points (to improve in later versions)
- Query parser is rule/regex based; may miss vague queries.
- Retrieval quality not yet measured (no eval set).
- Latency on A53-class cores unverified; needs real benchmarking.
- Thresholds in rulebook must be sourced or labeled as assumptions.
- No re-ranking, no query rewriting, no multi-hop reasoning yet.
