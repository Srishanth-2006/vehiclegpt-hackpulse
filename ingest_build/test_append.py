"""Tests of append-only ingestion on a COPY of the vehicle database.  python test_append.py"""
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

import append_ingest as ai
import ingest_lib as L

HERE = Path(__file__).resolve().parent
ORIG = HERE.parent / "pip2_build" / "data" / "vehicle.db"
tmp = Path(tempfile.mkdtemp())
db = tmp / "vehicle.db"
shutil.copy2(ORIG, db)
fails = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"   {info}"))
    if not cond:
        fails.append(name)


def count(con, t):
    return con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]


con = sqlite3.connect(db)
tel, ev, lg = (pd.read_sql(f"SELECT * FROM {t}", con) for t in ("telemetry", "events", "logs"))
n0 = {t: count(con, t) for t in ("telemetry", "events", "logs")}
rows0 = con.execute("SELECT * FROM telemetry ORDER BY rowid").fetchall()
con.close()

# traffic for the SAME period (a repeated feed) and for the NEXT four weeks (new data)
dbc = tmp / "vehicle.dbc"
L.build_dbc(dbc)


def traffic(name, tel_df, ev_df, lg_df):
    d = tmp / name
    d.mkdir()
    L.simulate_can(tel_df, dbc, d / "can.log"); L.simulate_vhal(tel_df, d / "vhal.jsonl"); L.simulate_someip(ev_df, d / "someip.bin")
    L.simulate_uds(ev_df, d / "uds.log"); L.simulate_syslog(lg_df, d / "syslog.txt")
    return d


def shifted(df, days, cols=("ts",)):
    df = df.copy()
    for c in cols:
        df[c] = [(datetime.strptime(x, "%Y-%m-%d %H:%M:%S") + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S") for x in df[c]]
    return df


def run(d):
    return ai.append_into(db, d / "can.log", dbc, d / "vhal.jsonl", d / "someip.bin", d / "uds.log", d / "syslog.txt",
                          backups=tmp / "backups", rebuild_findings=False)


r = run(traffic("same", tel, ev, lg))
check("feeding the same data again adds nothing", r["ok"] and sum(r["added"].values()) == 0, r)

lg2 = shifted(lg, 28)
lg2["text"] = [t.replace(a, b) for t, a, b in zip(lg2["text"], lg["ts"], lg2["ts"])]      # log text carries its own timestamp
d_new = traffic("new", shifted(tel, 28), shifted(ev, 28), lg2)
r = run(d_new)
con = sqlite3.connect(db)
check("four weeks of new data are appended", r["ok"] and r["added"]["telemetry"] == n0["telemetry"] and count(con, "telemetry") == 2 * n0["telemetry"], r["added"])
check("events and logs of the new period are appended too", r["added"]["events"] == n0["events"] and r["added"]["logs"] == n0["logs"], r["added"])
check("every old telemetry row is still there, unchanged, in the same place", con.execute("SELECT * FROM telemetry ORDER BY rowid LIMIT ?", (n0["telemetry"],)).fetchall() == rows0)
con.close()

r = run(d_new)
check("repeating the new feed adds nothing (no duplicates)", r["ok"] and sum(r["added"].values()) == 0, r)

con = sqlite3.connect(db)
con.set_authorizer(ai._deny)
for sql in ("DELETE FROM telemetry", "UPDATE telemetry SET speed_kmh = 0", "DROP TABLE events", "ALTER TABLE logs ADD COLUMN x TEXT"):
    try:
        con.execute(sql)
        denied = False
    except sqlite3.DatabaseError:
        denied = True
    check(f"the store refuses: {sql}", denied)
con.close()
check("a backup was written before the first change", any((tmp / "backups").glob("vehicle_before_append_*.db")))
print(f"\n{len(fails)} failed" if fails else "\nALL PASSED")
sys.exit(1 if fails else 0)
