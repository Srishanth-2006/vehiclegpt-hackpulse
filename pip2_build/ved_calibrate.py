"""Task 3b: calibrate range factors on CALIBRATION vehicles only (see TASK3b_plan.md).

  python ved_calibrate.py
Writes results/ved_calibration.json. Held-out vehicles are never opened here.
"""
import json
import sqlite3
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
SPLIT = json.loads((HERE / "results" / "ved_split.json").read_text())
CAL = SPLIT["calibration"]
LOW_KMH, HIGH_KMH = 20.0, 90.0
MIN_TRIPS, MIN_KM = 3, 15.0


def load(vid):
    con = sqlite3.connect(HERE / "data" / "ved_db" / f"ved_{vid}.db")
    df = pd.read_sql("SELECT ts, trip_id, speed_kmh, hvac_kw, ambient_c, energy_wh, dist_km FROM telemetry "
                     "WHERE energy_wh IS NOT NULL AND dist_km IS NOT NULL", con)
    typ = dict(con.execute("SELECT key, value FROM meta").fetchall()).get("engine_type", "?")
    con.close()
    df["t"] = pd.to_datetime(df.ts)
    return df, typ


def window_stats(df):
    km = df.dist_km.sum()
    if km <= 0:
        return None
    return {"trips": int(df.trip_id.nunique()), "km": float(km), "eff": float(df.energy_wh.sum() / km),
            "amb": float(df.ambient_c.mean()) if df.ambient_c.notna().any() else None,
            "hvac": float(df.hvac_kw.mean()) if df.hvac_kw.notna().any() else None,
            "low": float((df.speed_kmh < LOW_KMH).mean()),
            "high": float(df.loc[df.speed_kmh >= HIGH_KMH, "dist_km"].sum() / km),
            "mean_speed": float(df.speed_kmh.mean())}


def windows(df, span=14, step=7):
    out = []
    t0, t1 = df.t.min(), df.t.max()
    end = t0 + timedelta(days=2 * span)
    while end <= t1 + timedelta(days=1):
        s, b = end - timedelta(days=span), end - timedelta(days=2 * span)
        cur, prev = df[(df.t >= s) & (df.t < end)], df[(df.t >= b) & (df.t < s)]
        c, p = window_stats(cur), window_stats(prev)
        if c and p and c["trips"] >= MIN_TRIPS and p["trips"] >= MIN_TRIPS and c["km"] >= MIN_KM and p["km"] >= MIN_KM \
                and c["amb"] is not None and p["amb"] is not None:
            out.append({"end": end.strftime("%Y-%m-%d"), "d_eff": c["eff"] / p["eff"] - 1.0,
                        "fall_t": p["amb"] - c["amb"],
                        "d_hvac": (c["hvac"] - p["hvac"]) if c["hvac"] is not None and p["hvac"] is not None else None,
                        "d_low": c["low"] - p["low"], "d_high": c["high"] - p["high"],
                        "d_speed": c["mean_speed"] - p["mean_speed"], "base_eff": p["eff"], "cur_eff": c["eff"]})
        end += timedelta(days=step)
    return out


def ols(X, y):
    X1 = np.c_[np.ones(len(X)), X]
    beta, *_ = np.linalg.lstsq(X1, y, rcond=None)
    res = y - X1 @ beta
    dof = max(len(y) - X1.shape[1], 1)
    s2 = float(res @ res) / dof
    cov = s2 * np.linalg.inv(X1.T @ X1)
    se = np.sqrt(np.diag(cov))
    r2 = 1 - float(res @ res) / float(((y - y.mean()) ** 2).sum())
    return beta, se, r2


def main():
    rows, per_vehicle = [], {}
    for vid in CAL:
        df, typ = load(vid)
        ws = windows(df)
        for w in ws:
            w["veh"], w["type"] = vid, typ
        per_vehicle[vid] = {"type": typ, "windows": len(ws)}
        rows += ws
    W = pd.DataFrame(rows)
    print(f"calibration windows: {len(W)} from {len(CAL)} vehicles:", {v: d["windows"] for v, d in per_vehicle.items()})
    W = W.dropna(subset=["d_hvac"])
    names = ["fall_t", "d_hvac", "d_low", "d_high"]
    X, y = W[names].to_numpy(), (W.d_eff * 100.0).to_numpy()
    beta, se, r2 = ols(X, y)
    model = {"intercept": float(beta[0]), "r2": float(r2), "n": int(len(W)),
             "coef": {n: {"beta": float(b), "se": float(s), "t": float(b / s)} for n, b, s in zip(names, beta[1:], se[1:])}}
    print("\nmodel: change in Wh/km (%) ~ fall in temp (C) + change in heater/A-C power (kW) + change in low-speed time share + change in high-speed distance share")
    print(f"  n={model['n']}  R2={model['r2']:.2f}  intercept={model['intercept']:+.2f}")
    for n, c in model["coef"].items():
        print(f"  {n:8s} beta={c['beta']:+8.2f}  se={c['se']:6.2f}  t={c['t']:+5.1f}")

    # feature -> expected sign (physics): colder, more heater power, more stop-and-go, more high-speed = more energy
    expected = {"fall_t": +1, "d_hvac": +1, "d_low": +1, "d_high": +1}
    kept = [n for n in names if np.sign(model["coef"][n]["beta"]) == expected[n] and abs(model["coef"][n]["t"]) >= 2.0]
    print("\nfeatures kept (right sign and |t| >= 2):", kept, "| dropped:", [n for n in names if n not in kept])

    grids = {"fall_t": [1, 2, 3, 4, 5, 6, 8], "d_hvac": [0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5],
             "d_low": [0.02, 0.04, 0.06, 0.08, 0.1, 0.15], "d_high": [0.02, 0.04, 0.06, 0.08, 0.1, 0.15]}
    thresholds, sweep = {}, {}
    for n in kept:
        tab = []
        for t in grids[n]:
            fired = W[W[n] >= t]
            prec = float((fired.d_eff > 0).mean()) if len(fired) else None
            tab.append({"threshold": t, "fired": int(len(fired)), "precision": prec})
        sweep[n] = tab
        ok = [r for r in tab if r["fired"] >= 10 and r["precision"] is not None and r["precision"] >= 0.70]
        if ok:
            thresholds[n] = min(ok, key=lambda r: r["threshold"])["threshold"]
        print(f"\n{n}: " + " | ".join(f"{r['threshold']}: n={r['fired']} p={'-' if r['precision'] is None else format(r['precision'], '.0%')}" for r in tab)
              + f"   -> chosen: {thresholds.get(n, 'none (dropped)')}")

    # Amendment A1 (decided after seeing calibration results, before the held-out set is opened): also require
    # false alarms <= 30% and coverage >= 60% ON THE CALIBRATION WINDOWS when choosing the threshold pair.
    import itertools
    stable_w, worse_w = W[W.d_eff.abs() < 0.03], W[W.d_eff >= 0.10]
    amend_tab = []
    for combo in itertools.product(*[grids[n] for n in kept]):
        th = dict(zip(kept, combo))
        precs, ok_prec = {}, True
        for n, t in th.items():
            f = W[W[n] >= t]
            precs[n] = float((f.d_eff > 0).mean()) if len(f) else None
            ok_prec &= len(f) >= 10 and precs[n] is not None and precs[n] >= 0.70
        fire = lambda df_: df_.apply(lambda w: any(w[n] >= t for n, t in th.items()), axis=1)  # noqa: E731
        fa = float(fire(stable_w).mean()) if len(stable_w) else None
        cov = float(fire(worse_w).mean()) if len(worse_w) else None
        amend_tab.append({"thresholds": th, "precision": precs, "ok_precision": bool(ok_prec), "false_alarm": fa, "coverage": cov,
                          "feasible": bool(ok_prec and fa is not None and fa <= 0.30 and cov is not None and cov >= 0.60)})
    feas = [r for r in amend_tab if r["feasible"]]
    pool = feas or [r for r in amend_tab if r["ok_precision"]]
    best = max(pool, key=lambda r: (r["coverage"] - r["false_alarm"], -sum(r["thresholds"].values())))
    print("amendment A1: feasible threshold pairs:", len(feas), "| chosen:", best["thresholds"],
          "| precision:", {k: round(v, 2) for k, v in best["precision"].items()},
          "| false alarm: %.0f%%  coverage: %.0f%%" % (best["false_alarm"] * 100, best["coverage"] * 100),
          "| meets all calibration limits:", best["feasible"])
    thresholds_original = dict(thresholds)
    thresholds = dict(best["thresholds"])

    # calibration-set diagnostics for the chosen rule set
    def fires(w):
        return [n for n, t in thresholds.items() if w[n] >= t]
    W["fired"] = W.apply(lambda w: fires(w), axis=1)
    worse = W[W.d_eff >= 0.10]
    stable = W[W.d_eff.abs() < 0.03]
    diag = {"windows": int(len(W)), "worse_windows": int(len(worse)),
            "coverage": float(worse.fired.map(bool).mean()) if len(worse) else None,
            "stable_windows": int(len(stable)),
            "false_alarm": float(stable.fired.map(bool).mean()) if len(stable) else None}
    print("\ncalibration diagnostics (NOT the held-out result):", diag)

    # sensitivities for the synthetic generator (EV 455 only: all trips are electric)
    df, _ = load(455)
    tr = df.groupby("trip_id").agg(eff=("energy_wh", "sum"), km=("dist_km", "sum"), amb=("ambient_c", "mean"),
                                    hvac=("hvac_kw", "mean"), spd=("speed_kmh", "mean")).dropna()
    tr = tr[(tr.km >= 2) & (tr.eff > 0)]
    tr["wh_km"] = tr.eff / tr.km
    sl = np.polyfit(tr.amb, tr.wh_km, 1)
    hv = np.polyfit(tr.amb, tr.hvac, 1)
    eff20 = float(np.polyval(sl, 20))
    gen = {"ev_455_trips": int(len(tr)), "eff_slope_wh_per_c": float(sl[0]), "eff_pct_per_c_at_20c": float(sl[0] / eff20 * 100),
           "hvac_slope_kw_per_c": float(hv[0]), "hvac_at_20c_kw": float(np.polyval(hv, 20)), "eff_at_20c": eff20}
    print("\ngenerator sensitivities (EV 455):", {k: round(v, 3) if isinstance(v, float) else v for k, v in gen.items()})

    out = {"split": SPLIT, "windows_per_vehicle": per_vehicle, "model": model, "kept": kept,
           "thresholds": thresholds, "thresholds_before_amendment": thresholds_original, "amendment_A1": best, "sweep": sweep, "calibration_diagnostics": diag, "generator_sensitivity": gen,
           "definitions": {"low_speed_kmh": LOW_KMH, "high_speed_kmh": HIGH_KMH, "min_trips": MIN_TRIPS, "min_km": MIN_KM}}
    (HERE / "results" / "ved_calibration.json").write_text(json.dumps(out, indent=1))
    print("\nwritten results/ved_calibration.json")


if __name__ == "__main__":
    main()
