"""Convert Vehicle Energy Dataset (VED) EV/PHEV trips into the pipeline's SQLite schema (v2).

  python ved_adapter.py --raw <dir with VED_*.csv> --static <PHEV&EV xlsx> --out <dir> [--min-rows 20000] [--top 30]
  python ved_adapter.py --selftest

Ingestion-time rules (documented, applied once, recorded in the `meta` table):
  1. Plausibility filter: physically impossible readings become NULL (SOC 0% while driving, speeds > 220 km/h, ...).
  2. Engine use: a trip where the combustion engine ran is flagged `engine_trip`; for those trips energy_wh and dist_km are
     NULL, so efficiency is computed over electric-only driving (battery energy is not a PHEV's consumption otherwise).
  3. Battery-current sign is inferred from SOC and its confidence is stored.

VED has no battery temperature, tire pressure, 12 V, coolant, ADAS or DTC data: those columns are NULL, events/logs empty.
"""
import argparse
import json
import re
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

REF = datetime(2017, 11, 1)  # DayNum 1 = 2017-11-01 00:00:00 (VED README)
TELEMETRY_COLS = ["ts", "trip_id", "speed_kmh", "soc_pct", "batt_temp_c", "batt_current_a", "hvac_kw", "ambient_c",
                  "tire_psi", "v12", "cell_delta_mv", "coolant_flow_lpm", "regen_kw", "soh_pct", "odometer_km",
                  "energy_wh", "dist_km", "est_range_km"]
EXTRA_COLS = ["engine_rpm", "fuel_rate_lph", "engine_trip", "voltage_v"]
ENGINE_RPM_MIN, FUEL_MIN_LPH, ENGINE_TRIP_SHARE = 300.0, 0.2, 0.02


def _norm(c):
    return re.sub(r"[^a-z0-9]", "", c.lower())


def _find(df, *candidates):
    """First column whose normalised name equals / contains a candidate."""
    cols = {_norm(c): c for c in df.columns}
    for cand in candidates:
        k = _norm(cand)
        if k in cols:
            return cols[k]
    for cand in candidates:
        k = _norm(cand)
        for nk, orig in cols.items():
            if k in nk:
                return orig
    return None


def _read_xlsx(path):
    """Read a small .xlsx with openpyxl directly (pandas' reader insists on a newer openpyxl than is installed)."""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = list(wb.worksheets[0].iter_rows(values_only=True))
    wb.close()
    return pd.DataFrame(rows[1:], columns=[str(c) for c in rows[0]])


def load_static(xlsx):
    df = _read_xlsx(xlsx)
    vid = _find(df, "VehId")
    eng = _find(df, "EngineType")
    return pd.DataFrame({"VehId": df[vid].astype(int), "EngineType": df[eng].astype(str) if eng else "?"})


def read_dynamic(files, veh_ids=None):
    parts = []
    for f in files:
        d = pd.read_csv(f)
        v = _find(d, "VehId")
        if veh_ids is not None:
            d = d[d[v].isin(veh_ids)]
        parts.append(d)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def to_telemetry(dyn, engine_type="?"):
    """One vehicle's raw VED rows -> pipeline telemetry rows (+ attrs['meta'])."""
    c = {k: _find(dyn, *v) for k, v in {
        "veh": ("VehId",), "trip": ("Trip",), "day": ("DayNum",), "ms": ("Timestamp(ms)", "Timestamp"),
        "speed": ("Vehicle Speed[km/h]", "Vehicle Speed"), "soc": ("HV Battery SOC[%]", "HV Battery SOC"),
        "cur": ("HV Battery Current[A]", "HV Battery Current"), "volt": ("HV Battery Voltage[V]", "HV Battery Voltage"),
        "oat": ("Outside Air Temperature[DegC]", "Outside Air Temperature", "OAT"),
        "ac_kw": ("Air Conditioning Power[kW]",), "ac_w": ("Air Conditioning Power[Watts]",),
        "heat_w": ("Heater Power[Watts]", "Heater Power"), "rpm": ("Engine RPM[RPM]", "Engine RPM"),
        "fuel": ("Fuel Rate[L/hr]", "Fuel Rate")}.items()}
    d = dyn.copy()
    num = lambda col: (pd.to_numeric(d[col], errors="coerce") if col else pd.Series(np.nan, index=d.index))  # noqa: E731
    d["_trip"] = d.groupby([c["veh"], c["trip"]]).ngroup() + 1
    d = d.sort_values(["_trip", c["ms"]])
    base_day = d.groupby("_trip")[c["day"]].transform("min")
    base_ms = d.groupby("_trip")[c["ms"]].transform("min")
    offset_s = (d[c["ms"]] - base_ms) / 1000.0
    d["_ts"] = [REF + timedelta(days=float(b) - 1.0, seconds=float(o)) for b, o in zip(base_day, offset_s)]
    dt = (d.groupby("_trip")[c["ms"]].diff().fillna(0) / 1000.0).clip(lower=0, upper=10)  # long gaps are not integrated
    speed, soc, cur, volt = num(c["speed"]), num(c["soc"]), num(c["cur"]), num(c["volt"])
    oat, rpm, fuel = num(c["oat"]), num(c["rpm"]), num(c["fuel"])

    # ---- 1. plausibility filter (counts are recorded)
    removed = {}

    def clean(name, s, bad):
        removed[name] = int((bad & s.notna()).sum())
        return s.mask(bad)

    speed = clean("speed", speed, (speed < 0) | (speed > 220))
    soc = clean("soc", soc, (soc <= 0) | (soc > 100.5))  # exactly 0 means 'not reported' (impossible while driving)
    cur = clean("current", cur, cur.abs() > 600)
    volt = clean("voltage", volt, (volt < 150) | (volt > 500))
    oat = clean("ambient", oat, (oat < -40) | (oat > 55))

    # ---- 3. current sign from SOC, with confidence
    dsoc = soc.groupby(d["_trip"]).diff()
    valid = cur.notna() & dsoc.notna()
    sign, conf, agree = 1.0, "low", float("nan")
    if valid.sum() > 50:
        m_cur, m_dep = float(cur[valid].mean()), float((-dsoc[valid]).mean())
        corr = float(np.corrcoef(cur[valid], -dsoc[valid])[0, 1]) if cur[valid].std() > 0 and dsoc[valid].std() > 0 else 0.0
        if abs(m_dep) > 1e-4 and abs(m_cur) > 1e-6:
            sign = 1.0 if m_cur * m_dep > 0 else -1.0
        elif corr < 0:
            sign = -1.0
    cur_dis = cur * sign
    # confidence: in how many trips (with a clear SOC change) does mean discharge current agree with falling SOC?
    g = pd.DataFrame({"t": d["_trip"].to_numpy(), "cur": cur_dis.to_numpy(), "soc": soc.to_numpy()}).groupby("t").agg(
        cur=("cur", "mean"), s0=("soc", "first"), s1=("soc", "last"))
    dep = g.s0 - g.s1
    use = (dep.abs() > 0.5) & g.cur.notna()
    agree = float((np.sign(g.cur[use]) == np.sign(dep[use])).mean()) if use.sum() >= 10 else float("nan")
    conf = "high" if agree >= 0.8 else "low"

    # ---- A/C and heater power
    ac = pd.Series(0.0, index=d.index)
    have = pd.Series(False, index=d.index)
    for col, scale in ((c["ac_kw"], 1.0), (c["ac_w"], 1e-3), (c["heat_w"], 1e-3)):
        if col:
            v = pd.to_numeric(d[col], errors="coerce") * scale
            ac = ac.add(v.fillna(0))
            have |= v.notna()
    ac = ac.where(have)
    hvac = clean("hvac", ac, (ac < 0) | (ac > 12))

    energy_wh = volt * cur_dis * dt / 3600.0
    dist = speed * dt / 3600.0
    odometer = dist.fillna(0).cumsum()

    # ---- 2. engine trips -> electric-only efficiency
    engine_on = ((rpm > ENGINE_RPM_MIN) | (fuel > FUEL_MIN_LPH)).fillna(False).astype(float)
    share = engine_on.groupby(d["_trip"]).transform("mean")
    engine_trip = (share > ENGINE_TRIP_SHARE).astype(int)
    is_phev = str(engine_type).upper().startswith("PHEV")
    if is_phev:
        energy_wh = energy_wh.mask(engine_trip == 1)
        dist = dist.mask(engine_trip == 1)
    out = pd.DataFrame({
        "ts": d["_ts"].dt.strftime("%Y-%m-%d %H:%M:%S"), "trip_id": d["_trip"].astype(int),
        "speed_kmh": speed, "soc_pct": soc, "batt_temp_c": np.nan, "batt_current_a": cur_dis, "hvac_kw": hvac,
        "ambient_c": oat, "tire_psi": np.nan, "v12": np.nan, "cell_delta_mv": np.nan, "coolant_flow_lpm": np.nan,
        "regen_kw": np.nan, "soh_pct": np.nan, "odometer_km": odometer, "energy_wh": energy_wh, "dist_km": dist,
        "est_range_km": np.nan, "engine_rpm": rpm, "fuel_rate_lph": fuel, "engine_trip": engine_trip, "voltage_v": volt,
    })[TELEMETRY_COLS + EXTRA_COLS]
    out.attrs["current_sign"] = sign
    out.attrs["meta"] = {"engine_type": str(engine_type), "current_sign": sign, "sign_confidence": conf, "sign_trip_agreement": None if agree != agree else round(agree, 3),
                         "energy_scope": "electric-only trips" if is_phev else "all trips",
                         "trips_total": int(d["_trip"].nunique()),
                         "trips_with_engine": int(engine_trip.groupby(d["_trip"]).max().sum()),
                         "removed_readings": removed, "event_feeds": []}
    return out


def write_db(tel, path):
    path = Path(path)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    tel.to_sql("telemetry", con, index=False)
    pd.DataFrame(columns=["ts", "category", "code", "reason", "detail", "severity"]).to_sql("events", con, index=False)
    pd.DataFrame(columns=["ts", "level", "source", "text"]).to_sql("logs", con, index=False)
    con.execute("CREATE INDEX ix_tel_ts ON telemetry(ts)")
    con.execute("CREATE INDEX ix_evt_ts ON events(ts)")
    con.execute("CREATE TABLE findings(rule_id TEXT, ts_start TEXT, ts_end TEXT, duration_s REAL, peak REAL, minv REAL)")
    con.execute("CREATE TABLE meta(key TEXT, value TEXT)")
    for k, v in (tel.attrs.get("meta") or {}).items():
        con.execute("INSERT INTO meta VALUES (?,?)", (k, json.dumps(v) if isinstance(v, (dict, list)) else str(v)))
    con.commit()
    con.close()


def build(raw_dir, static_xlsx, out_dir, min_rows=20000, top=30):
    st = load_static(static_xlsx)
    ids = set(st["VehId"])
    files = sorted(Path(raw_dir).rglob("VED_*week*.csv")) or sorted(Path(raw_dir).rglob("*.csv"))
    print(f"{len(files)} weekly files; {len(ids)} EV/PHEV vehicles in static data")
    dyn = read_dynamic(files, ids)
    vcol = _find(dyn, "VehId")
    counts = dyn.groupby(vcol).size().sort_values(ascending=False)
    made = []
    for vid in counts.index[:top]:
        if counts[vid] < min_rows:
            continue
        eng = st.loc[st.VehId == vid, "EngineType"].iloc[0]
        tel = to_telemetry(dyn[dyn[vcol] == vid], eng)
        out = Path(out_dir) / f"ved_{int(vid)}.db"
        write_db(tel, out)
        m = tel.attrs["meta"]
        made.append((int(vid), eng, len(tel)))
        print(f"  {out.name}: {eng:5s} rows={len(tel):7d} trips={m['trips_total']:4d} engine-trips={m['trips_with_engine']:4d} "
              f"sign={m['current_sign']:+.0f}({m['sign_confidence']}) removed={sum(m['removed_readings'].values())}")
    return made


def selftest():
    """Fabricated VED-shaped file: column mapping, sign detection, plausibility, engine trips, database layout."""
    rng = np.random.default_rng(0)
    rows = []
    for trip in (1, 2, 3):
        soc = 80.0
        for i in range(300):
            soc -= 0.01
            engine = trip == 3
            rows.append({"DayNum": 10.4 + trip, "VehId": 7, "Trip": trip, "Timestamp(ms)": 1000 * i,
                         "Vehicle Speed[km/h]": 40 + 10 * np.sin(i / 20) if i != 5 else 400.0,  # one impossible speed
                         "Engine RPM[RPM]": 1800.0 if engine else 0.0, "Fuel Rate[L/hr]": 2.0 if engine else 0.0,
                         "Outside Air Temperature[DegC]": 3.0, "Air Conditioning Power[kW]": 0.4,
                         "Air Conditioning Power[Watts]": 400.0, "Heater Power[Watts]": 1500.0,
                         "HV Battery Current[A]": -15 + rng.normal(0, 1), "HV Battery SOC[%]": 0.0 if i == 7 else soc,
                         "HV Battery Voltage[V]": 360.0})
    dyn = pd.DataFrame(rows)
    tel = to_telemetry(dyn, "PHEV")
    m = tel.attrs["meta"]
    assert list(tel.columns) == TELEMETRY_COLS + EXTRA_COLS
    assert m["current_sign"] == -1.0, "negative-while-discharging current must be flipped"
    assert m["removed_readings"]["speed"] == 3 and m["removed_readings"]["soc"] == 3, m["removed_readings"]
    assert m["trips_with_engine"] == 1 and m["energy_scope"] == "electric-only trips"
    assert tel.loc[tel.trip_id == 3, "energy_wh"].isna().all(), "engine trip must not contribute to electric efficiency"
    assert tel.loc[tel.trip_id == 1, "energy_wh"].notna().sum() > 250
    assert abs(tel.hvac_kw.dropna().iloc[0] - 2.3) < 1e-6
    assert tel.ts.iloc[0] == "2017-11-11 09:36:00", tel.ts.iloc[0]
    ev = to_telemetry(dyn, "EV")
    assert ev.loc[ev.trip_id == 3, "energy_wh"].notna().sum() > 250, "an EV keeps every trip"
    tmp = Path(tempfile.mkdtemp()) / "ved_7.db"
    write_db(tel, tmp)
    con = sqlite3.connect(tmp)
    assert con.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0] == 900
    assert con.execute("SELECT value FROM meta WHERE key='energy_scope'").fetchone()[0] == "electric-only trips"
    print("selftest ok:", m)
    return tmp


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw")
    ap.add_argument("--static")
    ap.add_argument("--out")
    ap.add_argument("--min-rows", type=int, default=20000)
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        sys.exit(0)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    build(a.raw, a.static, a.out, a.min_rows, a.top)
