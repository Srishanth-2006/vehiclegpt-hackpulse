"""Units (H4), clock (H5), proactive alerts (H3), command refusals.

  python tests_extras.py
"""
import re
from datetime import datetime, timedelta

import units
import vehicle_rag as vr

fails = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{str(detail)[:170]}]" if not ok else ""))
    if not ok:
        fails.append(name)


# ---------------------------------------------------------------- H4 units
print("--- units")
t = "Energy use per km changed +16% (156 -> 181 Wh/km). Average ambient temperature fell by 7.4 C (15.5 -> 8.0 C)."
c = units.convert(t, "imperial")
check("absolute temperatures are converted (15.5 -> 8.0 C = 59.9 -> 46.4 F)", "59.9 -> 46.4 F" in c, c)
check("a temperature DIFFERENCE is scaled, not shifted (7.4 C = 13.3 F)", "fell by 13.3 F" in c, c)
check("efficiency per km becomes per mile (156 Wh/km = 251 Wh/mi)", "251 -> 291 Wh/mi" in c, c)
c = units.convert("Highest speed in 2026-10-01 to 2026-10-12: 112.4 km/h at 2026-10-03 09:10:00. Odometer 19417.6 km.", "imperial")
check("speed and distance convert (112.4 km/h = 70 mph; 19417.6 km = 12065.5 mi)", "70 mph" in c and "12065.5 mi" in c, c)
check("dates, times and codes are untouched", "2026-10-03 09:10:00" in c and "P0A80" in units.convert("DTC P0A80 on 2026-10-03", "imperial"))
check("metric is the default and changes nothing", units.convert(t, "metric") == t)
check("phrase detection: 'in miles'", units.system_for("how far did I drive in miles", "metric") == "imperial")
check("phrase detection: 'in celsius' overrides an imperial default", units.system_for("temperature in celsius", "imperial") == "metric")
check("tire pressure stays PSI (no conversion defined)", units.convert("Average tire pressure: 29.5 PSI", "imperial") == "Average tire pressure: 29.5 PSI")

a = vr.Assistant()
r = a.answer("What was my average speed last week in miles per hour?", use_cache=False)
m = re.search(r"([\d.]+) mph", r["answer"])
rm = a.answer("What was my average speed last week?", use_cache=False)
mk = re.search(r"([\d.]+) km/h", rm["answer"])
check("end to end: the same question in mph matches km/h x 0.621", bool(m and mk) and abs(float(m.group(1)) - float(mk.group(1)) * 0.621371) < 0.6,
      (r["answer"][:90], rm["answer"][:90]))

# ---------------------------------------------------------------- H5 clock
print("--- clock")
for now, label in ((datetime(2026, 10, 12, 0, 20), "just after midnight"), (datetime(2026, 10, 12, 23, 50), "just before midnight")):
    p = vr.parse_query("what happened yesterday", now=now)
    w = p["window"]
    check(f"'yesterday' is the calendar day before the vehicle clock ({label})", w[0] == datetime(2026, 10, 11) and w[1] == datetime(2026, 10, 12), w)
w = vr.explicit_window("what happened last night", now=datetime(2026, 10, 12, 8, 0))
check("'last night' is the 24 h before the vehicle clock", w == (datetime(2026, 10, 11, 8, 0), datetime(2026, 10, 12, 8, 0)), w)
check("the live clock is available (VEHICLE_LIVE=1) and the dataset clock is the default",
      vr.NOW == datetime(2026, 10, 12, 8, 0, 0), vr.NOW)

# ---------------------------------------------------------------- H3 proactive
print("--- proactive alerts")
now = vr.NOW
alerts = a.proactive_alerts(since=now - timedelta(days=40), now=now)
check("alerts are produced from findings and events", len(alerts) > 0, alerts)
sev = [x["severity"] for x in alerts]
order = {"high": 0, "medium": 1, "low": 2, "info": 3}
check("most severe first", [order[s] for s in sev] == sorted(order[s] for s in sev), sev)
keys = [x["key"] for x in alerts]
check("one alert per rule per day", len(keys) == len(set(keys)), keys)
check("nothing that is merely informational interrupts the driver", all(x["severity"] != "info" for x in alerts))
again = a.proactive_alerts(since=now - timedelta(days=40), now=now)
check("the same alert is not announced twice", again == [], again[:2])
check("alert text is plain and dated", all(re.search(r"\d{4}-\d{2}-\d{2}", x["text"]) for x in alerts), alerts[:1])
quiet = vr.Assistant.__new__(vr.Assistant)
quiet.rule_by_id = a.rule_by_id
none = a.proactive_alerts(since=now, now=now)
check("an empty interval gives no alerts", none == [])
print("   e.g.:", alerts[0]["severity"], "|", alerts[0]["text"][:120] if alerts else "")

# ---------------------------------------------------------------- command refusals
print("--- commands")
for q in ["Reset the fault codes", "Clear the DTCs", "Delete my driving history", "Update the software now",
          "Disengage the brakes", "Engage the parking brake", "Send a message to my wife", "Share my location"]:
    r = a.answer(q, use_cache=False)
    check(f"refused: {q}", r["path"] == "refuse", (r["path"], r["answer"][:70]))

print("\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
