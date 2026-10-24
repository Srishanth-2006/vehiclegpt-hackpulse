# PIP3 first test: new front end (design 1) + PIP2 back end (design 2, unchanged)

Date: 2026-10-16. Code: `pip3_build/pip3.py`, `pip3_build/pip3_eval.py`. Raw rows: `pip3_build/results/*.json`.
PIP2 files were not changed (PIP3 imports them).

## What was built
Domain gate -> strict recipe cache -> independent views (keyword rules, embedding classifier, cache, round-trip check)
-> SLM mentor (fixed form, accepted only if another view agrees) -> multiple-choice question when still unsure.
Thresholds (cache hit 0.90, gap 0.05) were fixed before running and not tuned.

## What was tested
64 whole-message questions: the 20 pasted (dev20), fresh24, fresh2. Routing only (which topic), not the retrieved answer text.
Cache "warm" = seeded with the other two sets' gold topics (a set never sees itself). All sets were written by us, not real people.

## Results (correct / asked / confidently wrong, of 64)
| Run | Correct | Asked | Wrong |
|---|---|---|---|
| PIP2 (rules + classifier, no SLM) | 46 | 7 | 11 |
| PIP3 without SLM | 41 | 18 | 5 |
| PIP3 + gemma3:1b mentor | 48 | 7 | 9 |
| PIP3 + qwen2.5:1.5b mentor | 51 | 7 | 6 |

- SLM was called for 18 of 64 questions (28%): median 4.5-6.1 s each. Questions that never reach it: median ~120-190 ms, max 0.72 s.
- Cold and warm cache gave identical results: the cache never produced a hit (0 hits).
  Measured on fresh2: best same-topic cosine p50 0.73 (p90 0.81), best different-topic p50 0.72. Same-topic and different-topic
  similarities overlap, so a plain embedding cache cannot separate them at any threshold; 0.90 is unreachable.
- "Gold among options" for the multiple-choice question: 3 of 7 asked cases for both mentors.

## Verdict
1. The front end reduces confident wrong answers (11 -> 6 with the 1.5B mentor, 11 -> 9 with gemma3:1b). It does not raise accuracy much (+2 / +5 questions of 64). Differences of a few questions are within noise on sets this small.
2. Qwen2.5 1.5B beat Gemma 3 1B as the mentor here (51 vs 48 correct; 6 vs 9 wrong). Gemma mis-read two cold-weather questions as battery temperature.
3. The recipe cache, as designed, contributed nothing in this test. It needs real confirmed user questions and probably a different key than raw embedding similarity.
4. Main remaining failure group is not the front end: messages with a part we cannot do (F-08, F-17, F-20, G-02) are refused whole by PIP2's gate. That is the multi-part splitting step, which is not in PIP3 yet.
5. Not tested: end-to-end answer text, speech input, follow-ups, Pi hardware, real users' questions.

## Update: multi-part splitting, follow-up carry-over, and the 20 newly pasted messages (set 3)
Code: `pip3_build/pip3_multi.py`, `pip3_build/pip3_eval3.py`, expectations written first in `pip3_build/set3.json`. Mentor: qwen2.5:1.5b.
Set 3 uses the same 10 topics as the earlier pasted sets with new wording, and I looked at its failures before making
three generic fixes (so the final set 3 numbers are not blind): in-domain pieces are no longer refused for "tomorrow"/"warm up",
a context sentence is attached once, and a new question inside a list keeps the earlier topic words.

| Test | Whole message (no splitting) | With splitting |
|---|---|---|
| Set 3, 20 messages (PASS / PARTIAL / FAIL) | 13 / 3 / 4 | 14 / 3 / 3 |
| 64 earlier questions (correct / asked / wrong) | 52 / 8 / 4 | 51 / 2 / 11 |
| Follow-up routing (17 turns, 6 dialogues) | not supported before | 15 / 17 |

Reading:
- Splitting gained one message on set 3 and lost ground on the 64 earlier questions (wrong 4 -> 11), because separate pieces
  are sometimes routed to a wrong topic with no sentence around them. It is not clearly better than whole-message routing.
- The cheap fix that helped most was the soft gate (do not refuse a piece that has a car topic).
- Follow-ups: 15 of 17 turns keep the right topic. Misses: "what does P0A80 mean?" gave unclear; "and P0AFA?" gave the fault list.
- Left unfixed: the multiple-choice options often miss the right topic; answer wording (direct Yes/No first); end-to-end answer text not tested.
