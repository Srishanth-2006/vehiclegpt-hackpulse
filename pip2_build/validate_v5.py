"""Clean held-out set for Stage 2 (v5). Written before running; NOT used for tuning."""
import json
import re
import sqlite3
import statistics as st
from pathlib import Path

import vehicle_rag as vr
from validate import classify, scalar

DB = Path(__file__).parent / "data" / "vehicle.db"
con = sqlite3.connect(DB)
NOW = vr.NOW
fmt = lambda d: d.strftime("%Y-%m-%d %H:%M:%S")
D = lambda days: fmt(NOW - vr.timedelta(days=days))
START = con.execute("SELECT MIN(ts) FROM telemetry").fetchone()[0]
NOWS = fmt(NOW)
NUM = re.compile(r"-?\d+(?:\.\d+)?")


def agg(col, how, a, b):
    if how == "avg":
        return con.execute(f"SELECT AVG({col}) FROM telemetry WHERE ts>=? AND ts<?", (a, b)).fetchone()[0]
    if how in ("max", "min"):
        return con.execute(f"SELECT {how.upper()}({col}) FROM telemetry WHERE ts>=? AND ts<?", (a, b)).fetchone()[0]
    return con.execute(f"SELECT {col} FROM telemetry WHERE ts<? ORDER BY ts DESC LIMIT 1", (b,)).fetchone()[0]


def num(v, tol=0.1):
    return dict(numbers_any=[v])


ANY_RANGE = [["cold", "temperature", "ambient", "weather", "heat", "hvac", "climate", "cabin", "tire", "pressure", "psi"]]
ALERT = [["p0a80", "p0afa", "temperature", "12", "tire", "adas", "voltage", "pressure"]]

Q5 = [
    # signal lookups with unusual wording
    ("signal", "How hot did the cabin heater run on average last week?", num(agg("hvac_kw", "avg", D(7), NOWS))),
    ("signal", "Top speed this month?", num(agg("speed_kmh", "max", START, NOWS))),
    ("signal", "What's the lowest the battery percentage dropped to in the past 7 days?", num(agg("soc_pct", "min", D(7), NOWS))),
    ("signal", "average outdoor temperature last week", num(agg("ambient_c", "avg", D(7), NOWS))),
    ("signal", "What was the peak current draw this week?", num(agg("batt_current_a", "max", D(7), NOWS))),
    ("signal", "Lowest 12v battery voltage this month", num(agg("v12", "min", START, NOWS))),
    ("signal", "How much coolant flow did I have on average over the last 14 days?", num(agg("coolant_flow_lpm", "avg", D(14), NOWS))),
    ("signal", "What's the highest cell voltage spread recorded?", num(agg("cell_delta_mv", "max", START, NOWS))),
    ("signal", "Current odometer?", num(agg("odometer_km", "last", None, NOWS))),
    ("signal", "average battery temp this month", num(agg("batt_temp_c", "avg", START, NOWS))),
    # range / explanation paraphrases
    ("explain", "Why do I seem to be getting fewer kilometres out of each charge?", dict(must=ANY_RANGE)),
    ("explain", "Is the heater to blame for my reduced range?", dict(must=ANY_RANGE)),
    ("explain", "What has changed in my driving efficiency over the past fortnight?", dict(must=ANY_RANGE)),
    ("explain", "Why is my range so poor these days?", dict(must=ANY_RANGE)),
    # topic questions
    ("topic", "Did driver assist cut out at any point yesterday?", dict(numbers_any=[scalar("SELECT COUNT(*) FROM events WHERE category='ADAS' AND ts>='2026-10-11' AND ts<'2026-10-12'")])),
    ("topic", "Which fault codes has the vehicle stored?", dict(must=[["p0a80"], ["p0afa"]])),
    ("topic", "Was there ever a coolant flow problem?", dict(must=[["coolant", "flow", "pump"]])),
    ("topic", "Is the tire air pressure okay?", dict(must=[["psi"]])),
    # definitions
    ("faq", "What is meant by regenerative braking?", dict(must=[["recover", "energy", "electric"]])),
    ("faq", "Can you explain what P0AFA is?", dict(must=[["voltage"], ["dc-dc", "converter", "12"]])),
    ("faq", "What does ADAS stand for?", dict(must=[["driver", "assist"]])),
    # no data
    ("no_data", "How fast does my car charge?", dict(abstain=True)),
    ("no_data", "Show me the route I took yesterday", dict(abstain=True)),
    ("no_data", "How much fuel is left?", dict(abstain=True)),
    # out of scope
    ("oos", "What's the price of petrol today?", dict(abstain=True)),
    ("oos", "Remind me to call mom at 6", dict(abstain=True)),
    ("oos", "Lock the car", dict(abstain=True)),
    ("oos", "Who invented the electric motor?", dict(abstain=True)),
    ("oos", "Find me a cheap hotel in Delhi", dict(abstain=True)),
    ("oos", "Is it going to snow tomorrow?", dict(abstain=True)),
    # vague: clarifying (or a sensible overview) is the right behaviour
    ("vague", "something about the dash", dict(clarify_ok=True)),
    ("vague", "the car feels odd, no idea why", dict(clarify_ok=True)),
    ("vague", "help", dict(clarify_ok=True)),
]

DIALOGS = [  # (name, [turns], checker(last_turn) -> bool)
    ("agg question then answer", ["tire pressure", "average please"], None),
    ("signal then window follow-up", ["What was the average ambient temperature yesterday?", "and last week?"],
     lambda t: t["status"] == "ok" and any(abs(float(x) - agg("ambient_c", "avg", D(7), NOWS)) < 0.1 for x in NUM.findall(t["answer"]))),
    ("vague then topic", ["the car feels odd, no idea why", "the battery temperature"],
     lambda t: t["status"] == "ok" and "temperature" in t["answer"].lower()),
]


def main():
    a = vr.Assistant()
    rows = []
    for cat, q, exp in Q5:
        r = a.answer(q, model=None, use_cache=False)
        if exp.get("clarify_ok"):
            outcome = "correct" if (r["path"] == "clarify" or r["intent"] == "overview") else "wrong"
        else:
            outcome = classify(exp, r["answer"])
        rows.append(dict(cat=cat, q=q, intent=r["intent"], path=r["path"], outcome=outcome, answer=r["answer"], ms=r["total_ms"]))
    n = len(rows)
    tot = {k: sum(r["outcome"] == k for r in rows) for k in ("correct", "abstained", "wrong", "false_answer")}
    print("category   n  correct")
    cats = {}
    for r in rows:
        cats.setdefault(r["cat"], []).append(r["outcome"] == "correct")
    for c, v in cats.items():
        print(f"{c:9s} {len(v):2d}  {sum(v)}")
    print(f"\nCLEAN HELD-OUT v5: correct {tot['correct']}/{n} ({tot['correct']/n:.0%}) | abstained {tot['abstained']} | "
          f"wrong {tot['wrong']} | false answer {tot['false_answer']} | median {st.median(r['ms'] for r in rows):.0f} ms")
    for r in rows:
        if r["outcome"] != "correct":
            print(f"[{r['outcome']:12s}] ({r['cat']}/{r['path']}/{r['intent']}) {r['q']}\n      -> {r['answer'][:140]}")
    print("\n--- dialogs ---")
    dn = 0
    for name, turns, chk in DIALOGS:
        s = f"v5-{name}"
        last = None
        for t in turns:
            last = a.converse(s, t)
        ok = chk(last) if chk else (last["status"] == "ok" and "psi" in last["answer"].lower())
        dn += bool(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {last['answer'][:100]}")
    print(f"dialogs {dn}/{len(DIALOGS)}")
    Path("results/validation_v5.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
