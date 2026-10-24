"""How does the pipeline behave when the stored history grows? Builds a database with the 4-week log repeated back in time
(1x, 6x, 13x = about one year at a 10 s cadence), rebuilds the findings, and times 40 typical questions on each.
  python scale_test.py   (writes results/scale_test.json; uses its own copies of the database, never the original)"""
import json
import os
import sqlite3
import statistics as st
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path("C:/Users/Srishanth S/Desktop/Sri folder/Tata Elxi/pip3_build")
P2 = HERE.parent / "pip2_build"
RUN = HERE / "scale_dbs"
RUN.mkdir(exist_ok=True)
FMT = "%Y-%m-%d %H:%M:%S"


def build(mult):
    out = RUN / f"vehicle_x{mult}.db"
    if out.exists():
        out.unlink()
    src = sqlite3.connect(P2 / "data" / "vehicle.db")
    dst = sqlite3.connect(out)
    for t in ("telemetry", "events", "logs"):
        cols = [r[1] for r in src.execute(f"PRAGMA table_info({t})")]
        dst.execute(f"CREATE TABLE {t} ({', '.join(cols)})")
        rows = src.execute(f"SELECT * FROM {t}").fetchall()
        for k in range(mult):
            shift = timedelta(days=28 * k)
            batch = []
            for r in rows:
                r = list(r)
                r[0] = (datetime.strptime(r[0], FMT) - shift).strftime(FMT)
                if t == "telemetry":
                    r[1] = r[1] + 1000 * k                    # distinct trip ids per copy
                batch.append(r)
            dst.executemany(f"INSERT INTO {t} VALUES ({','.join('?' * len(cols))})", batch)
    dst.execute("CREATE INDEX ix_tel_ts ON telemetry(ts)")
    dst.execute("CREATE INDEX ix_evt_ts ON events(ts)")
    dst.commit()
    n = dst.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]
    dst.close()
    t0 = time.time()
    r = subprocess.run([sys.executable, "-c", "import vehicle_rag as vr; print(vr.build_findings(vr.load_rulebook()))"], cwd=P2,
                       env={**os.environ, "VEHICLE_DB": str(out)}, capture_output=True, text=True)
    return out, n, time.time() - t0, r.stdout.strip().splitlines()[-1] if r.returncode == 0 else "failed"


TIMING = '''
import json, os, sys, time, statistics as st
os.chdir(sys.argv[3]); sys.path.insert(0, sys.argv[3])
import vehicle_rag as vr
a = vr.Assistant()
qs = json.load(open(sys.argv[1], encoding="utf-8"))
ms = []
for q in qs:
    t = time.perf_counter(); a.answer(q, model=None, ai=False, use_cache=False); ms.append((time.perf_counter() - t) * 1000)
import resource if False else None
print(json.dumps({"median": st.median(ms), "p95": sorted(ms)[int(0.95 * (len(ms) - 1))], "max": max(ms)}))
'''.replace("import resource if False else None\n", "")


def main():
    qs = [x["text"] for x in json.loads((HERE / "set4_100.json").read_text(encoding="utf-8"))["items"]][:40]
    qf = HERE / "scale_questions.json"
    qf.write_text(json.dumps(qs), encoding="utf-8")
    tf = HERE / "_timing.py"
    tf.write_text(TIMING, encoding="utf-8")
    res = []
    for mult in (1, 6, 13):
        db, n, t_find, nfind = build(mult)
        r = subprocess.run([sys.executable, str(tf), str(qf), "x", str(P2)], env={**os.environ, "VEHICLE_DB": str(db)},
                           capture_output=True, text=True)
        try:
            lat = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            lat = {"error": r.stderr[-200:]}
        row = dict(multiple=mult, telemetry_rows=n, db_mb=round(db.stat().st_size / 1e6, 1), findings=nfind, findings_build_s=round(t_find, 1), **lat)
        print(row, flush=True)
        res.append(row)
    (HERE / "results" / "scale_test.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


main()
