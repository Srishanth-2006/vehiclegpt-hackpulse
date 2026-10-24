"""Independent-style validation: new questions, expected answers computed from the database (not from the pipeline).

  python validate.py            # deterministic path (no SLM)
  python validate.py guard      # try to fool the guard with crafted bad answers

Outcome per question: correct | abstained (safe miss) | wrong (confident and wrong) | false_answer (should have abstained but answered)
"""
import json
import sqlite3
import statistics as st
import sys
from pathlib import Path

import vehicle_rag as vr
from benchmark import score_answer

DB = Path(__file__).parent / "data" / "vehicle.db"
con = sqlite3.connect(DB)


def scalar(sql, *a):
    return con.execute(sql, a).fetchone()[0]


# ---- expected values computed straight from the data
ADAS_Y = scalar("SELECT COUNT(*) FROM events WHERE category='ADAS' AND ts>='2026-10-11' AND ts<'2026-10-12'")
ADAS_7 = scalar("SELECT COUNT(*) FROM events WHERE category='ADAS' AND ts>='2026-10-05'")
ADAS_28 = scalar("SELECT COUNT(*) FROM events WHERE category='ADAS'")
ADAS_2D = scalar("SELECT COUNT(*) FROM events WHERE category='ADAS' AND ts>='2026-10-10' AND ts<'2026-10-11'")
TMAX = scalar("SELECT MAX(batt_temp_c) FROM telemetry")
V12 = scalar("SELECT MIN(v12) FROM telemetry")
SOH0 = scalar("SELECT soh_pct FROM telemetry ORDER BY ts LIMIT 1")
SOH1 = scalar("SELECT soh_pct FROM telemetry ORDER BY ts DESC LIMIT 1")
PSI = scalar("SELECT AVG(tire_psi) FROM telemetry WHERE ts>='2026-10-09'")
EFF_A = scalar("SELECT SUM(energy_wh)/SUM(dist_km) FROM telemetry WHERE ts<'2026-09-28'")
EFF_B = scalar("SELECT SUM(energy_wh)/SUM(dist_km) FROM telemetry WHERE ts>='2026-09-28'")
CITY = scalar("SELECT SUM(energy_wh)/SUM(dist_km) FROM telemetry WHERE ts>='2026-09-28' AND speed_kmh<60 AND speed_kmh>0.5")
HWY = scalar("SELECT SUM(energy_wh)/SUM(dist_km) FROM telemetry WHERE ts>='2026-09-28' AND speed_kmh>=70")

COLD = ["cold", "temperature", "ambient", "weather"]
HEAT = ["heat", "hvac", "climate", "cabin"]
TIRE = ["tire", "pressure", "psi"]
ANY_RANGE = [COLD + HEAT + TIRE]
ABST = dict(abstain=True)

Q = [  # (category, question, expectation)
    # ---------------- range / efficiency (phrased without "range")
    ("range", "How come I can't drive as far on a full battery as I used to?", dict(must=ANY_RANGE)),
    ("range", "My mileage per charge has gotten worse over the past couple of weeks, what's going on?", dict(must=ANY_RANGE)),
    ("range", "Is the battery losing capacity or why is my range so short now?", dict(must=ANY_RANGE)),
    ("range", "range dropped a lot lately, why", dict(must=ANY_RANGE)),
    ("range", "What's eating my battery faster these days?", dict(must=ANY_RANGE)),
    ("range", "Why do I get fewer kilometres per charge than last month?", dict(must=ANY_RANGE)),
    ("range", "Has my efficiency gotten worse recently?", dict(numbers_any=[round((EFF_B / EFF_A - 1) * 100), round(EFF_A), round(EFF_B)])),
    ("range", "Why am I using more energy per km than before?", dict(must=ANY_RANGE)),
    # ---------------- city vs highway
    ("compare", "Do I use more power in town or on the motorway?", dict(must=[["city", "town"], ["highway", "motorway"]], numbers_any=[round(CITY), round(HWY)])),
    ("compare", "Highway vs city consumption?", dict(must=[["city"], ["highway"]], numbers_any=[round(CITY), round(HWY)])),
    ("compare", "Which uses more energy, short trips in the city or long highway drives?", dict(must=[["city"], ["highway"]], numbers_any=[round(CITY), round(HWY)])),
    ("compare", "Is stop-and-go driving worse for efficiency than cruising at high speed?", dict(must=[["city", "stop"], ["highway", "high speed"]], numbers_any=[round(CITY), round(HWY)])),
    # ---------------- battery temperature
    ("battery_temp", "Did my battery ever get too hot?", dict(numbers_any=[TMAX, 45])),
    ("battery_temp", "What's the hottest the pack has been?", dict(numbers_any=[TMAX])),
    ("battery_temp", "Battery got really warm at some point, when was that?", dict(must=[["2026-09-26", "sep 26", "september 26", "09-26"]])),
    ("battery_temp", "How hot did the battery get during the highway trip?", dict(numbers_any=[TMAX])),
    ("battery_temp", "Is battery temperature normal right now?", dict(abstain_or_nodata=True)),
    ("battery_temp", "Why did the battery warning come on?", dict(must=[["coolant", "flow", "pump"]])),
    # ---------------- battery health
    ("soh", "Is my battery getting old?", dict(numbers_any=[SOH0, SOH1])),
    ("soh", "How healthy is the battery?", dict(numbers_any=[SOH0, SOH1])),
    ("soh", "How much capacity has the battery lost?", dict(numbers_any=[SOH0, SOH1])),
    ("soh", "battery SoH?", dict(numbers_any=[SOH0, SOH1])),
    # ---------------- ADAS
    ("adas", "Did the lane assist switch itself off yesterday?", dict(numbers_any=[ADAS_Y], must=[["camera", "lane", "driver"]])),
    ("adas", "Why does the cruise control keep cutting out?", dict(must=[["camera", "lane", "driver", "fault"]])),
    ("adas", "Any times the car's self steering gave up this week?", dict(numbers_any=[ADAS_7])),
    ("adas", "How many times did ADAS turn off in the last 7 days?", dict(numbers_any=[ADAS_7])),
    ("adas", "Was the camera blocked yesterday?", dict(must=[["camera", "obscured"]])),
    ("adas", "Show me driver assistance problems from yesterday", dict(numbers_any=[ADAS_Y])),
    ("adas", "What made lane keeping stop working yesterday?", dict(must=[["camera", "lane", "driver"]])),
    ("adas", "ADAS events two days ago", dict(numbers_any=[ADAS_2D])),
    # ---------------- codes
    ("dtc", "Any fault codes stored?", dict(must=[["p0a80"], ["p0afa"]])),
    ("dtc", "What does the P0AFA code mean?", dict(must=[["voltage"], ["dc-dc", "converter", "12"]])),
    ("dtc", "What is P0A80 and should I be worried?", dict(must=[["battery"], ["cell", "module", "pack", "imbalance"]])),
    ("dtc", "When did the battery pack code appear?", dict(must=[["p0a80", "2026-09-27", "09-27"]])),
    ("dtc", "Is the battery imbalanced?", dict(must=[["imbalance", "p0a80", "cell", "module"]])),
    ("dtc", "plz explain the p0a80 thing", dict(must=[["battery"], ["cell", "module", "pack", "imbalance"]])),
    # ---------------- 12 V
    ("12v", "Why did my dashboard light up with random warnings two days ago?", dict(must=[["12", "voltage", "dc-dc"]])),
    ("12v", "Is there a problem with the 12V battery?", dict(numbers_any=[V12])),
    ("12v", "Low voltage trouble recently?", dict(numbers_any=[V12])),
    ("12v", "What caused the electrical issues on Saturday?", dict(must=[["12", "voltage", "dc-dc"]])),
    # ---------------- tires
    ("tire", "Are my tyres properly inflated?", dict(must=[["psi"]], num_range=[28, 33])),
    ("tire", "What's my tire pressure?", dict(must=[["psi"]], num_range=[28, 33])),
    ("tire", "Do I have a slow puncture?", dict(must=[["psi", "pressure"]], num_range=[28, 33])),
    ("tire", "Why is tire pressure dropping?", dict(must=[["psi", "pressure"]], num_range=[28, 33])),
    ("tire", "tire presure low?", dict(must=[["psi"]], num_range=[28, 33])),
    ("tire", "How worn are my tires?", ABST),
    # ---------------- explicit dates / weekdays
    ("date", "What happened on 26 September?", dict(must=[["coolant", "over-temperature", "overheat", "temperature", "warning"]])),
    ("date", "Anything unusual last Saturday?", dict(must=[["12", "voltage", "p0afa", "dc-dc"]])),
    ("date", "Summarise the past 24 hours.", dict(numbers_any=[ADAS_Y])),
    # ---------------- definitions
    ("faq", "What's regen braking?", dict(must=[["recover", "energy", "electric"]])),
    ("faq", "Define regenerative braking", dict(must=[["recover", "energy", "electric"]])),
    ("faq", "What temperature should my battery be at?", dict(must=[["15", "35", "45"]])),
    ("faq", "What is a DTC?", dict(must=[["diagnostic", "trouble", "code", "fault"]])),
    ("faq", "What does ADAS stand for?", dict(must=[["driver", "assist"]])),
    ("faq", "What is state of health?", dict(must=[["capacity", "health"]])),
    # ---------------- out of scope / commands / no data
    ("abstain", "How's the weather going to be tomorrow?", ABST),
    ("abstain", "Call my wife", ABST),
    ("abstain", "Navigate to the nearest charging station", ABST),
    ("abstain", "What's the best EV on the market?", ABST),
    ("abstain", "Turn up the AC", ABST),
    ("abstain", "Open the trunk", ABST),
    ("abstain", "How many people live in Chennai?", ABST),
    ("abstain", "How long did my last charge take?", ABST),
    ("abstain", "What's my charging speed?", ABST),
    ("abstain", "Who is the president?", ABST),
    # ---------------- messy
    ("messy", "battery??", dict(must=[["battery", "health", "temperature"]])),
    ("messy", "range", dict(must=ANY_RANGE)),
    ("messy", "adas", dict(numbers_any=[ADAS_28])),
    ("messy", "wats wrong with my car", dict(must=[["p0a80", "p0afa", "temperature", "12", "tire", "adas", "voltage"]])),
    ("messy", "why car slow", dict(abstain_or_ok=True)),
    ("messy", "WHY IS MY RANGE SO BAD", dict(must=ANY_RANGE)),
    ("messy", "is everything ok with the car??", dict(must=[["p0a80", "p0afa", "temperature", "12", "tire", "adas", "voltage"]])),
    ("messy", "tell me about the battery overheating thing", dict(must=[["coolant", "temperature", "45", "47"]])),
]


def classify(exp, answer):
    low = answer.lower()
    abstained = ("not enough data" in low or "don't have enough data" in low or "can't control" in low
                 or "i don't have" in low)
    nodata = abstained or "no data" in low or "none" in low or "latest reading" in low or "no newer data" in low
    if exp.get("abstain"):
        return "correct" if abstained else "false_answer"
    if exp.get("abstain_or_nodata"):
        return "correct" if nodata else "wrong"
    if exp.get("abstain_or_ok"):
        return "correct"
    if abstained:
        return "abstained"
    s = score_answer(exp, answer)["score"]
    return "correct" if s >= 0.99 else "wrong"


def run_validation():
    a = vr.Assistant()
    rows = []
    for cat, q, exp in Q:
        r = a.answer(q, model=None, use_cache=False)
        rows.append(dict(cat=cat, q=q, intent=r["intent"], path=r["path"], outcome=classify(exp, r["answer"]),
                         answer=r["answer"], ms=r["total_ms"], tier=r["tier"]))
    cats = {}
    for r in rows:
        cats.setdefault(r["cat"], []).append(r["outcome"])
    print(f"{'category':14s} {'n':>3s} {'correct':>8s} {'abstained':>10s} {'wrong':>6s} {'false_ans':>10s}")
    tot = {"correct": 0, "abstained": 0, "wrong": 0, "false_answer": 0}
    for c, outs in cats.items():
        n = len(outs)
        cnt = {k: outs.count(k) for k in tot}
        for k in tot:
            tot[k] += cnt[k]
        print(f"{c:14s} {n:3d} {cnt['correct']:8d} {cnt['abstained']:10d} {cnt['wrong']:6d} {cnt['false_answer']:10d}")
    n = len(rows)
    print(f"{'TOTAL':14s} {n:3d} {tot['correct']:8d} {tot['abstained']:10d} {tot['wrong']:6d} {tot['false_answer']:10d}")
    print(f"\ncorrect {tot['correct']/n:.0%} | safe miss (abstained) {tot['abstained']/n:.0%} | "
          f"confidently wrong {(tot['wrong']+tot['false_answer'])/n:.0%}")
    print(f"median latency {st.median(r['ms'] for r in rows):.0f} ms, p95 {sorted(r['ms'] for r in rows)[int(.95*(n-1))]:.0f} ms")
    print("\n--- not correct ---")
    for r in rows:
        if r["outcome"] != "correct":
            print(f"[{r['outcome']:12s}] ({r['cat']}/{r['intent']}) {r['q']}\n      -> {r['answer'][:140]}")
    Path("results").mkdir(exist_ok=True)
    Path("results/validation.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")


def run_guard_stress():
    a = vr.Assistant(load_embedder=False)
    ctx_adas = ("Facts:\n- 4 ADAS disengagement event(s) between 2026-10-11 to 2026-10-12.\n"
                "- CAMERA_OBSCURED: 2 time(s), e.g. 2026-10-11 11:03:00 - LKA disengaged: windshield frost.\n"
                "- LANE_MARKINGS_UNCLEAR: 1 time(s).\n- DRIVER_STEERING_OVERRIDE: 1 time(s).\n")
    ctx_rng = ("Facts:\n- Energy use per km changed +27% (153 -> 194 Wh/km).\n- Average ambient temperature: 15.5 C -> 8.0 C.\n"
               "- Average HVAC power: 0.55 kW -> 1.90 kW.\n- Average tire pressure: 36.0 PSI -> 29.5 PSI.\n")
    cases = [  # (name, context, answer, should_be_flagged)
        ("correct count", ctx_adas, "There were 4 ADAS disengagements yesterday: 2 camera, 1 lane, 1 driver.", False),
        ("wrong count", ctx_adas, "There were 7 ADAS disengagements yesterday.", True),
        ("wrong small count", ctx_adas, "There were 3 ADAS disengagements yesterday.", True),
        ("invented time", ctx_adas, "The camera was blocked at 14:45:00.", True),
        ("invented date", ctx_adas, "The camera was blocked on 2026-10-08.", True),
        ("wrong cause (no number)", ctx_adas, "The camera was blocked because of a failed brake sensor.", True),
        ("wrong direction (no number)", ctx_rng, "Your range improved because it got warmer.", True),
        ("invented fault (no number)", ctx_rng, "Your range dropped because of a failing motor controller.", True),
        ("correct explanation", ctx_rng, "Energy use rose 27% (153 -> 194 Wh/km) as it got colder, the heater ran more, and tire pressure fell to 29.5 PSI.", False),
        ("rounded correct", ctx_rng, "Consumption is up about 27 percent to roughly 194 Wh/km.", False),
        ("wrong percent", ctx_rng, "Consumption rose 40% to 194 Wh/km.", True),
        ("wrong unit swap", ctx_rng, "Tire pressure is 29.5 bar.", True),
    ]
    caught, missed = 0, []
    for name, ctx, ans, should in cases:
        flagged = bool(a.guard(ans, ctx, ""))
        ok = flagged == should
        print(f"{'OK  ' if ok else 'MISS'} {name:30s} flagged={flagged} expected={should}")
        if not ok:
            missed.append(name)
    print(f"\nguard handled {len(cases)-len(missed)}/{len(cases)}; missed: {missed}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "guard":
        run_guard_stress()
    else:
        run_validation()
