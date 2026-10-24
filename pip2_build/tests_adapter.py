"""Adapter + pipeline-on-foreign-database test using fabricated VED-shaped data (no real data needed).

  python tests_adapter.py
Checks that the unmodified pipeline runs on a database with many absent sensors and a different date range, and the
Task 3b behaviours (H6): no-data vs zero events, plausibility filtering, electric-only PHEV scope note.
"""
import os
import pathlib
import tempfile

import numpy as np
import pandas as pd

import ved_adapter as va

rng = np.random.default_rng(1)
rows = []
for trip in range(1, 30):
    soc = 90.0
    for i in range(400):
        soc -= 0.01
        rows.append({"DayNum": 10 + trip * 0.5, "VehId": 7, "Trip": trip, "Timestamp(ms)": 1000 * i,
                     "Vehicle Speed[km/h]": 50 + 20 * np.sin(i / 30),
                     "Outside Air Temperature[DegC]": 5.0 + trip * 0.2, "Air Conditioning Power[kW]": 0.3,
                     "Heater Power[Watts]": 1000 + 30 * trip, "HV Battery Current[A]": -20 + rng.normal(0, 2),
                     "HV Battery SOC[%]": soc, "HV Battery Voltage[V]": 360.0, "Engine RPM[RPM]": 0.0,
                     "Fuel Rate[L/hr]": 0.0})
# implausible readings that must never reach an answer
rows[10]["Vehicle Speed[km/h]"] = 400.0
rows[11]["HV Battery SOC[%]"] = 0.0
tel = va.to_telemetry(pd.DataFrame(rows), "PHEV")
db = pathlib.Path(tempfile.mkdtemp()) / "ved_7.db"
va.write_db(tel, db)
os.environ["VEHICLE_DB"] = str(db)
os.environ["VEHICLE_NOW"] = tel.ts.max().replace(" ", "T")

import vehicle_rag as vr  # noqa: E402  (after the environment is set)

fails = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{detail}]" if not ok else ""))
    if not ok:
        fails.append(name)


check("pipeline uses the foreign database and clock", vr.DB.name == "ved_7.db" and vr.NOW.year == 2017, f"{vr.DB} {vr.NOW}")
n = vr.build_findings(vr.load_rulebook())
check("findings build with absent sensors", n == 0, f"{n} findings")
a = vr.Assistant()
r = a.answer("What was the average speed over the last 7 days?", use_cache=False)
check("signal lookup answers from foreign data", r["path"] == "template" and "km/h" in r["answer"], r["answer"][:100])
r = a.answer("What's the highest outside temperature?", use_cache=False)
check("ambient lookup works", "C" in r["answer"] and r["path"] == "template", r["answer"][:100])
r = a.answer("What is my battery temperature?", use_cache=False)
check("absent sensor is not invented", "47" not in r["answer"] and r["path"] in ("template", "abstain", "no_data"), r["answer"][:100])
r = a.answer("Why has my range dropped over the last two weeks?", use_cache=False)
check("range explanation runs", r["path"] in ("template", "abstain"), r["answer"][:100])

# ---- H6: no data vs zero events
r = a.answer("How many ADAS disengagements happened yesterday?", use_cache=False)
check("no ADAS feed -> 'no data', not '0 events'", "no driver-assist" in r["answer"].lower() and "0 adas" not in r["answer"].lower(), r["answer"][:100])
r = a.answer("Any fault codes?", use_cache=False)
check("no DTC feed -> 'no data', not '0 events'", "no diagnostic trouble code data" in r["answer"].lower(), r["answer"][:100])

# ---- H6: plausibility filter reached the data
r = a.answer("What was the highest speed this month?", use_cache=False)
import re  # noqa: E402
vals = [float(x) for x in re.findall(r"\d+\.\d+", r["answer"])]
check("impossible speed (400 km/h) filtered out", vals and vals[0] < 220, r["answer"][:100])
r = a.answer("What was the lowest battery charge level this month?", use_cache=False)
vals = [float(x) for x in re.findall(r"\d+\.\d+", r["answer"])]
check("SOC reported as 0% treated as not reported", vals and vals[0] > 0.0, r["answer"][:100])

# ---- H6: PHEV scope note
p = {"intent": "range_drop", "window": (vr.NOW - vr.timedelta(days=14), vr.NOW), "window_explicit": True,
     "signal": None, "q": "why has my range dropped"}
tel_ = a.branch_telemetry(p)
facts, _, _, _ = a.build_context(p, {"telemetry": tel_, "events": {"events": [], "findings": []}, "rules": [], "logs": []}, "hard")
check("PHEV efficiency states its scope", facts and "electric-only trips" in facts[0], (facts or [""])[0][:120])
print("\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
