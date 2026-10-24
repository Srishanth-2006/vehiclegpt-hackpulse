"""Orchestrator: raw protocol traffic -> the vehicle database the assistant reads.
  python ingest.py --can run/can.log --dbc run/vehicle.dbc --vhal run/vhal.jsonl --someip run/someip.bin --uds run/uds.log \
                   --syslog run/syslog.txt --out run/ingested.db
Merges the collectors' output on the 10 s tick, writes the same tables (telemetry, events, logs) as the original database, then
rebuilds the `findings` table with the assistant's own rule engine (so the data path is identical downstream)."""
import argparse
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import ingest_lib as L

HERE = Path(__file__).resolve().parent
PIP2 = HERE.parent / "pip2_build"
COLS = ["ts", "trip_id", "speed_kmh", "soc_pct", "batt_temp_c", "batt_current_a", "hvac_kw", "ambient_c", "tire_psi", "v12",
        "cell_delta_mv", "coolant_flow_lpm", "regen_kw", "soh_pct", "odometer_km", "energy_wh", "dist_km", "est_range_km"]
DDL = ['CREATE TABLE telemetry (ts TEXT, trip_id INTEGER, speed_kmh REAL, soc_pct REAL, batt_temp_c REAL, batt_current_a REAL, '
       'hvac_kw REAL, ambient_c REAL, tire_psi REAL, v12 REAL, cell_delta_mv REAL, coolant_flow_lpm REAL, regen_kw REAL, soh_pct REAL, '
       'odometer_km REAL, energy_wh REAL, dist_km REAL, est_range_km REAL)',
       'CREATE TABLE events (ts TEXT, category TEXT, code TEXT, reason TEXT, detail TEXT, severity TEXT)',
       'CREATE TABLE logs (ts TEXT, level TEXT, source TEXT, text TEXT)']


def run(args):
    can_rows = L.CanCollector(args.dbc).from_log(args.can).rows()
    vhal_rows = L.collect_vhal(args.vhal)
    someip = L.SomeIpCollector().from_log(args.someip)
    events = someip.events + L.collect_uds(args.uds)
    logs = L.collect_syslog(args.syslog)
    out = Path(args.out)
    if out.exists():
        out.unlink()
    con = sqlite3.connect(out)
    for d in DDL:
        con.execute(d)
    for ts, rec in can_rows.items():
        rec = {**rec, **vhal_rows.get(ts, {}), "ts": ts}
        con.execute(f"INSERT INTO telemetry VALUES ({','.join('?' * len(COLS))})", [rec.get(c) for c in COLS])
    for e in sorted(events, key=lambda e: e["ts"]):
        con.execute("INSERT INTO events VALUES (?,?,?,?,?,?)", (e["ts"], e["category"], e["code"], e["reason"], e["detail"], e["severity"]))
    for r in logs:
        con.execute("INSERT INTO logs VALUES (?,?,?,?)", (r["ts"], r["level"], r["source"], r["text"]))
    con.execute("CREATE INDEX ix_tel_ts ON telemetry(ts)")
    con.execute("CREATE INDEX ix_evt_ts ON events(ts)")
    con.commit()
    n = (con.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0], con.execute("SELECT COUNT(*) FROM events").fetchone()[0],
         con.execute("SELECT COUNT(*) FROM logs").fetchone()[0])
    con.close()
    # the assistant's rule engine turns telemetry into findings (it reads the database named by VEHICLE_DB)
    code = "import vehicle_rag as vr; print(vr.build_findings(vr.load_rulebook()))"
    r = subprocess.run([sys.executable, "-c", code], cwd=PIP2, env={**os.environ, "VEHICLE_DB": str(out.resolve())},
                       capture_output=True, text=True)
    nf = int(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else -1
    print(f"ingested telemetry {n[0]}, events {n[1]}, logs {n[2]}, findings {nf}; CAN frames undecodable: "
          f"{L.CanCollector(args.dbc).from_log(args.can).bad}, SOME/IP rejected: {someip.bad}")
    return n, nf


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("can", "dbc", "vhal", "someip", "uds", "syslog", "out"):
        ap.add_argument(f"--{k}", required=True)
    run(ap.parse_args())
