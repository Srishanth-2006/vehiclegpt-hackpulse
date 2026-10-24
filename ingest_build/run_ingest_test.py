"""Round-trip test of the data collection layer.
 original database -> simulated ECUs (CAN frames, SOME/IP datagrams, UDS responses, VHAL values, log lines)
                   -> collectors (they only see the traffic) -> ingested database
 then: compare every table, compare the findings, and ask the assistant the same 144 questions on both databases.
  python run_ingest_test.py"""
import argparse
import json
import sqlite3
import subprocess
import sys
import threading
import time
import socket
from pathlib import Path

import can
import pandas as pd

import ingest
import ingest_lib as L

HERE = Path(__file__).resolve().parent
RUN = HERE / "run"
RUN.mkdir(exist_ok=True)
ORIG = HERE.parent / "pip2_build" / "data" / "vehicle.db"
lines = []


def say(s):
    print(s, flush=True)
    lines.append(s)


def main():
    con = sqlite3.connect(ORIG)
    tel, ev, lg = (pd.read_sql(f"SELECT * FROM {t}", con) for t in ("telemetry", "events", "logs"))
    fin = pd.read_sql("SELECT * FROM findings", con)
    con.close()
    dbc = RUN / "vehicle.dbc"
    L.build_dbc(dbc)
    say(f"DBC written: {len(L.CAN_PLAN)} messages, {sum(len(s) for _, _, s in L.CAN_PLAN)} signals -> {dbc.name}")

    # 1. simulate the ECUs, writing the protocol traffic to files
    n_can = L.simulate_can(tel, dbc, RUN / "can.log")
    n_vhal = L.simulate_vhal(tel, RUN / "vhal.jsonl")
    n_sip = L.simulate_someip(ev, RUN / "someip.bin")
    n_uds = L.simulate_uds(ev, RUN / "uds.log")
    n_log = L.simulate_syslog(lg, RUN / "syslog.txt")
    say(f"traffic generated: CAN frames {n_can}, VHAL values {n_vhal}, SOME/IP notifications {n_sip}, UDS responses {n_uds}, log lines {n_log}")

    # 2. live-path checks (no files): CAN on an in-process virtual bus, SOME/IP over UDP loopback
    import cantools
    db = cantools.database.load_file(str(dbc))
    bus_tx, bus_rx = can.Bus(interface="virtual", channel="ingest_test"), can.Bus(interface="virtual", channel="ingest_test")
    first = tel.head(40)
    sent = []

    def tx():
        for row in first.itertuples(index=False):
            for fid, _, sigs in L.CAN_PLAN:
                vals = {sig: float(getattr(row, col)) for sig, col, *_ in sigs}
                bus_tx.send(can.Message(arbitration_id=fid, data=db.get_message_by_frame_id(fid).encode(vals), is_extended_id=False))
                sent.append((fid, row.ts))
    th = threading.Thread(target=tx)
    th.start()
    got = []
    t_end = time.time() + 5
    while time.time() < t_end and len(got) < 200:
        m = bus_rx.recv(timeout=0.2)
        if m is not None:
            got.append(db.decode_message(m.arbitration_id, bytes(m.data)))
    th.join()
    ok_bus = 0
    for (fid, ts), vals in zip(sent, got):
        exp = tel[tel.ts == ts].iloc[0]
        ok_bus += all(abs(round(v, L.CAN_COLUMNS[L.SIGNAL_TO_COLUMN[s]]) - exp[L.SIGNAL_TO_COLUMN[s]]) < 1e-6 for s, v in vals.items())
    say(f"live CAN (virtual bus): {ok_bus}/{len(sent)} frames decoded to the original values")

    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.bind(("127.0.0.1", 0))
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
    port = srv.getsockname()[1]
    col = L.SomeIpCollector()
    t = threading.Thread(target=lambda: col.from_udp(srv, 2.5))
    t.start()
    time.sleep(0.3)
    L.simulate_someip(ev, RUN / "someip_live.bin", udp_to=("127.0.0.1", port))
    t.join()
    want = ev[ev.category.isin(L.SOMEIP_CATEGORIES)]
    live = {(e["ts"], e["category"], e["code"], e["reason"], e["detail"], e["severity"]) for e in col.events}
    exp = set(map(tuple, want[["ts", "category", "code", "reason", "detail", "severity"]].values))
    say(f"live SOME/IP (UDP loopback): {len(live & exp)}/{len(exp)} notifications received and decoded identically, rejected {col.bad}")

    # 3. offline ingestion of the files into a new database
    out = RUN / "ingested.db"
    n, nf = ingest.run(argparse.Namespace(can=str(RUN / "can.log"), dbc=str(dbc), vhal=str(RUN / "vhal.jsonl"), someip=str(RUN / "someip.bin"),
                                          uds=str(RUN / "uds.log"), syslog=str(RUN / "syslog.txt"), out=str(out)))
    c2 = sqlite3.connect(out)
    tel2, ev2, lg2 = (pd.read_sql(f"SELECT * FROM {t}", c2) for t in ("telemetry", "events", "logs"))
    fin2 = pd.read_sql("SELECT * FROM findings", c2)
    c2.close()

    m = tel.merge(tel2, on="ts", how="outer", suffixes=("", "_i"), indicator=True)
    say(f"telemetry: original {len(tel)} rows, ingested {len(tel2)} rows, timestamps matched {(m['_merge'] == 'both').sum()}")
    worst = {}
    for c in [c for c in tel.columns if c != "ts"]:
        d = (m[c] - m[c + "_i"]).abs()
        worst[c] = float(d.max()) if d.notna().any() else float("nan")
        miss = int(m[c + "_i"].isna().sum() - m[c].isna().sum())
        if miss:
            worst[c] = f"{worst[c]} (+{miss} missing)"
    bad = {k: v for k, v in worst.items() if not (isinstance(v, float) and v < 1e-6)}
    say("telemetry max abs difference per column: " + ("all columns identical to 1e-6" if not bad else str(bad)))
    key = lambda df: set(map(tuple, df.astype(str).values))  # noqa: E731
    say(f"events: {len(key(ev) & key(ev2))}/{len(key(ev))} identical (ingested has {len(ev2)} rows)")
    say(f"logs: {len(key(lg) & key(lg2))}/{len(key(lg))} identical (ingested has {len(lg2)} rows)")
    say(f"findings (rule engine on the ingested telemetry): {len(key(fin) & key(fin2))}/{len(key(fin))} identical (ingested has {len(fin2)})")

    # 4. the assistant's answers on both databases
    for name, db_path in (("orig", ORIG), ("ingested", out)):
        r = subprocess.run([sys.executable, str(HERE / "answers_dump.py"), str(db_path), str(RUN / f"answers_{name}.json")],
                           capture_output=True, text=True)
        if r.returncode != 0:
            say(f"answers on {name}: FAILED " + r.stderr[-300:])
            return
    a1 = json.loads((RUN / "answers_orig.json").read_text(encoding="utf-8"))
    a2 = json.loads((RUN / "answers_ingested.json").read_text(encoding="utf-8"))
    diff = [q for q in a1 if a1[q] != a2.get(q)]
    say(f"assistant answers: {len(a1) - len(diff)}/{len(a1)} questions give exactly the same answer on the ingested database")
    for q in diff[:5]:
        say(f"   DIFF: {q[:70]}\n     orig: {a1[q][:140]}\n     ingested: {a2.get(q, '')[:140]}")
    (RUN / "report.txt").write_text("\n".join(lines), encoding="utf-8")


main()
