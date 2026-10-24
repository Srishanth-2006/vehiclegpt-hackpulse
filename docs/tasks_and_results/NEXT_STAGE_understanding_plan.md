# Next stage: Question understanding v2 (Issue 2)

Status: implemented 2026-10-13 (Steps 0-4 and a basic Step 6). Step 5 (calibration on independent questions) is pending the question file.
Results: `STAGE2_results.md`. Builds on `pip2_build/` (PIP2 pipeline, validation in `VALIDATION.md`).
Issue 1 (speed) is a separate track; its measurements are in `pip2_build/results/speed_*.json`.

---------------------------------------------------------------------------------------------------

## 1. The issue

How the pipeline understands a question is shallow: keywords, synonyms and nearest-example matching over about 11 fixed topics.
First-run accuracy on questions it had not seen was 49-59% before fixes and about 90-93% after (see `VALIDATION.md`).

| # | Problem |
|---|---|
| 4 | Matches nearest example sentence; does not reason about meaning |
| 5 | Only ~11 hand-built topics; anything else becomes "I don't have enough data" even when the data exists |
| 6 | One topic per question; multi-part questions are not handled |
| 7 | No conversation memory; follow-ups ("and last week?") fail |
| 8 | Unusual wording can score just under the threshold and be refused |
| 9 | Thresholds (0.62 similarity, 0.10 margin) were tuned on questions written by the pipeline's author |

## 2. Decisions taken

| Decision | Detail |
|---|---|
| D1. Clarify instead of refuse | When the question is unclear, ask the user (whole question, or only the missing part). Refuse only when the request is genuinely out of scope |
| D2. Use the SQLite history | Previous data is read from the existing `telemetry`, `events`, `logs`, `findings` tables. Conversation state is kept separately and never written into vehicle data |
| D3. Concept lexicon | A dictionary of concepts with clustered everyday phrases, embedded as vectors, used for matching. It runs before the SLM; the SLM never reads the vectors |
| D4. SLM stays out of understanding | Understanding is done by rules + lexicon + embedding model. The SLM only rewrites verified answers |
| D5. No regression | Existing 169-question snapshot must not change except where a refusal intentionally becomes a clarification |

## 3. Target behaviour

| Situation | Behaviour |
|---|---|
| Nothing understood, in-domain | "I didn't catch that. I can help with range, battery, driver-assist events, warning codes, tires or the 12 V system. What would you like to know?" |
| Topic understood, a detail missing (period, signal) | Ask only that: "Which period: today, this week, or this month?" |
| Two plausible topics | "Do you mean range loss or battery health?" (top two) |
| Out of scope (weather, commands, trivia) | Refuse clearly; never clarify. Commands: "I can only report on vehicle data. I can't control the car." |
| Data does not exist (e.g. charging time) | Say so specifically: "I don't have charging data." Not a generic refusal |
| After 2 failed clarifications | Offer the menu of supported topics and stop asking |
| Follow-up ("and last week?", "why?") | Reuse the previous topic/signal; replace what changed |
| Multi-part question | Split, answer each part, combine (stage 2d) |

## 4. Design

### 4.1 Frame
Every question is turned into one structure before any lookup:

```
Frame:
  intent        e.g. range_drop | adas_events | signal_lookup | compare | overview | ...
  concepts      e.g. [battery_temperature]
  window        (start, end) or None
  aggregate     avg | max | min | first | last | count | trend | None
  confidence    0..1
  candidates    top-2 alternatives with scores
  missing       list of missing slots, e.g. ["window"]
  status        ok | clarify_slot | clarify_choice | clarify_all | refuse | no_data
```

### 4.2 Concept lexicon (`lexicon.yaml`)
```
concepts:
  battery_temperature:
    kind: signal
    column: batt_temp_c          # telemetry column (whitelisted)
    unit: C
    aggregates: [avg, max, min, first, last]
    phrases: ["battery temperature", "pack temperature", "how hot is the battery", "battery running hot", "cell warmth"]
    not_to_confuse_with: [v12_battery]
  v12_battery:
    kind: signal
    column: v12
    unit: V
    phrases: ["12 volt battery", "auxiliary battery", "12v system", "low voltage battery"]
  range:
    kind: topic
    maps_to_intent: range_drop
    phrases: ["driving range", "distance per charge", "km per charge", "how far I can go", "efficiency"]
  ...
```
- Phrases are short (2-5 words); single words embed poorly.
- Matching order: exact/normalised phrase -> fuzzy string match (stdlib `difflib`, typos) -> embedding similarity over n-gram spans.
- Same embedding model as retrieval (`bge-small-en-v1.5`); phrase vectors computed once at start.
- Concepts that can be confused are declared (`not_to_confuse_with`); if both match, ask.

### 4.3 Signal lookup (general telemetry questions)
Whitelist of columns in the lexicon; query is parameterised SQL:

```
SELECT {AGG}({column}) FROM telemetry WHERE ts >= ? AND ts < ?
```
- Aggregate allowed set per concept (e.g. no `sum` of temperature).
- Answer template: "The {aggregate} {signal} in {window} was {value} {unit}" (+ timestamp for max/min).
- If a concept exists in the lexicon without a column: "I don't have {concept} data."

### 4.4 Clarification manager
- `Session` object (in memory): `pending_frame`, `asked_slot`, `clarifications`, `last_frame`, `turns`.
- Reply handling: parse the reply as a slot value (window phrase, concept choice, "the first one", yes/no) before treating it as a new question.
- A reply that is clearly a new question cancels the pending clarification.
- `clarifications >= 2` -> menu, then reset.
- Out-of-scope never enters the clarification flow.

### 4.5 Follow-ups
`last_frame` is merged with the new partial frame: missing intent/concept/window are inherited; stated ones override.
"why?" -> explain the last finding; "and yesterday?" -> same intent, new window.

### 4.6 Multi-part (stage 2d)
Split on "and also", ";", "?" boundaries and a conjunction between two complete clauses; resolve each to a Frame; answer in order; cap at 3 parts.

## 5. Implementation steps

Work in `pip2_build/`. Do the steps in order; each ends with the acceptance check.

### Step 0: Safety net (30 min)
1. Keep `results/snapshot_before_speed.json` and `results/snapshot_after_speed.json`; create `results/snapshot_stage2_baseline.json` with `python snapshot.py ...`.
2. Create `questions_independent.txt` (one question per line) when other people provide questions. Keep it out of tuning.
- **Done when:** baseline snapshot exists and all four validation sets pass as in `VALIDATION.md`.

### Step 1: Frame and clarification policy, no new data (0.5 day)
1. Add `Frame` dataclass and build it inside `refine()` (no behaviour change yet).
2. Add `ClarifyManager` and `Session` (new file `dialog.py`).
3. Replace the generic abstain with the policy table in section 3, only for in-domain unknowns. Out-of-scope refusals stay.
4. Expose `converse(session_id, text)` returning `{answer, status, options, needs_reply}`.
- **Done when:** unit tests for each row of the section 3 table pass; snapshot diff shows changes only where an old abstain became a clarification; out-of-scope questions still refuse.

### Step 2: Concept lexicon (0.5-1 day)
1. Write `lexicon.yaml` for: all current intents, all telemetry columns (speed, soc, batt_temp, current, hvac, ambient, tire_psi, v12, cell_delta, coolant_flow, regen, soh, odometer, energy), ADAS reasons, DTC codes.
2. Implement `lexicon.py`: load, embed phrases, `match(question) -> [(concept, span, score, method)]`.
3. Feed matched concepts into `refine()` before the intent classifier; keep the old regex synonyms as a fallback until parity is shown.
- **Done when:** old synonym patterns are fully covered by lexicon phrases (a script checks each old pattern's test words resolve to the same concept); snapshot unchanged.

### Step 3: Signal lookup (0.5 day)
1. Add intent `signal_lookup` with aggregate detection (average/mean, max/highest/peak, min/lowest, first, last/latest, count, "how many").
2. Implement parameterised queries with whitelisted columns only.
3. Add honest "no data" answers for lexicon concepts with no column.
- **Done when:** a new test list of ~30 signal questions (computed straight from SQLite) is >= 90% correct, and a SQL-injection test (`"battery temp; DROP TABLE telemetry"`) changes nothing.

### Step 4: Follow-ups (0.5 day)
1. Merge `last_frame` with new partial frames.
2. Handle "why?", "and <window>?", "what about <concept>?", "more detail".
- **Done when:** 15 scripted two-turn dialogs pass; a topic change correctly drops the old context.

### Step 5: Calibration on independent questions (when the file arrives)
1. Run `questions_independent.txt` through the pipeline; label outcomes.
2. Split into two halves: tune thresholds (similarity, margin, lexicon score) on one, report on the other.
3. Add missing phrases to the lexicon from real wording (not synthetic).
- **Done when:** report on the held-out half is written to `VALIDATION.md` with numbers.

### Step 6: Multi-part questions (optional, 0.5 day)
- Implement section 4.6. **Done when:** 10 scripted two-part questions pass and single-part questions are unaffected (snapshot).

## 6. Acceptance criteria for the whole stage

| Metric | Target |
|---|---|
| Deterministic regression on 169-question snapshot | No unintended differences |
| Correct or correctly-clarified on a fresh unseen set | >= 90% |
| Out-of-scope questions that trigger clarification | 0% (they must refuse) |
| Clarification that resolves in <= 2 turns | >= 80% |
| Confidently wrong answers | <= 3% |
| Added latency for the deterministic path | < 30 ms median |
| Added memory | < 50 MB |

## 7. Tests to write
- `tests/test_lexicon.py`: phrase resolution, typo resolution, confusable concepts ask.
- `tests/test_dialog.py`: every row of the section 3 table; reply parsing; cancel on new question; max 2 re-asks.
- `tests/test_signal_lookup.py`: values equal direct SQL; unknown signal -> honest no-data; injection attempts.
- `tests/test_followups.py`: scripted two-turn flows.
- Reuse `validate.py`, `validate_v3.py`, `validate_v4.py` and `snapshot.py` unchanged for regression.

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Lexicon wrongly merges concepts (pack vs 12 V battery) | `not_to_confuse_with` + ask when both match; tests for each confusable pair |
| Over-asking annoys users | Ask only for in-domain unknowns; 2 re-asks max; show a menu |
| Reply to a question is mistaken for a new question | Parse as slot value first; classify only if nothing fits |
| SQL built from user text | Whitelisted columns and aggregates only; parameterised values; test injection |
| Thresholds overfit to our own questions | Split independent set; report only on the held-out half |
| Added latency/memory from span embedding | Embed only unmatched spans; cache phrase vectors; measure against the targets above |

## 9. Parked items (decide later; each is small)
| Item | Why it matters |
|---|---|
| Treat retrieved log text as untrusted (prompt injection) | Logs are free text; only the verified summary should reach the SLM |
| Encryption at rest and retention/deletion controls | Document's privacy criterion |
| Detect missing/stuck sensor data and say so | Rules can silently mislead if a sensor drops out |
| Units and locale (km/miles, C/F) | Real users |
| Proactive alerts | Value beyond reactive Q&A |
| On-device speech-to-text | Realistic assistant interaction; costs RAM and time |

## 10. Order of work (summary)
`Step 0` -> `Step 1` (clarify) -> `Step 2` (lexicon) -> `Step 3` (signal lookup) -> `Step 4` (follow-ups) -> `Step 5` (independent questions, as soon as available) -> `Step 6` (multi-part, optional).
