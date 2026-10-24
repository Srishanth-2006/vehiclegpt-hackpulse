"""Append-only ingestion into an EXISTING vehicle database (owner's rule: new data must never replace or damage what is stored).
  append_into(db, can_log, dbc, vhal, someip, uds, syslog) -> counts
Guarantees, enforced in code and covered by test_append.py:
  - a backup copy is made first (db_backups/);
  - SQLite refuses every UPDATE, DELETE, DROP and ALTER on telemetry, events and logs during the run (authorizer);
  - rows already stored are skipped (same timestamp for telemetry, identical row for events and logs), so a repeated feed adds nothing;
  - afterwards the old rows are re-read and must be byte-for-byte identical, otherwise the backup is restored and the run reports failure;
  - the derived `findings` table is rebuilt by the assistant's rule engine from the (now larger) telemetry."""
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import ingest_lib as L
from ingest import COLS

HERE = Path(__file__).resolve().parent
PIP2 = HERE.parent / "pip2_build"
PROTECTED = {"telemetry", "events", "logs"}


def _deny(action, a1, a2, db, source):
    if action in (sqlite3.SQLITE_DELETE, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DROP_TABLE, sqlite3.SQLITE_ALTER_TABLE,
                  sqlite3.SQLITE_DROP_INDEX):
        if a1 in PROTECTED or a2 in PROTECTED:
            return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def _digest(con, table):
    h = hashlib.sha256()
    for r in con.execute(f"SELECT * FROM {table} ORDER BY rowid"):
        h.update(repr(r).encode("utf-8"))
    return h.hexdigest(), con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def append_into(db, can_log, dbc, vhal, someip, uds, syslog, backups=None, rebuild_findings=True):
    db = Path(db)
    backups = Path(backups or db.parent / "db_backups")
    backups.mkdir(exist_ok=True)
    backup = backups / f"{db.stem}_before_append_{int(time.time() * 1000)}{db.suffix}"
    shutil.copy2(db, backup)
    con = sqlite3.connect(db)
    before = {t: _digest(con, t) for t in PROTECTED}
    existing_ts = {r[0] for r in con.execute("SELECT ts FROM telemetry")}
    existing_ev = set(con.execute("SELECT ts, category, code, reason, detail, severity FROM events"))
    existing_lg = set(con.execute("SELECT ts, level, source, text FROM logs"))
    can_rows = L.CanCollector(dbc).from_log(can_log).rows()
    vhal_rows = L.collect_vhal(vhal)
    events = L.SomeIpCollector().from_log(someip).events + L.collect_uds(uds)
    logs = L.collect_syslog(syslog)
    con.set_authorizer(_deny)                       # from here on, nothing stored can be changed or removed
    added = {"telemetry": 0, "events": 0, "logs": 0}
    for ts, rec in can_rows.items():
        if ts in existing_ts:
            continue
        rec = {**rec, **vhal_rows.get(ts, {}), "ts": ts}
        con.execute(f"INSERT INTO telemetry VALUES ({','.join('?' * len(COLS))})", [rec.get(c) for c in COLS])
        added["telemetry"] += 1
    for e in sorted(events, key=lambda e: e["ts"]):
        row = (e["ts"], e["category"], e["code"], e["reason"], e["detail"], e["severity"])
        if row not in existing_ev:
            con.execute("INSERT INTO events VALUES (?,?,?,?,?,?)", row)
            existing_ev.add(row)
            added["events"] += 1
    for r in logs:
        row = (r["ts"], r["level"], r["source"], r["text"])
        if row not in existing_lg:
            con.execute("INSERT INTO logs VALUES (?,?,?,?)", row)
            existing_lg.add(row)
            added["logs"] += 1
    con.commit()
    con.set_authorizer(None)
    # verify: the first N rows of every table are exactly what was stored before
    ok = True
    for t in PROTECTED:
        n = before[t][1]
        h = hashlib.sha256()
        for r in con.execute(f"SELECT * FROM {t} ORDER BY rowid LIMIT {n}"):
            h.update(repr(r).encode("utf-8"))
        ok = ok and h.hexdigest() == before[t][0]
    con.close()
    if not ok:
        shutil.copy2(backup, db)                    # never leave a damaged store behind
        return {"ok": False, "added": added, "backup": str(backup), "restored": True}
    if rebuild_findings and any(added.values()):
        code = "import vehicle_rag as vr; print(vr.build_findings(vr.load_rulebook()))"
        subprocess.run([sys.executable, "-c", code], cwd=PIP2, env={**os.environ, "VEHICLE_DB": str(db.resolve())}, capture_output=True, text=True)
    return {"ok": True, "added": added, "backup": str(backup), "restored": False}
