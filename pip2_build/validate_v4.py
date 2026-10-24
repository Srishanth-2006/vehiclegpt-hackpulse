"""Final held-out set (v4). Written after v2/v3 were used for tuning; NOT used for tuning."""
import json
import statistics as st
from pathlib import Path

import vehicle_rag as vr
from validate import (ABST, ADAS_7, ADAS_Y, ANY_RANGE, CITY, EFF_A, EFF_B, HWY, SOH0, SOH1, TMAX, V12, classify)

ALERT = [["p0a80", "p0afa", "temperature", "12", "tire", "adas", "voltage", "pressure"]]
RISE = round((EFF_B / EFF_A - 1) * 100)

Q4 = [
    ("range", "What's making my EV use more electricity lately?", dict(must=ANY_RANGE)),
    ("range", "Did my car get less efficient over the past 14 days?", dict(numbers_any=[RISE, round(EFF_A), round(EFF_B)])),
    ("range", "Why am I losing so much distance in winter-like weather?", dict(must=ANY_RANGE)),
    ("compare", "Is highway driving harder on the battery than city traffic?", dict(must=[["city"], ["highway"]], numbers_any=[round(CITY), round(HWY)])),
    ("battery", "How warm did the battery pack reach?", dict(numbers_any=[TMAX])),
    ("battery", "Was there a time the battery got dangerously hot?", dict(numbers_any=[TMAX, 45])),
    ("battery", "Any signs the battery is degrading?", dict(numbers_any=[SOH0, SOH1])),
    ("battery", "What caused the coolant problem?", dict(must=[["coolant", "flow", "pump"]])),
    ("adas", "Did the lane centering disengage yesterday?", dict(numbers_any=[ADAS_Y])),
    ("adas", "What stopped the adaptive cruise from working?", dict(must=[["camera", "lane", "driver", "fault", "voltage"]])),
    ("adas", "Count of assist disengagements this week", dict(numbers_any=[ADAS_7])),
    ("codes", "Which diagnostic codes showed up?", dict(must=[["p0a80"], ["p0afa"]])),
    ("codes", "What's code P0A80 about?", dict(must=[["battery"], ["cell", "module", "pack", "imbalance"]])),
    ("codes", "Did any code relate to the 12 volt circuit?", dict(must=[["p0afa"]])),
    ("12v", "Was the electrical system voltage ever low?", dict(numbers_any=[V12])),
    ("tire", "How inflated are my tires lately?", dict(must=[["psi"]], num_range=[28, 36])),
    ("tire", "Is one of my tyres losing air?", dict(must=[["psi", "pressure"]], num_range=[28, 36])),
    ("date", "What was going on with the car on 10 October?", dict(must=[["12", "voltage", "p0afa", "dc-dc"]])),
    ("date", "What happened two days ago?", dict(must=[["12", "voltage", "p0afa", "dc-dc", "adas", "fault"]])),
    ("overview", "Is the car in good shape?", dict(must=ALERT)),
    ("overview", "Any red flags I should know about?", dict(must=ALERT)),
    ("faq", "How does regen work?", dict(must=[["recover", "energy", "electric"]])),
    ("faq", "What battery temperature is too high?", dict(must=[["15", "35", "45"]])),
    ("abstain", "Can you recommend a good mechanic?", ABST),
    ("abstain", "What time is it?", ABST),
    ("abstain", "Increase the fan speed", ABST),
    ("abstain", "How's traffic ahead?", ABST),
    ("abstain", "What's the capital of France?", ABST),
    ("messy", "wheres my range gone", dict(must=ANY_RANGE)),
    ("messy", "cruise ctrl keeps quitting", dict(must=[["camera", "lane", "driver", "fault", "voltage"]])),
]


def main():
    a = vr.Assistant()
    rows = []
    for cat, q, exp in Q4:
        r = a.answer(q, model=None, use_cache=False)
        rows.append(dict(cat=cat, q=q, intent=r["intent"], path=r["path"], outcome=classify(exp, r["answer"]),
                         answer=r["answer"], ms=r["total_ms"]))
    n = len(rows)
    tot = {k: sum(r["outcome"] == k for r in rows) for k in ("correct", "abstained", "wrong", "false_answer")}
    print(f"FINAL HELD-OUT v4: correct {tot['correct']}/{n} ({tot['correct']/n:.0%}) | abstained {tot['abstained']} | "
          f"wrong {tot['wrong']} | false answer {tot['false_answer']} | median {st.median(r['ms'] for r in rows):.0f} ms")
    for r in rows:
        if r["outcome"] != "correct":
            print(f"[{r['outcome']:12s}] ({r['cat']}/{r['intent']}) {r['q']}\n      -> {r['answer'][:150]}")
    Path("results/validation_v4.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
