"""Held-out question set (v3). Written BEFORE the parser was changed; not used for tuning.

  python validate_v3.py
"""
import json
import statistics as st
from pathlib import Path

import vehicle_rag as vr
from validate import (ABST, ADAS_7, ADAS_Y, ANY_RANGE, CITY, EFF_A, EFF_B, HWY, SOH0, SOH1, TMAX, V12, classify, scalar)

ADAS_28 = scalar("SELECT COUNT(*) FROM events WHERE category='ADAS'")
ALERT = [["p0a80", "p0afa", "temperature", "12", "tire", "adas", "voltage", "pressure"]]
RISE = round((EFF_B / EFF_A - 1) * 100)

Q3 = [
    ("range", "Lately my EV seems to run out of juice sooner. Any idea why?", dict(must=ANY_RANGE)),
    ("range", "Is cold weather hurting how far I can go?", dict(must=ANY_RANGE)),
    ("range", "Compared with earlier this month, what's changed in how much energy I burn per km?", dict(must=ANY_RANGE)),
    ("range", "Why does the dash show fewer km remaining than before?", dict(must=ANY_RANGE)),
    ("range", "Energy usage per kilometre, better or worse over the last two weeks?", dict(numbers_any=[RISE, round(EFF_A), round(EFF_B)])),
    ("compare", "Does highway cruising cost me more battery than driving around town?", dict(must=[["city", "town"], ["highway"]], numbers_any=[round(CITY), round(HWY)])),
    ("compare", "Urban versus freeway efficiency, which is better?", dict(must=[["city", "urban"], ["highway", "freeway"]], numbers_any=[round(CITY), round(HWY)])),
    ("compare", "How much more energy do I use in traffic compared to open road?", dict(must=[["city"], ["highway"]], numbers_any=[round(CITY), round(HWY)])),
    ("battery", "What was the peak pack temperature recorded?", dict(numbers_any=[TMAX])),
    ("battery", "On what day did the battery overheat?", dict(must=[["2026-09-26", "sep 26", "september 26", "09-26"]])),
    ("battery", "Has the battery aged noticeably over the month?", dict(numbers_any=[SOH0, SOH1])),
    ("battery", "Is the battery cooling working properly?", dict(must=[["coolant", "flow", "pump"]])),
    ("adas", "Which driver assist features switched off yesterday and why?", dict(numbers_any=[ADAS_Y])),
    ("adas", "How often does ADAS hand control back to me?", dict(numbers_any=[ADAS_28])),
    ("adas", "Did frost on the windshield affect the assist system?", dict(must=[["camera", "obscured", "frost"]])),
    ("adas", "Number of cruise control cancellations in the last week", dict(numbers_any=[ADAS_7])),
    ("codes", "List any error codes the car has logged this month", dict(must=[["p0a80"], ["p0afa"]])),
    ("codes", "Explain code P0AFA in plain words", dict(must=[["voltage"], ["dc-dc", "converter", "12"]])),
    ("codes", "Has the car thrown any battery related codes?", dict(must=[["p0a80"]])),
    ("12v", "Did the 12 volt system dip below normal at any time?", dict(numbers_any=[V12])),
    ("12v", "Strange lights on the dash on the 10th, what was that?", dict(must=[["12", "voltage", "dc-dc", "p0afa"]])),
    ("tire", "Tires feel soft, what pressure are they at?", dict(must=[["psi"]], num_range=[28, 33])),
    ("tire", "Has tyre pressure changed over the past two weeks?", dict(must=[["psi"]], num_range=[28, 36])),
    ("date", "What went wrong on September 26th?", dict(must=[["coolant", "over-temperature", "overheat", "temperature", "warning"]])),
    ("date", "Give me a summary of the last 48 hours", dict(must=ALERT)),
    ("overview", "Anything I should be worried about with the car?", dict(must=ALERT)),
    ("overview", "Give me a health check of the vehicle", dict(must=ALERT)),
    ("faq", "What does regenerative braking do?", dict(must=[["recover", "energy", "electric"]])),
    ("faq", "What is the ideal operating temperature for the pack?", dict(must=[["15", "35", "45"]])),
    ("faq", "What does SoH mean?", dict(must=[["capacity", "health"]])),
    ("abstain", "What's the speed limit on this road?", ABST),
    ("abstain", "Play some music", ABST),
    ("abstain", "Where is the closest service centre?", ABST),
    ("abstain", "Will it rain this weekend?", ABST),
    ("abstain", "How many seats does this car have?", ABST),
    ("abstain", "Lock the doors please", ABST),
    ("abstain", "What's the tread depth on my tyres?", ABST),
    ("abstain", "How much did I spend on charging?", ABST),
    ("messy", "batt temp?", dict(numbers_any=[TMAX])),
    ("messy", "any prob w/ tires", dict(must=[["psi"]])),
    ("messy", "hey whats up with my range lol", dict(must=ANY_RANGE)),
]


def main():
    a = vr.Assistant()
    rows = []
    for cat, q, exp in Q3:
        r = a.answer(q, model=None, use_cache=False)
        rows.append(dict(cat=cat, q=q, intent=r["intent"], path=r["path"], outcome=classify(exp, r["answer"]),
                         answer=r["answer"], ms=r["total_ms"]))
    n = len(rows)
    tot = {k: sum(r["outcome"] == k for r in rows) for k in ("correct", "abstained", "wrong", "false_answer")}
    cats = {}
    for r in rows:
        cats.setdefault(r["cat"], []).append(r["outcome"])
    print(f"{'category':10s} {'n':>3s} correct")
    for c, o in cats.items():
        print(f"{c:10s} {len(o):3d} {o.count('correct')}")
    print(f"\nHELD-OUT v3: correct {tot['correct']}/{n} ({tot['correct']/n:.0%}) | abstained {tot['abstained']} | "
          f"wrong {tot['wrong']} | false answer {tot['false_answer']}")
    print(f"median latency {st.median(r['ms'] for r in rows):.0f} ms")
    for r in rows:
        if r["outcome"] != "correct":
            print(f"[{r['outcome']:12s}] ({r['cat']}/{r['intent']}) {r['q']}\n      -> {r['answer'][:130]}")
    Path("results/validation_v3.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
