"""Synthetic EV dataset (28 days) with research-grounded scenarios.

Outputs (in ./data):
  vehicle.db        SQLite: telemetry, events, logs
  telemetry.csv, events.csv, logs.txt
  ground_truth.json facts computed from the generated data (used by the eval set)

Scenarios (see research_notes.md):
  S1  gradual range loss: cooling ambient + more heater use + slow tire leak (days 14-27)
  S2  battery over-temperature on a highway trip with low coolant flow (day 12)
  S3  cell imbalance building up, P0A80 logged (days 9-13)
  S4  12 V / DC-DC fault, P0AFA, false faults, ADAS system fault (day 26)
  S5  ADAS disengagements: camera obscured (frost/snow), lane markings, driver override (day 27, plus background)
"""
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7
DT = 10  # seconds per sample
START = datetime(2026, 9, 14, 0, 0, 0)
DAYS = 28
CAP_KWH = 60.0
OUT = Path(__file__).parent / "data"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(SEED)


def ambient_for_day(d, hour):
    base = 17.0 - 0.38 * d
    if d >= 20:
        base -= 4.0
    diurnal = 3.0 * np.sin((hour - 9) / 24 * 2 * np.pi)
    return base + diurnal + rng.normal(0, 0.6)


def build_trips():
    """(day, start_hour, kind, minutes)."""
    trips = []
    for d in range(DAYS):
        wd = (START + timedelta(days=d)).weekday()  # 0=Mon
        if wd < 5:
            trips.append((d, 7.5, "city", 25))
            trips.append((d, 18.0, "city" if d % 3 else "mixed", 32))
        elif wd == 5:
            trips.append((d, 10.0, "highway", 60))
        else:
            trips.append((d, 11.0, "city", 20))
    # scenario trips
    trips = [t for t in trips if not (t[0] == 12 and t[1] > 12)]
    trips.append((12, 15.0, "highway", 50))  # S2 overheating trip
    return sorted(trips)


def speed_profile(kind, n):
    t = np.arange(n) * DT
    if kind == "city":
        v = 32 + 18 * np.sin(2 * np.pi * t / 170 + rng.uniform(0, 6)) + rng.normal(0, 4, n)
        stops = rng.random(n) < 0.04
        for i in np.where(stops)[0]:
            v[i:i + rng.integers(2, 6)] = 0
    elif kind == "highway":
        v = 98 + 9 * np.sin(2 * np.pi * t / 600) + rng.normal(0, 3, n)
    else:  # mixed
        half = n // 2
        v = np.concatenate([speed_profile("city", half), speed_profile("highway", n - half)])
    v = np.clip(v, 0, 125)
    # smooth to avoid unphysical accel
    k = np.array([0.25, 0.5, 0.25])
    v = np.convolve(v, k, mode="same")
    return v


def main():
    rows, events, logs = [], [], []
    soc = 92.0
    odo = 18250.0
    trip_id = 0
    day_count = {}
    for (d, hour, kind, minutes) in build_trips():
        trip_id += 1
        idx = day_count.get(d, 0)
        day_count[d] = idx + 1
        n = minutes * 60 // DT
        v = speed_profile(kind, n)
        t0 = START + timedelta(days=d, hours=hour)
        amb0 = ambient_for_day(d, hour)
        psi_base = 36.0 if d < 14 else 36.0 - 0.55 * (d - 14)
        heat_boost = 0.0 if d < 14 else min(0.3, 0.025 * (d - 14))  # user turns heater up a little
        temp = amb0 + 3.0
        v12 = 13.8
        soh = 96.0 - 0.3 * d / 27
        cell_delta = 18.0 + rng.normal(0, 2.5)
        if 9 <= d <= 13:
            cell_delta = 18.0 + (d - 9) * 26 + rng.normal(0, 3)
        elif d > 13:
            cell_delta = 125.0 + rng.normal(0, 4)
        coolant = 8.0 + rng.normal(0, 0.3)
        is_s2 = (d == 12 and hour == 15.0)
        thermal_warned = False
        overtemp_started = None
        prev_v = 0.0
        ema_eff = 160.0
        for i in range(n):
            ts = t0 + timedelta(seconds=i * DT)
            ambient = amb0 + rng.normal(0, 0.15)
            speed = float(v[i])
            a = (speed - prev_v) / 3.6 / DT  # m/s^2
            prev_v = speed
            dist = speed * DT / 3600.0
            cold_pen = 0.014 * max(0.0, 20 - ambient)  # recalibrated on real EVs (Task 3b): ~1.4%/C direct cold effect
            psi = psi_base + rng.normal(0, 0.15)
            tire_pen = 0.004 * max(0.0, 36 - psi)
            harsh = 1 if a > 1.5 else 0
            base_wh = 105 + 0.0030 * speed ** 2
            drive_kw = base_wh * (1 + cold_pen) * (1 + tire_pen) * (1 + 0.25 * harsh) * speed / 1000
            hvac_kw = 0.40 + 0.037 * max(0.0, 20 - ambient) + 0.08 * max(0.0, ambient - 24) + heat_boost  # real EV: 0.4 kW at 20 C, +0.037 kW per C
            hvac_kw += rng.normal(0, 0.05)
            v_ms = speed / 3.6
            acc_kw = max(0.0, a) * v_ms * 1700 / 1000 / 0.9 * 0.5
            regen_eff = 0.6 * (0.6 if temp < 10 else 1.0) * min(1.0, speed / 30.0)
            regen_kw = min(max(0.0, -a) * v_ms * 1700 / 1000 * regen_eff, 40.0)
            net_kw = max(-40.0, drive_kw + acc_kw + hvac_kw + 0.4 - regen_kw)
            energy_wh = net_kw * 1000 * DT / 3600
            if is_s2:
                net_kw += 14.0  # climb / heavy load: raises current and heat, kept out of efficiency stats
            soc = max(5.0, soc - energy_wh / (CAP_KWH * soh / 100 * 1000) * 100)
            current = net_kw * 1000 / 380
            # battery temperature
            target = ambient + 5 + 0.22 * max(current, 0)
            temp += (target - temp) * (DT / 700)
            if is_s2:
                # deterministic trajectory: coolant flow drops at ~min 12, temp crosses 45 at ~min 21, peaks ~47.6
                tmin = i * DT / 60
                if tmin > 12:
                    coolant = max(3.2, 8.0 - (tmin - 12) * 0.9)
                if tmin > 14:
                    traj = 33 + min((tmin - 14) * 1.0, 14.5) if tmin < 40 else 47.5 - (tmin - 40) * 0.9
                    temp = traj
            temp = float(temp)
            # 12 V fault (S4): evening trip day 26
            fault_s4 = (d == 26 and idx == 0)
            if fault_s4 and i * DT > 12 * 60:
                v12 = max(11.1, 13.8 - (i * DT - 12 * 60) / 60 * 0.45)
            v12n = v12 + rng.normal(0, 0.03)
            ema_eff = 0.995 * ema_eff + 0.005 * (energy_wh / dist if dist > 0.005 else ema_eff)
            est_range = soc / 100 * CAP_KWH * soh / 100 * 1000 / max(ema_eff, 80)
            odo += dist
            rows.append(dict(
                ts=ts.strftime("%Y-%m-%d %H:%M:%S"), trip_id=trip_id, speed_kmh=round(speed, 1),
                soc_pct=round(soc, 2), batt_temp_c=round(temp, 2), batt_current_a=round(current, 1),
                hvac_kw=round(hvac_kw, 2), ambient_c=round(ambient, 1), tire_psi=round(psi, 1),
                v12=round(v12n, 2), cell_delta_mv=round(cell_delta, 1), coolant_flow_lpm=round(coolant, 1),
                regen_kw=round(regen_kw, 1), soh_pct=round(soh, 2), odometer_km=round(odo, 2),
                energy_wh=round(energy_wh, 2), dist_km=round(dist, 4), est_range_km=round(est_range, 1)))
            # --- threshold-driven events
            if temp > 45 and overtemp_started is None:
                overtemp_started = ts
            if temp > 45 and not thermal_warned and overtemp_started and (ts - overtemp_started).seconds >= 60:
                thermal_warned = True
                events.append(dict(ts=ts.strftime("%Y-%m-%d %H:%M:%S"), category="BMS", code="BMS_THERMAL_WARNING",
                                   reason="PACK_OVER_TEMPERATURE", detail=f"pack temp {temp:.1f} C", severity="high"))
        # --- trip-level scripted events
        def ev(sec, category, code, reason, detail, sev="info"):
            events.append(dict(ts=(t0 + timedelta(seconds=sec)).strftime("%Y-%m-%d %H:%M:%S"), category=category,
                               code=code, reason=reason, detail=detail, severity=sev))
        if is_s2:
            ev(12 * 60 + 30, "BMS", "COOLANT_FLOW_LOW", "PUMP_FLOW_BELOW_LIMIT", "coolant flow below 6 L/min", "medium")
        if d == 13 and idx == 0:
            ev(8 * 60, "DTC", "P0A80", "CELL_IMBALANCE", "cell voltage delta 128 mV", "high")
        if fault_s4:
            ev(15 * 60, "DTC", "P0AFA", "LOW_14V_SYSTEM_VOLTAGE", "12 V system voltage 11.6 V", "high")
            ev(15 * 60 + 20, "SYSTEM", "COMM_LOSS_ECU", "LOW_VOLTAGE", "intermittent ECU communication loss", "medium")
            ev(16 * 60, "ADAS", "ADAS_DISENGAGE", "SYSTEM_FAULT", "LKA disengaged: supply voltage low", "medium")
            ev(17 * 60, "SYSTEM", "WARNING_LAMP", "LOW_VOLTAGE", "12 V warning lamp on", "medium")
        if d == 27 and idx == 0:
            ev(17 * 60, "ADAS", "ADAS_DISENGAGE", "DRIVER_STEERING_OVERRIDE", "LKA disengaged: driver steering input", "info")
            ev(3 * 60, "ADAS", "ADAS_DISENGAGE", "CAMERA_OBSCURED", "LKA disengaged: windshield frost", "low")
            ev(7 * 60, "ADAS", "ADAS_DISENGAGE", "CAMERA_OBSCURED", "ACC unavailable: camera view blocked", "low")
            ev(14 * 60, "ADAS", "ADAS_DISENGAGE", "LANE_MARKINGS_UNCLEAR", "LKA disengaged: lane markings unclear", "low")
        # background ADAS (driver overrides, occasional lane markings) on ~every 3rd trip
        if d < 27 and trip_id % 3 == 0:
            ev(int(n * DT * 0.4), "ADAS", "ADAS_DISENGAGE", "DRIVER_STEERING_OVERRIDE",
               "LKA disengaged: driver steering input", "info")
        if d < 27 and trip_id % 17 == 0:
            ev(int(n * DT * 0.7), "ADAS", "ADAS_DISENGAGE", "LANE_MARKINGS_UNCLEAR",
               "LKA disengaged: lane markings unclear", "low")
        if d == 5 and idx == 0:
            for pct, sec in [(25, 60), (60, 240), (100, 480)]:
                ev(sec, "OTA", "OTA_PROGRESS", "INFOTAINMENT_UPDATE", f"infotainment OS update {pct}%", "info")

    tel = pd.DataFrame(rows)
    evt = pd.DataFrame(events).sort_values("ts").reset_index(drop=True)

    # logs (QNX/VHAL style text) derived from events plus routine lines
    log_lines = []
    for _, e in evt.iterrows():
        lvl = {"high": "ERROR", "medium": "WARN", "low": "WARN", "info": "INFO"}[e.severity]
        src = {"BMS": "bms_svc", "DTC": "diag_svc", "ADAS": "adas_svc", "SYSTEM": "sys_mgr", "OTA": "ota_agent"}[e.category]
        log_lines.append(dict(ts=e.ts, level=lvl, source=src,
                              text=f"[{lvl}] {e.ts} {src}: {e.code} {e.reason} - {e.detail}"))
    trip_starts = tel.groupby("trip_id")["ts"].first()
    for ts in trip_starts.values[::3]:
        log_lines.append(dict(ts=ts, level="INFO", source="vhal",
                              text=f"[INFO] {ts} vhal: VEHICLE_IGNITION_STATE ON, properties subscribed"))
    logs = pd.DataFrame(log_lines).sort_values("ts").reset_index(drop=True)

    # --- save
    tel.to_csv(OUT / "telemetry.csv", index=False)
    evt.to_csv(OUT / "events.csv", index=False)
    (OUT / "logs.txt").write_text("\n".join(logs.text), encoding="utf-8")
    db = OUT / "vehicle.db"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    tel.to_sql("telemetry", con, index=False)
    evt.to_sql("events", con, index=False)
    logs.to_sql("logs", con, index=False)
    con.execute("CREATE INDEX ix_tel_ts ON telemetry(ts)")
    con.execute("CREATE INDEX ix_evt_ts ON events(ts)")
    con.commit()

    # --- ground truth
    tel["day"] = tel.ts.str[:10]
    tel["hwy"] = tel.speed_kmh >= 70
    daily = tel.groupby("day").apply(lambda g: g.energy_wh.sum() / g.dist_km.sum(), include_groups=False)
    roll = daily.rolling(3, min_periods=3).mean()
    jump = roll.diff()
    last14 = tel[tel.ts >= "2026-09-28"]
    prev14 = tel[(tel.ts >= "2026-09-14") & (tel.ts < "2026-09-28")]
    def eff(df): return float(df.energy_wh.sum() / df.dist_km.sum())
    gt = dict(
        data_start="2026-09-14", data_end="2026-10-11", now="2026-10-12 08:00:00",
        eff_first14=eff(prev14), eff_last14=eff(last14),
        eff_change_pct=(eff(last14) / eff(prev14) - 1) * 100,
        city_eff_last14=eff(last14[~last14.hwy]), hwy_eff_last14=eff(last14[last14.hwy]),
        largest_drop_day=str(jump.idxmax()), largest_drop_value=float(jump.max()),
        max_batt_temp=float(tel.batt_temp_c.max()), max_batt_temp_ts=str(tel.loc[tel.batt_temp_c.idxmax(), "ts"]),
        tire_psi_first=float(tel[tel.day < "2026-09-28"].tire_psi.mean()), tire_psi_last=float(tel[tel.day >= "2026-10-09"].tire_psi.mean()),
        ambient_first14=float(prev14.ambient_c.mean()), ambient_last14=float(last14.ambient_c.mean()),
        hvac_first14=float(prev14.hvac_kw.mean()), hvac_last14=float(last14.hvac_kw.mean()),
        soh_first=float(tel.soh_pct.iloc[0]), soh_last=float(tel.soh_pct.iloc[-1]),
        v12_min=float(tel.v12.min()),
        adas_yesterday=int(((evt.category == "ADAS") & (evt.ts >= "2026-10-11")).sum()),
        adas_last7=int(((evt.category == "ADAS") & (evt.ts >= "2026-10-05")).sum()),
        dtcs=sorted(evt[evt.category == "DTC"].code.unique().tolist()),
        rows=len(tel), events=len(evt), logs=len(logs),
    )
    (OUT / "ground_truth.json").write_text(json.dumps(gt, indent=2), encoding="utf-8")
    print(json.dumps(gt, indent=2))


if __name__ == "__main__":
    main()
