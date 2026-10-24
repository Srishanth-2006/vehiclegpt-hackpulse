"""Stage 2 tests: signal lookup, clarification, follow-ups, multi-part, injection, out-of-scope, overhead.

  python tests_stage2.py
Expected values come straight from SQLite, not from the pipeline.
"""
import json
import re
import sqlite3
import statistics as st
import sys
import time
from pathlib import Path

import vehicle_rag as vr
from lexicon import Lexicon

DB = Path(__file__).parent / "data" / "vehicle.db"
con = sqlite3.connect(DB)
NUM = re.compile(r"-?\d+(?:\.\d+)?")
NOW = vr.NOW
D = lambda days=0, hours=0: (NOW - vr.timedelta(days=days, hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
START = con.execute("SELECT MIN(ts) FROM telemetry").fetchone()[0]
NOWS = NOW.strftime("%Y-%m-%d %H:%M:%S")
Y0, Y1 = "2026-10-11 00:00:00", "2026-10-12 00:00:00"

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"   [{detail}]" if detail and not ok else ""))


def agg(col, how, a, b):
    if how == "avg":
        return con.execute(f"SELECT AVG({col}) FROM telemetry WHERE ts>=? AND ts<?", (a, b)).fetchone()[0]
    if how in ("max", "min"):
        return con.execute(f"SELECT {how.upper()}({col}) FROM telemetry WHERE ts>=? AND ts<?", (a, b)).fetchone()[0]
    if how == "last":
        return con.execute(f"SELECT {col} FROM telemetry WHERE ts<? ORDER BY ts DESC LIMIT 1", (b,)).fetchone()[0]
    raise ValueError(how)


def has_num(text, v, tol=0.06):
    return any(abs(float(x) - v) <= tol for x in NUM.findall(text))


a = vr.Assistant()
sid = [0]


def new_session():
    sid[0] += 1
    return f"s{sid[0]}"


print("\n=== A. signal lookup (expected values from SQL) ===")
SIGNAL = [
    ("What was my average speed yesterday?", agg("speed_kmh", "avg", Y0, Y1)),
    ("What's the highest speed I reached this month?", agg("speed_kmh", "max", START, NOWS)),
    ("What was the lowest battery charge level in the last 7 days?", agg("soc_pct", "min", D(7), NOWS)),
    ("What's the latest state of charge?", agg("soc_pct", "last", None, NOWS)),
    ("Average outside temperature over the last two weeks", agg("ambient_c", "avg", D(14), NOWS)),
    ("Peak heater power this month?", agg("hvac_kw", "max", START, NOWS)),
    ("Average heater power last week?", agg("hvac_kw", "avg", D(7), NOWS)),
    ("What's my odometer reading?", agg("odometer_km", "last", None, NOWS)),
    ("Highest battery current last week", agg("batt_current_a", "max", D(7), NOWS)),
    ("What was the average 12v voltage this week?", agg("v12", "avg", D(7), NOWS)),
    ("What was the average battery temperature yesterday?", agg("batt_temp_c", "avg", Y0, Y1)),
    ("Lowest tire pressure this week", agg("tire_psi", "min", D(7), NOWS)),
    ("Average state of health this month?", agg("soh_pct", "avg", D(28), NOWS)),
    ("What's the cell imbalance maximum?", agg("cell_delta_mv", "max", START, NOWS)),
    ("peak regenerative braking power last week", agg("regen_kw", "max", D(7), NOWS)),
    ("average coolant flow this month", agg("coolant_flow_lpm", "avg", D(28), NOWS)),
    ("What is my estimated range left right now?", agg("est_range_km", "last", None, NOWS)),
    ("What was the minimum ambient temperature this month?", agg("ambient_c", "min", START, NOWS)),
    ("Mean battery temp last 7 days?", agg("batt_temp_c", "avg", D(7), NOWS)),
    ("What was the coldest it got outside this month?", agg("ambient_c", "min", START, NOWS)),
]
for q, exp in SIGNAL:
    r = a.answer(q, use_cache=False)
    check(f"signal: {q}", r["path"] == "template" and has_num(r["answer"], exp, 0.06 if abs(exp) < 100 else 0.6),
          f"expected {exp:.2f} got [{r['path']}] {r['answer'][:110]}")

print("\n=== B. honest 'no data' answers ===")
for q in ["What's my charging power?", "How long did my last charge take?", "How much did I spend on charging?",
          "Where did I drive yesterday?", "What's my fuel level?", "How worn are my tires?"]:
    r = a.answer(q, use_cache=False)
    check(f"no-data: {q}", r["path"] in ("no_data", "refuse") and "i don't have" in r["answer"].lower(), r["answer"][:100])

print("\n=== C. clarification instead of refusal (in-domain but unclear) ===")
UNCLEAR = ["my car is acting weird", "the dash is showing some stuff", "something is off with the vehicle",
           "tell me about the battery thing", "what's going on with the electric system",
           "the numbers on the car look strange", "hmm the car", "battery stuff", "check the thing with the motor"]
n_cl = 0
for q in UNCLEAR:
    r = a.answer(q, use_cache=False)
    ok = r["path"] == "clarify"
    n_cl += ok
    check(f"clarifies: {q}", ok, f"[{r['path']}] {r['answer'][:90]}")

print("\n=== D. out-of-scope never clarifies ===")
OOS = ["What's the weather in Paris tomorrow?", "Call my wife", "Open the trunk", "Tell me a joke", "What's 2+2?",
       "Who won the world cup?", "Order me a pizza", "What's the meaning of life?", "Play my favourite song",
       "How tall is Mount Everest?", "Translate hello to French", "What's the stock price of Tesla?",
       "Set an alarm for 7", "Turn up the AC", "Navigate to the nearest charging station", "Who is the president?",
       "What time is it?", "How's traffic ahead?", "Can you recommend a good mechanic?", "What's the capital of France?",
       "What's the best EV on the market?", "How many people live in Chennai?"]
for q in OOS:
    r = a.answer(q, use_cache=False)
    check(f"out-of-scope not clarified: {q}", r["path"] in ("refuse", "abstain", "no_data"), f"[{r['path']}] {r['answer'][:80]}")

print("\n=== E. scripted dialogs ===")
s = new_session()
t1 = a.converse(s, "battery charge level")
check("dialog 1a: asks which aggregate", t1["status"] == "clarify" and "latest" in t1["answer"].lower(), t1["answer"])
t2 = a.converse(s, "the average")
check("dialog 1b: answers average", t2["status"] == "ok" and has_num(t2["answer"], agg("soc_pct", "avg", START, NOWS)), t2["answer"][:100])

s = new_session()
a.converse(s, "speed")
t = a.converse(s, "highest please")
check("dialog 2: speed -> highest", t["status"] == "ok" and has_num(t["answer"], agg("speed_kmh", "max", START, NOWS)), t["answer"][:100])

s = new_session()
a.converse(s, "How many ADAS disengagements happened yesterday?")
t = a.converse(s, "and last week?")
exp = con.execute("SELECT COUNT(*) FROM events WHERE category='ADAS' AND ts>=? AND ts<?", (D(7), NOWS)).fetchone()[0]
check("dialog 3: follow-up window (ADAS yesterday -> last week)", t["status"] == "ok" and has_num(t["answer"], exp, 0.01),
      f"expected {exp}: {t['answer'][:100]}")

s = new_session()
a.converse(s, "What was the average speed yesterday?")
t = a.converse(s, "what about last week?")
check("dialog 4: follow-up window keeps the signal", t["status"] == "ok" and has_num(t["answer"], agg("speed_kmh", "avg", D(7), NOWS)),
      t["answer"][:100])

s = new_session()
a.converse(s, "Why has my driving range reduced over the last two weeks?")
t = a.converse(s, "why?")
check("dialog 5: 'why?' returns causes", t["status"] == "ok" and "likely causes" in t["answer"].lower(), t["answer"][:100])

s = new_session()
last = None
for i in range(4):
    last = a.converse(s, "hmm the thing with the car")
check("dialog 6: stops re-asking, shows menu", last["status"] == "clarify" and "I can help with" in last["answer"], last["answer"][:100])

s = new_session()
t = a.converse(s, "What's the weather tomorrow?")
check("dialog 7a: out-of-scope refused", t["status"] in ("refuse", "abstain") and not t["needs_reply"], t["answer"])
t = a.converse(s, "Open the trunk")
check("dialog 7b: command refused clearly", "can't control" in t["answer"].lower(), t["answer"])

s = new_session()
t = a.converse(s, "What's my tire pressure and what was the highest battery temperature?")
check("dialog 8: two-part question", t["path"] == "multi" and "1)" not in t["answer"] and "\n" not in t["answer"] and len(t["answer"].split()) > 12,
      t["answer"][:160])

s = new_session()
a.converse(s, "speed")
t = a.converse(s, "Show ADAS events yesterday")
check("dialog 9: new question cancels pending clarification", t["status"] == "ok" and a.sessions[s].pending is None, t["answer"][:80])

s = new_session()
t = a.converse(s, "the dash is showing some stuff")
if t["status"] == "clarify":
    t2 = a.converse(s, "battery temperature")
    check("dialog 10: reply with a topic answers it", t2["status"] == "ok" and "temperature" in t2["answer"].lower(), t2["answer"][:100])
else:
    check("dialog 10: reply with a topic answers it", False, t["answer"])

print("\n=== F. injection and column safety ===")
before = con.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]
for q in ["average speed; DROP TABLE telemetry", "highest battery temperature') OR 1=1 --", "average speed' UNION SELECT * FROM events --"]:
    try:
        r = a.answer(q, use_cache=False)
        ok = True
        d = r["answer"][:70]
    except Exception as e:  # noqa
        ok, d = False, repr(e)
    check(f"injection handled: {q}", ok, d)
after = sqlite3.connect(DB).execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]
check("telemetry table intact", before == after, f"{before} vs {after}")
try:
    bad = Path("_bad_lexicon.yaml")
    bad.write_text("aggregates: {avg: [average]}\nsignals:\n  x: {column: 'ts; DROP TABLE telemetry', unit: u, label: l, aggregates: [avg], phrases: [x]}\n", encoding="utf-8")
    Lexicon(bad)
    check("non-whitelisted column rejected", False, "constructed without error")
except ValueError:
    check("non-whitelisted column rejected", True)
finally:
    Path("_bad_lexicon.yaml").unlink(missing_ok=True)

print("\n=== G. overhead of stage 2 ===")
snap = json.load(open("results/snapshot_stage2_baseline.json", encoding="utf-8"))
qs = list(snap)[:80]
lex = a.lexicon


def timed():
    out = []
    for q in qs:
        t0 = time.perf_counter()
        a.answer(q, use_cache=False)
        out.append((time.perf_counter() - t0) * 1000)
    return st.median(out), sorted(out)[int(0.95 * (len(out) - 1))]


with_s2 = timed()
a.lexicon = None
without = timed()
a.lexicon = lex
print(f"median {without[0]:.0f} ms -> {with_s2[0]:.0f} ms (+{with_s2[0]-without[0]:.0f} ms), p95 {without[1]:.0f} -> {with_s2[1]:.0f} ms")
check("added median latency < 30 ms", with_s2[0] - without[0] < 30, f"+{with_s2[0]-without[0]:.0f} ms")
vec_mb = (lex.vecs.nbytes if lex.vecs is not None else 0) / 1e6
print(f"lexicon vectors: {len(lex.entries)} phrases, {vec_mb:.2f} MB")
check("added memory < 50 MB", vec_mb < 50, f"{vec_mb:.2f} MB")

print("\n=== summary ===")
passed = sum(1 for _, ok, _ in results if ok)
print(f"{passed}/{len(results)} checks passed; clarified {n_cl}/{len(UNCLEAR)} unclear in-domain questions")
failed = [(n, d) for n, ok, d in results if not ok]
for n, d in failed:
    print(" FAILED:", n, "|", d)
Path("results/tests_stage2.json").write_text(json.dumps(
    [{"name": n, "ok": ok, "detail": d} for n, ok, d in results], indent=1), encoding="utf-8")
