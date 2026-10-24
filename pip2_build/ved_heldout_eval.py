"""Task 3b: evaluate the FROZEN rules on held-out vehicles (and, for reference only, on calibration vehicles).

  python ved_heldout_eval.py
Uses the pipeline's own branch_telemetry / build_context, so the real rule code is what is tested.
Pass marks H1-H5 are in TASK3b_plan.md. Output: results/ved_heldout_report.json
"""
import json
import math
import os
import sqlite3
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
SPLIT = json.loads((HERE / "results" / "ved_split.json").read_text())
os.environ["VEHICLE_DB"] = str(HERE / "data" / "ved_db" / f"ved_{SPLIT['held_out'][0]}.db")

import vehicle_rag as vr  # noqa: E402

MIN_TRIPS, MIN_KM = 3, 15.0
RULES = ("R_RANGE_COLD", "R_RANGE_HVAC")


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(max(0, c - h), 2), round(min(1, c + h), 2)]


def load(vid):
    con = sqlite3.connect(HERE / "data" / "ved_db" / f"ved_{vid}.db")
    df = pd.read_sql("SELECT ts, trip_id, dist_km FROM telemetry WHERE energy_wh IS NOT NULL AND dist_km IS NOT NULL", con)
    meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
    con.close()
    df["t"] = pd.to_datetime(df.ts)
    return df, meta


def eligible(df, s, e):
    sub = df[(df.t >= s) & (df.t < e)]
    return sub.trip_id.nunique() >= MIN_TRIPS and sub.dist_km.sum() >= MIN_KM


def evaluate_vehicle(a, vid):
    vr.DB = HERE / "data" / "ved_db" / f"ved_{vid}.db"
    a._meta_cache, a._feed_cache = {}, {}
    df, meta = load(vid)
    out = []
    if df.empty:
        return out, meta
    end = df.t.min() + timedelta(days=28)
    ef = a.effects
    while end <= df.t.max() + timedelta(days=1):
        s, b = end - timedelta(days=14), end - timedelta(days=28)
        if eligible(df, s, end) and eligible(df, b, s):
            p = {"intent": "range_drop", "window": (s.to_pydatetime(), end.to_pydatetime()), "window_explicit": True,
                 "signal": None, "q": "why has my range dropped"}
            tel = a.branch_telemetry(p)
            rec, base = tel["recent"], tel.get("base", {})
            if rec.get("eff") and base.get("eff") and not tel.get("split_window") and rec.get("amb") is not None \
                    and base.get("amb") is not None and rec.get("hvac") is not None and base.get("hvac") is not None:
                _, _, triggered, explain = a.build_context(
                    p, {"telemetry": tel, "events": {"events": [], "findings": []}, "rules": [], "logs": []}, "hard")
                d_eff = (rec["eff"] / base["eff"] - 1.0) * 100.0
                fall_t, d_hv = base["amb"] - rec["amb"], rec["hvac"] - base["hvac"]
                pred = ef["intercept"] + ef["b_temp"] * fall_t + ef["b_hvac"] * d_hv
                out.append({"end": end.strftime("%Y-%m-%d"), "d_eff": d_eff, "fall_t": fall_t, "d_hvac": d_hv, "pred": pred,
                            "fired": [r for r in triggered if r in RULES],
                            "has_split_text": any("Rough split" in x for x in explain)})
        end += timedelta(days=7)
    return out, meta


def summarise(ws):
    f = lambda k, n: (k / n) if n else None  # noqa: E731
    out = {"windows": len(ws)}
    for r in RULES:
        fired = [w for w in ws if r in w["fired"]]
        k = sum(w["d_eff"] > 0 for w in fired)
        out[r] = {"fired": len(fired), "precision": f(k, len(fired)), "ci": wilson(k, len(fired))}
    anyf = [w for w in ws if w["fired"]]
    k = sum(w["d_eff"] > 0 for w in anyf)
    out["any_rule"] = {"fired": len(anyf), "precision": f(k, len(anyf)), "ci": wilson(k, len(anyf))}
    worse = [w for w in ws if w["d_eff"] >= 10.0]
    k = sum(bool(w["fired"]) for w in worse)
    out["coverage"] = {"worse_windows": len(worse), "explained": k, "value": f(k, len(worse)), "ci": wilson(k, len(worse))}
    stable = [w for w in ws if abs(w["d_eff"]) < 3.0]
    k = sum(bool(w["fired"]) for w in stable)
    out["false_alarm"] = {"stable_windows": len(stable), "fired": k, "value": f(k, len(stable)), "ci": wilson(k, len(stable))}
    if len(ws) >= 5:
        x, y = np.array([w["pred"] for w in ws]), np.array([w["d_eff"] for w in ws])
        out["pred_corr"] = float(np.corrcoef(x, y)[0, 1]) if x.std() > 0 and y.std() > 0 else None
    return out


def main():
    a = vr.Assistant()
    report = {"split": SPLIT, "thresholds": {r: a.rule_by_id[r]["detect"] for r in RULES}, "effects": a.effects,
              "held_out": {}, "calibration_reference": {}}
    pooled = {"held_out": [], "held_out_EV": [], "held_out_PHEV": [], "calibration": []}
    for role in ("held_out", "calibration"):
        for vid in SPLIT[role]:
            ws, meta = evaluate_vehicle(a, vid)
            typ = meta.get("engine_type", "?")
            key = "held_out" if role == "held_out" else "calibration_reference"
            report[key][str(vid)] = {"type": typ, **summarise(ws), "detail": ws}
            if role == "held_out":
                pooled["held_out"] += ws
                pooled["held_out_EV" if typ == "EV" else "held_out_PHEV"] += ws
            else:
                pooled["calibration"] += ws
            print(f"{role:11s} vehicle {vid:>4d} ({typ:4s}) windows={len(ws)}", flush=True)
    report["pooled"] = {k: summarise(v) for k, v in pooled.items()}
    out = HERE / "results" / "ved_heldout_report.json"
    out.write_text(json.dumps(report, indent=1, default=str))
    print("written", out)


if __name__ == "__main__":
    main()
