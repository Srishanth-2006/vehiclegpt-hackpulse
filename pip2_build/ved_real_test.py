"""Task 3: validate the pipeline on real vehicle data (VED). Implements R1-R5 from TASK3_realdata_plan.md.

  python ved_real_test.py            # all converted vehicles in data/ved_db
Pass marks were fixed before the data was opened; see TASK3_realdata_plan.md.
"""
import json
import os
import sqlite3
import statistics as st
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
DBS = sorted((HERE / "data" / "ved_db").glob("ved_*.db"))
assert DBS, "no converted databases: run ved_adapter.py first"
os.environ["VEHICLE_DB"] = str(DBS[0])
os.environ["VEHICLE_NOW"] = "2018-11-09T00:00:00"

import vehicle_rag as vr  # noqa: E402

STATIC = {}
try:
    from ved_adapter import load_static
    s = load_static(HERE / "data" / "ved" / "VED_Static_Data_PHEV&EV.xlsx")
    STATIC = dict(zip(s.VehId, s.EngineType))
except Exception as e:  # noqa
    print("static file not read:", e)

FMT = "%Y-%m-%d %H:%M:%S"
RANGE_RULES = ("R_RANGE_COLD", "R_RANGE_HVAC", "R_RANGE_HIGHWAY")
report = {"vehicles": {}, "R1": {}, "R2": {}, "R3": {}, "R4": {}, "R5": {}}


def veh_id(path):
    return int(path.stem.split("_")[1])


def load_tel(path):
    con = sqlite3.connect(path)
    df = pd.read_sql("SELECT ts, trip_id, speed_kmh, soc_pct, batt_current_a, hvac_kw, ambient_c, energy_wh, dist_km, odometer_km "
                     "FROM telemetry", con)
    con.close()
    df["t"] = pd.to_datetime(df["ts"])
    return df


def trips_table(df):
    ok = df.energy_wh.notna() & df.dist_km.notna()
    g = df[ok].groupby("trip_id")
    t = pd.DataFrame({"start": g.t.min(), "end": g.t.max(), "energy": g.energy_wh.sum(), "dist": g.dist_km.sum(),
                      "rows": g.size(), "oat": g.ambient_c.mean(), "hvac": g.hvac_kw.mean(),
                      "speed": df[ok].groupby("trip_id").speed_kmh.mean()})
    t["eff"] = t.energy / t.dist
    return t[(t.dist >= 2.0) & (t.energy > 0)]


# ---------------------------------------------------------------- R1
def r1_temperature(trips):
    t = trips.dropna(subset=["oat", "eff", "speed"])
    t = t[(t.eff > 20) & (t.eff < 600)]
    if len(t) < 30:
        return None
    r = float(np.corrcoef(t.oat, t.eff)[0, 1])
    # slope as % of the efficiency at 20 C, simple and controlled for mean speed
    A = np.c_[np.ones(len(t)), t.oat, t.speed, t.speed ** 2]
    coef, *_ = np.linalg.lstsq(A, t.eff.to_numpy(), rcond=None)
    ref = float(np.polyval([coef[3], coef[2], coef[0] + coef[1] * 20], t.speed.mean()))
    simple = np.polyfit(t.oat, t.eff, 1)
    eff20 = float(np.polyval(simple, 20))
    return {"n_trips": int(len(t)), "pearson_r": round(r, 3), "slope_wh_per_c_simple": round(float(simple[0]), 2),
            "slope_pct_per_c_simple": round(float(simple[0]) / eff20 * 100, 2) if eff20 else None,
            "slope_wh_per_c_controlled": round(float(coef[1]), 2),
            "slope_pct_per_c_controlled": round(float(coef[1]) / ref * 100, 2) if ref else None}


# ---------------------------------------------------------------- R2 / R5
def rolling_windows(a, trips, step_days=7, span=14):
    out = []
    if trips.empty:
        return out
    t0, t1 = trips.start.min(), trips.end.max()
    end = t0 + timedelta(days=2 * span)
    while end <= t1 + timedelta(days=1):
        s, b = end - timedelta(days=span), end - timedelta(days=2 * span)
        cur = trips[(trips.start >= s) & (trips.start < end)]
        prev = trips[(trips.start >= b) & (trips.start < s)]
        if len(cur) >= 4 and len(prev) >= 4 and cur.dist.sum() >= 30 and prev.dist.sum() >= 30:
            p = {"intent": "range_drop", "window": (s.to_pydatetime(), end.to_pydatetime()), "window_explicit": True,
                 "signal": None, "q": "why has my range dropped"}
            tel = a.branch_telemetry(p)
            rec, base = tel["recent"], tel.get("base", {})
            if rec.get("eff") and base.get("eff") and not tel.get("split_window"):
                facts, causes, triggered, explain = a.build_context(p, {"telemetry": tel, "events": {"events": [], "findings": []},
                                                                        "rules": [], "logs": []}, "hard")
                out.append({"end": end.strftime("%Y-%m-%d"), "eff_change": rec["eff"] / base["eff"] - 1.0,
                            "rec_eff": rec["eff"], "base_eff": base["eff"],
                            "d_amb": (base["amb"] - rec["amb"]) if base.get("amb") is not None and rec.get("amb") is not None else None,
                            "triggered": [r for r in triggered if r in RANGE_RULES]})
        end += timedelta(days=step_days)
    return out


def summarise_windows(ws):
    cold = [w for w in ws if "R_RANGE_COLD" in w["triggered"]]
    hv = [w for w in ws if "R_RANGE_HVAC" in w["triggered"]]
    hw = [w for w in ws if "R_RANGE_HIGHWAY" in w["triggered"]]
    worse = [w for w in ws if w["eff_change"] >= 0.10]
    stable = [w for w in ws if abs(w["eff_change"]) < 0.03]
    frac = lambda num, den: (num / den) if den else None  # noqa: E731
    return {
        "windows": len(ws),
        "cold_fired": len(cold), "cold_precision": frac(sum(w["eff_change"] > 0 for w in cold), len(cold)),
        "hvac_fired": len(hv), "hvac_precision": frac(sum(w["eff_change"] > 0 for w in hv), len(hv)),
        "highway_fired": len(hw), "highway_precision": frac(sum(w["eff_change"] > 0 for w in hw), len(hw)),
        "worse_windows": len(worse), "coverage": frac(sum(bool(w["triggered"]) for w in worse), len(worse)),
        "stable_windows": len(stable), "false_alarm_rate": frac(sum(bool(w["triggered"]) for w in stable), len(stable)),
        "mean_abs_change": float(np.mean([abs(w["eff_change"]) for w in ws])) if ws else None}


def pool(ws_list):
    return summarise_windows([w for ws in ws_list for w in ws])


# ---------------------------------------------------------------- R3
def r3_signal_lookups(a, df, rng, n=40):
    """Ask the pipeline's signal-lookup path and compare with pandas on the same window."""
    cols = {"speed": ("speed_kmh", "km/h"), "state_of_charge": ("soc_pct", "%"), "ambient_temperature": ("ambient_c", "C"),
            "battery_current": ("batt_current_a", "A"), "hvac_power": ("hvac_kw", "kW")}
    lex = a.lexicon.signals
    t0, t1 = df.t.min(), df.t.max()
    results = []
    for _ in range(n):
        concept = rng.choice(list(cols))
        col = cols[concept][0]
        agg = rng.choice(["avg", "max", "min"])
        span = int(rng.choice([7, 14, 30]))
        end = t0 + (t1 - t0) * float(rng.uniform(0.3, 1.0))
        start = end - timedelta(days=span)
        sub = df[(df.t >= start) & (df.t < end)][col].dropna()
        meta = lex[concept]
        ov = {"intent": "signal_lookup", "aggregate": agg, "window": (start.to_pydatetime(), end.to_pydatetime()),
              "signal": {"concept": concept, "column": meta["column"], "unit": meta["unit"], "label": meta["label"]}}
        r = a.answer("average speed", use_cache=False, override=ov)
        if sub.empty:
            ok = "no" in r["answer"].lower() and "readings" in r["answer"].lower()
            results.append({"concept": concept, "agg": agg, "ok": ok, "kind": "empty-window",
                            "detail": r["answer"][:80] if not ok else ""})
            continue
        exp = {"avg": sub.mean(), "max": sub.max(), "min": sub.min()}[agg]
        nums = [float(x) for x in __import__("re").findall(r"-?\d+(?:\.\d+)?", r["answer"].split(":")[1] if ":" in r["answer"] else r["answer"])]
        ok = any(abs(x - exp) <= 0.06 for x in nums[:1])
        results.append({"concept": concept, "agg": agg, "ok": ok, "kind": "value", "exp": round(float(exp), 3),
                        "got": nums[:1], "detail": "" if ok else r["answer"][:100]})
    return results


def r3_natural_language(path, df):
    """Run real natural-language questions in a fresh process whose clock is the end of this vehicle's data."""
    end = df.t.max().strftime("%Y-%m-%dT%H:%M:%S")
    code = f'''
import json, os
import vehicle_rag as vr
a = vr.Assistant()
qs = ["What was the average speed over the last 14 days?", "What was the highest outside temperature in the last 30 days?",
      "What was the lowest battery charge level last week?", "average outside temperature over the last two weeks",
      "What is my battery temperature?", "How many ADAS disengagements happened yesterday?",
      "Why has my driving range reduced over the last two weeks?", "Any fault codes?"]
out = []
for q in qs:
    r = a.answer(q, use_cache=False)
    out.append({{"q": q, "path": r["path"], "answer": r["answer"][:200]}})
print("@@" + json.dumps(out))
'''
    env = dict(os.environ, VEHICLE_DB=str(path), VEHICLE_NOW=end, PYTHONWARNINGS="ignore", PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, "-c", code], env=env, cwd=HERE, capture_output=True, text=True, encoding="utf-8")
    for line in p.stdout.splitlines():
        if line.startswith("@@"):
            return json.loads(line[2:]), end
    return [{"q": "(failed)", "path": "error", "answer": (p.stderr or p.stdout)[-300:]}], end


# ---------------------------------------------------------------- main
def main():
    t_start = time.time()
    a = vr.Assistant()
    rng = np.random.default_rng(11)
    per_vehicle_windows, r3_all, r4_errors = {}, [], []
    for path in DBS:
        vid = veh_id(path)
        kind = STATIC.get(vid, "?")
        vr.DB = path
        df = load_tel(path)
        trips = trips_table(df)
        cover = {c: float(df[c].notna().mean()) for c in ("speed_kmh", "soc_pct", "batt_current_a", "hvac_kw", "ambient_c")}
        report["vehicles"][vid] = {"type": kind, "rows": int(len(df)), "trips": int(len(trips)),
                                   "days": float((df.t.max() - df.t.min()).days), "coverage": {k: round(v, 2) for k, v in cover.items()},
                                   "median_trip_wh_per_km": float(trips.eff.median()) if len(trips) else None}
        try:
            ws = rolling_windows(a, trips)
            per_vehicle_windows[vid] = ws
            report["R2"][vid] = summarise_windows(ws)
            r1 = r1_temperature(trips)
            if r1:
                report["R1"][vid] = {"type": kind, **r1}
            res = r3_signal_lookups(a, df, rng)
            r3_all += res
            # absent sensor must not be invented
            p = {"intent": "battery_temp", "window": (df.t.min().to_pydatetime(), df.t.max().to_pydatetime()),
                 "window_explicit": True, "signal": None, "q": "battery temperature"}
            tel = a.branch_telemetry(p)
            facts, *_ = a.build_context(p, {"telemetry": tel, "events": {"events": [], "findings": []}, "rules": [], "logs": []}, "medium")
            report["R4"][vid] = {"absent_sensor_text": facts[0] if facts else None,
                                 "invented": not (facts and "no battery temperature" in facts[0].lower())}
        except Exception as e:  # noqa
            r4_errors.append({"vehicle": vid, "error": repr(e)})
            print("ERROR on", vid, repr(e))
        print(f"vehicle {vid} ({kind}): rows={len(df)} trips={len(trips)} windows={len(per_vehicle_windows.get(vid, []))}", flush=True)

    ev_ids = [v for v, k in STATIC.items() if str(k).upper().startswith("EV") and v in per_vehicle_windows]
    phev_ids = [v for v in per_vehicle_windows if v not in ev_ids]
    report["R2_pooled_EV"] = pool([per_vehicle_windows[v] for v in ev_ids])
    report["R2_pooled_PHEV"] = pool([per_vehicle_windows[v] for v in phev_ids])
    report["R2_pooled_all"] = pool(list(per_vehicle_windows.values()))
    report["R3"] = {"n": len(r3_all), "pass": sum(r["ok"] for r in r3_all),
                    "failures": [r for r in r3_all if not r["ok"]][:10]}
    report["R4"]["errors"] = r4_errors
    report["R4"]["invented_any"] = any(v.get("invented") for v in report["R4"].values() if isinstance(v, dict) and "invented" in v)
    # natural-language spot check on the vehicle with most data per type
    nl = {}
    for vid in ([ev_ids[0]] if ev_ids else []) + [max(phev_ids, key=lambda v: report["vehicles"][v]["rows"])] if phev_ids else []:
        path = next(p for p in DBS if veh_id(p) == vid)
        nl[vid] = r3_natural_language(path, load_tel(path))
    report["R3_natural_language"] = {str(k): {"now": v[1], "answers": v[0]} for k, v in nl.items()}
    report["seconds"] = round(time.time() - t_start, 1)
    out = HERE / "results" / "ved_real_report.json"
    out.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print("report written:", out)


if __name__ == "__main__":
    main()
