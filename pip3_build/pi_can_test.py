"""CAN input on the Raspberry Pi through a virtual CAN interface (vcan0). Skips cleanly if vcan0 does not exist.
Set it up once (needs sudo):
   sudo modprobe vcan && sudo ip link add dev vcan0 type vcan && sudo ip link set up vcan0
Then:  python pi_can_test.py
It sends the first 200 ten-second ticks of the stored telemetry as real CAN frames on vcan0 (a sender thread), reads them back with the
collector's own decoder from a second socket, and checks that every decoded value equals the stored one."""
import sqlite3
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import can  # noqa: E402
import cantools  # noqa: E402
import pandas as pd  # noqa: E402

import ingest_lib as L  # noqa: E402

try:
    tx = can.Bus(interface="socketcan", channel="vcan0")
    rx = can.Bus(interface="socketcan", channel="vcan0")
except Exception as e:  # noqa: BLE001
    print(f"SKIPPED: no vcan0 interface ({type(e).__name__}). Set it up with the three sudo commands in this file's header.")
    sys.exit(0)

tel = pd.read_sql("SELECT * FROM telemetry LIMIT 200", sqlite3.connect(HERE / "data" / "vehicle.db"))
dbc = HERE / "vehicle.dbc"
L.build_dbc(dbc)
db = cantools.database.load_file(str(dbc))
sent = []


def sender():
    for row in tel.itertuples(index=False):
        for fid, _, sigs in L.CAN_PLAN:
            vals = {sig: float(getattr(row, col)) for sig, col, *_ in sigs}
            tx.send(can.Message(arbitration_id=fid, data=db.get_message_by_frame_id(fid).encode(vals), is_extended_id=False))
            sent.append((fid, row.ts))
            time.sleep(0.001)


th = threading.Thread(target=sender)
t0 = time.time()
th.start()
got = []
while time.time() - t0 < 30 and (th.is_alive() or len(got) < len(sent)):
    m = rx.recv(timeout=0.5)
    if m is not None:
        got.append(db.decode_message(m.arbitration_id, bytes(m.data)))
th.join()
ok = 0
for (fid, ts), vals in zip(sent, got):
    exp = tel[tel.ts == ts].iloc[0]
    ok += all(abs(round(v, L.CAN_COLUMNS[L.SIGNAL_TO_COLUMN[s]]) - exp[L.SIGNAL_TO_COLUMN[s]]) < 1e-6 for s, v in vals.items())
rate = len(got) / max(1e-9, time.time() - t0)
print(f"CAN on vcan0: {ok}/{len(sent)} frames decoded to the stored values ({len(got)} received, about {rate:.0f} frames/s)")
sys.exit(0 if ok == len(sent) else 1)
