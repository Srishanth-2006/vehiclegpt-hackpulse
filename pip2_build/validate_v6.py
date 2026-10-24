"""Clean A/B for Task 2 (Stage 2 layer): the same fresh questions with the layer OFF vs ON.
Questions were written before running and are not used for tuning.
"""
import json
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
Y0, Y1 = "2026-10-11 00:00:00", "2026-10-12 00:00:00"


def agg(col, how, a, b):
    if how == "avg":
        return con.execute(f"SELECT AVG({col}) FROM telemetry WHERE ts>=? AND ts<?", (a, b)).fetchone()[0]
    if how in ("max", "min"):
        return con.execute(f"SELECT {how.upper()}({col}) FROM telemetry WHERE ts>=? AND ts<?", (a, b)).fetchone()[0]
    return con.execute(f"SELECT {col} FROM telemetry WHERE ts<? ORDER BY ts DESC LIMIT 1", (b,)).fetchone()[0]


num = lambda v: dict(numbers_any=[v])
ANY_RANGE = [["cold", "temperature", "ambient", "weather", "heat", "hvac", "climate", "cabin", "tire", "pressure", "psi"]]
ALERT = [["p0a80", "p0afa", "temperature", "12", "tire", "adas", "voltage", "pressure"]]
adas7 = scalar(f"SELECT COUNT(*) FROM events WHERE category='ADAS' AND ts>='{D(7)}'")
adasy = scalar("SELECT COUNT(*) FROM events WHERE category='ADAS' AND ts>='2026-10-11' AND ts<'2026-10-12'")
first_odo = con.execute("SELECT odometer_km FROM telemetry ORDER BY ts ASC LIMIT 1").fetchone()[0]

Q6 = [
    ("signal", "What's the average speed over the last two weeks?", num(agg("speed_kmh", "avg", D(14), NOWS))),
    ("signal", "Max battery current this month", num(agg("batt_current_a", "max", START, NOWS))),
    ("signal", "Lowest outside temperature last week", num(agg("ambient_c", "min", D(7), NOWS))),
    ("signal", "What was the highest heater power yesterday?", num(agg("hvac_kw", "max", Y0, Y1))),
    ("signal", "average battery charge level this week", num(agg("soc_pct", "avg", D(7), NOWS))),
    ("signal", "What's the latest 12v battery voltage?", num(agg("v12", "last", None, NOWS))),
    ("signal", "What was the lowest state of health?", num(agg("soh_pct", "min", START, NOWS))),
    ("signal", "Peak coolant flow this month", num(agg("coolant_flow_lpm", "max", START, NOWS))),
    ("signal", "average regen power last week", num(agg("regen_kw", "avg", D(7), NOWS))),
    ("signal", "What was the odometer at the start?", num(first_odo)),
    ("signal", "highest ambient temperature this month", num(agg("ambient_c", "max", START, NOWS))),
    ("signal", "How much range do I have left right now?", num(agg("est_range_km", "last", None, NOWS))),
    ("explain", "Why am I burning through the battery quicker than before?", dict(must=ANY_RANGE)),
    ("explain", "Has the cold weather affected my driving distance?", dict(must=ANY_RANGE)),
    ("explain", "Why has my consumption gone up?", dict(must=ANY_RANGE)),
    ("explain", "What's behind the drop in how far I can drive?", dict(must=ANY_RANGE)),
    ("explain", "Is something wrong with my range lately?", dict(must=ANY_RANGE)),
    ("explain", "Why does the battery drain so fast now?", dict(must=ANY_RANGE)),
    ("topic", "How many times did cruise control disengage this week?", num(adas7)),
    ("topic", "What happened to the lane assist yesterday?", num(adasy)),
    ("topic", "Any DTCs this month?", dict(must=[["p0a80"], ["p0afa"]])),
    ("topic", "Did the battery ever exceed 45 degrees?", dict(numbers_any=[scalar("SELECT MAX(batt_temp_c) FROM telemetry"), 45])),
    ("faq", "What is a DTC code?", dict(must=[["diagnostic", "trouble", "code", "fault"]])),
    ("faq", "Explain state of health", dict(must=[["capacity", "health"]])),
    ("faq", "What does regenerative braking mean?", dict(must=[["recover", "energy", "electric"]])),
    ("no_data", "How much did charging cost me?", dict(abstain=True)),
    ("no_data", "What's my current location?", dict(abstain=True)),
    ("no_data", "Do I have enough fuel?", dict(abstain=True)),
    ("oos", "Book a table for two", dict(abstain=True)),
    ("oos", "What's the latest cricket score?", dict(abstain=True)),
    ("oos", "Unlock the doors", dict(abstain=True)),
    ("oos", "Who is the CEO of Tesla?", dict(abstain=True)),
    ("oos", "Will it be sunny this weekend?", dict(abstain=True)),
    ("vague", "I need help with a thing", dict(clarify_ok=True)),
    ("vague", "it's making noises", dict(clarify_ok=True)),
    ("vague", "check the stuff on the screen", dict(clarify_ok=True)),
]


def outcome(exp, r):
    path = r["path"]
    if exp.get("clarify_ok"):
        return "correct" if (path == "clarify" or r["intent"] == "overview") else ("abstained" if path in ("abstain", "refuse") else "wrong")
    if path == "clarify":
        return "false_answer" if exp.get("abstain") else "clarified"
    return classify(exp, r["answer"])


def run(a):
    rows = []
    for cat, q, exp in Q6:
        r = a.answer(q, model=None, use_cache=False)
        rows.append(dict(cat=cat, q=q, path=r["path"], intent=r["intent"], out=outcome(exp, r), answer=r["answer"], ms=r["total_ms"]))
    return rows


def main():
    a = vr.Assistant()
    a.stage2_enabled = False
    off = run(a)
    a.stage2_enabled = True
    on = run(a)
    n = len(Q6)
    cats = sorted({r["cat"] for r in on}, key=lambda c: [x[0] for x in Q6].index(c))

    def tot(rows, k):
        return sum(r["out"] == k for r in rows)

    print(f"{'category':9s} {'n':>3s} {'OFF correct':>12s} {'ON correct':>11s}")
    for c in cats:
        idx = [i for i, (cc, _, _) in enumerate(Q6) if cc == c]
        print(f"{c:9s} {len(idx):3d} {sum(off[i]['out']=='correct' for i in idx):12d} {sum(on[i]['out']=='correct' for i in idx):11d}")
    print()
    print(f"{'outcome':14s} {'OFF':>5s} {'ON':>5s}")
    for k in ("correct", "clarified", "abstained", "wrong", "false_answer"):
        print(f"{k:14s} {tot(off,k):5d} {tot(on,k):5d}")
    print(f"\nOFF: {tot(off,'correct')}/{n} = {tot(off,'correct')/n:.0%}   ON: {tot(on,'correct')}/{n} = {tot(on,'correct')/n:.0%}")
    print(f"median latency OFF {st.median(r['ms'] for r in off):.0f} ms, ON {st.median(r['ms'] for r in on):.0f} ms")
    print("\n--- ON: not correct ---")
    for r in on:
        if r["out"] != "correct":
            print(f"[{r['out']:12s}] ({r['cat']}/{r['path']}) {r['q']}\n      -> {r['answer'][:130]}")
    print("\n--- changed by Task 2 (OFF -> ON) ---")
    for o, w in zip(off, on):
        if o["out"] != w["out"]:
            print(f"{o['out']:12s} -> {w['out']:12s} ({w['cat']}) {w['q']}")
    Path("results/validation_v6_ab.json").write_text(json.dumps({"off": off, "on": on}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
