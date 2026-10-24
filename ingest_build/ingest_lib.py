"""Vehicle data collection layer (design item "Vehicle Data Collection" of Case Study 5).

Five collectors turn raw protocol traffic into the ONE record format the pipeline stores (telemetry / events / logs tables):
  CAN       python-can + cantools with a DBC          -> telemetry (15 signals)
  VHAL      Android Vehicle HAL property values        -> telemetry (outside temperature, tire pressure)
  SOME/IP   SOME/IP notification messages (UDP)        -> events (ADAS, BMS, OTA, SYSTEM)
  UDS       ISO 14229 ReadDTCInformation responses     -> events (diagnostic trouble codes + freeze frame)
  QNX/syslog text lines                                -> logs
Each collector is read-only: it only listens. Nothing here can send anything to a vehicle network.

Because no real vehicle is available, `simulate_*` functions play the ECUs: they turn the existing database into the protocol
traffic a car would produce (CAN frames, SOME/IP datagrams, UDS responses, VHAL values, log lines). The collectors never see the
database, only the traffic, so the round trip test is a real test of the decoding path.
"""
import calendar
import json
import re
import socket
import struct
import threading
import time
from pathlib import Path

import can
import cantools
from cantools.database.can import Database, Message, Signal
from cantools.database.conversion import LinearConversion

# ------------------------------------------------------------------ time helpers
def to_epoch(ts):                       # naive timestamps are treated as UTC on both sides of the round trip
    return calendar.timegm(time.strptime(ts, "%Y-%m-%d %H:%M:%S"))


def from_epoch(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(round(t)))


# ------------------------------------------------------------------ CAN signal plan (single source of truth for the DBC)
# message id, name, [(signal, column, bits, signed, scale, decimals, unit)]
CAN_PLAN = [
    (0x100, "DriveState", [("Speed", "speed_kmh", 16, False, 0.01, 2, "km/h"), ("Odometer", "odometer_km", 32, False, 0.01, 2, "km"),
                           ("TripId", "trip_id", 16, False, 1, 0, "")]),
    (0x200, "BmsState", [("SoC", "soc_pct", 16, False, 0.01, 2, "%"), ("PackTemp", "batt_temp_c", 16, True, 0.01, 2, "degC"),
                         ("PackCurrent", "batt_current_a", 16, True, 0.1, 1, "A"), ("SoH", "soh_pct", 16, False, 0.01, 2, "%")]),
    (0x201, "BmsHealth", [("CellDelta", "cell_delta_mv", 16, False, 0.1, 1, "mV"), ("CoolantFlow", "coolant_flow_lpm", 16, False, 0.1, 1, "L/min"),
                          ("RegenPower", "regen_kw", 16, False, 0.1, 1, "kW")]),
    (0x300, "AuxPower", [("HvacPower", "hvac_kw", 16, False, 0.01, 2, "kW"), ("Volt12", "v12", 16, False, 0.01, 2, "V")]),
    (0x500, "Energy", [("EnergyStep", "energy_wh", 16, True, 0.01, 2, "Wh"), ("DistStep", "dist_km", 16, False, 0.0001, 4, "km"),
                       ("EstRange", "est_range_km", 16, False, 0.1, 1, "km")]),
]
CAN_COLUMNS = {col: dec for _, _, sigs in CAN_PLAN for _, col, _, _, _, dec, _ in sigs}
SIGNAL_TO_COLUMN = {sig: col for _, _, sigs in CAN_PLAN for sig, col, *_ in sigs}


def build_dbc(path):
    msgs = []
    for fid, name, sigs in CAN_PLAN:
        start, signals = 0, []
        for sig, col, bits, signed, scale, dec, unit in sigs:
            hi = (2 ** (bits - 1) - 1 if signed else 2 ** bits - 1) * scale
            lo = (-(2 ** (bits - 1)) if signed else 0) * scale
            signals.append(Signal(sig, start, bits, byte_order="little_endian", is_signed=signed,
                                  conversion=LinearConversion(scale=scale, offset=0, is_float=False), minimum=lo, maximum=hi, unit=unit))
            start += bits
        msgs.append(Message(fid, name, start // 8, signals, senders=["VCU"]))
    db = Database(messages=msgs)
    cantools.database.dump_file(db, str(path))
    return db


# ------------------------------------------------------------------ CAN: simulator side and collector side
def simulate_can(telemetry, dbc, out_log, channel="vcan0"):
    """telemetry: DataFrame. Writes a candump-format log: what the bus would carry (several frames per 10 s tick)."""
    db = cantools.database.load_file(str(dbc))
    n = 0
    with can.io.CanutilsLogWriter(str(out_log), channel=channel) as w:
        for row in telemetry.itertuples(index=False):
            t0 = to_epoch(row.ts)
            for k, (fid, name, sigs) in enumerate(CAN_PLAN):
                data = db.get_message_by_frame_id(fid).encode({sig: float(getattr(row, col)) for sig, col, *_ in sigs}, scaling=True)
                w.on_message_received(can.Message(arbitration_id=fid, data=data, timestamp=t0 + 0.002 * (k + 1), is_extended_id=False))
                n += 1
    return n


def _tick(t, step=10):
    return int(round(t / step) * step)


class CanCollector:
    """Decodes frames with the DBC and assembles one telemetry record per 10 s tick."""
    def __init__(self, dbc):
        self.db = cantools.database.load_file(str(dbc))
        self.ticks = {}
        self.bad = 0

    def feed(self, msg):
        try:
            vals = self.db.decode_message(msg.arbitration_id, bytes(msg.data), scaling=True)
        except Exception:
            self.bad += 1                       # unknown id or wrong length: counted, never fatal
            return
        rec = self.ticks.setdefault(_tick(msg.timestamp), {})
        for sig, v in vals.items():
            col = SIGNAL_TO_COLUMN[sig]
            rec[col] = round(float(v), CAN_COLUMNS[col])

    def from_log(self, path):
        for m in can.io.CanutilsLogReader(str(path)):
            self.feed(m)
        return self

    def from_bus(self, bus, seconds):           # live: any python-can interface (socketcan vcan0 on the Pi, virtual in tests)
        end = time.time() + seconds
        while time.time() < end:
            m = bus.recv(timeout=0.2)
            if m is not None:
                self.feed(m)
        return self

    def rows(self):
        return {from_epoch(t): r for t, r in sorted(self.ticks.items())}


# ------------------------------------------------------------------ Android Vehicle HAL (property IDs verified against AOSP VehicleProperty.aidl)
VHAL_OUTSIDE_TEMP = 0x11600703       # ENV_OUTSIDE_TEMPERATURE: float, Celsius, global area
VHAL_TIRE_PRESSURE = 0x17600309      # TIRE_PRESSURE: float, kPa, per wheel (areas 1, 2, 4, 8)
WHEELS = (0x1, 0x2, 0x4, 0x8)        # LEFT_FRONT, RIGHT_FRONT, LEFT_REAR, RIGHT_REAR (VehicleAreaWheel.aidl)
KPA_PER_PSI = 6.894757293168361


def simulate_vhal(telemetry, out_jsonl):
    n = 0
    with open(out_jsonl, "w", encoding="utf-8") as f:
        for row in telemetry.itertuples(index=False):
            t = to_epoch(row.ts) + 0.5
            f.write(json.dumps({"propId": VHAL_OUTSIDE_TEMP, "areaId": 0, "wall": t, "value": float(row.ambient_c)}) + "\n")
            for a in WHEELS:
                f.write(json.dumps({"propId": VHAL_TIRE_PRESSURE, "areaId": a, "wall": t, "value": float(row.tire_psi) * KPA_PER_PSI}) + "\n")
            n += 5
    return n


def collect_vhal(path):
    ticks = {}
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        rec = ticks.setdefault(_tick(r["wall"]), {"tires": []})
        if r["propId"] == VHAL_OUTSIDE_TEMP:
            rec["ambient_c"] = round(float(r["value"]), 1)
        elif r["propId"] == VHAL_TIRE_PRESSURE:
            rec["tires"].append(float(r["value"]) / KPA_PER_PSI)
    out = {}
    for t, rec in sorted(ticks.items()):
        row = {}
        if "ambient_c" in rec:
            row["ambient_c"] = rec["ambient_c"]
        if rec["tires"]:
            row["tire_psi"] = round(sum(rec["tires"]) / len(rec["tires"]), 1)
        out[from_epoch(t)] = row
    return out


# ------------------------------------------------------------------ SOME/IP (pure Python codec; simplified payload, documented below)
SOMEIP_SERVICE = {"ADAS": 0x2000, "BMS": 0x3000, "OTA": 0x4000, "SYSTEM": 0x5000}
SERVICE_CATEGORY = {v: k for k, v in SOMEIP_SERVICE.items()}
EVENT_ID, NOTIFICATION, SEV = 0x8001, 0x02, ["info", "low", "medium", "high"]


def someip_encode(category, ts, severity, code, reason, detail, session=1):
    """16-byte SOME/IP header (service, event, length, client, session, protocol 1, interface 1, NOTIFICATION, ok) + our payload:
    u32 epoch seconds, u8 severity, then three strings each as u8 length + UTF-8 (code, reason, detail)."""
    pl = struct.pack(">IB", to_epoch(ts), SEV.index(severity))
    for s in (code, reason, detail):
        b = s.encode("utf-8")
        pl += struct.pack(">B", len(b)) + b
    return struct.pack(">HHIHHBBBB", SOMEIP_SERVICE[category], EVENT_ID, 8 + len(pl), 0, session & 0xFFFF, 1, 1, NOTIFICATION, 0) + pl


def someip_decode(data):
    if len(data) < 16:
        raise ValueError("short SOME/IP message")
    svc, ev, length, client, session, pv, iv, mtype, rc = struct.unpack(">HHIHHBBBB", data[:16])
    if pv != 1 or mtype != NOTIFICATION or length != len(data) - 8 or svc not in SERVICE_CATEGORY:
        raise ValueError("not a notification of a known service")
    epoch, sev = struct.unpack(">IB", data[16:21])
    pos, strs = 21, []
    for _ in range(3):
        n = data[pos]
        strs.append(data[pos + 1:pos + 1 + n].decode("utf-8"))
        pos += 1 + n
    return {"ts": from_epoch(epoch), "category": SERVICE_CATEGORY[svc], "code": strs[0], "reason": strs[1], "detail": strs[2],
            "severity": SEV[sev]}


SOMEIP_CATEGORIES = tuple(SOMEIP_SERVICE)


def simulate_someip(events, out_bin, udp_to=None):
    """Writes every event as a SOME/IP notification (length-prefixed binary log); optionally also sends it live over UDP."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) if udp_to else None
    n = 0
    with open(out_bin, "wb") as f:
        for i, e in enumerate(events.itertuples(index=False)):
            if e.category not in SOMEIP_CATEGORIES:
                continue
            msg = someip_encode(e.category, e.ts, e.severity, e.code, e.reason, e.detail, session=i + 1)
            f.write(struct.pack(">I", len(msg)) + msg)
            if sock:
                sock.sendto(msg, udp_to)
            n += 1
    return n


class SomeIpCollector:
    def __init__(self):
        self.events, self.bad = [], 0

    def feed(self, data):
        try:
            self.events.append(someip_decode(data))
        except Exception:
            self.bad += 1

    def from_log(self, path):
        raw = open(path, "rb").read()
        pos = 0
        while pos + 4 <= len(raw):
            (n,) = struct.unpack(">I", raw[pos:pos + 4])
            self.feed(raw[pos + 4:pos + 4 + n])
            pos += 4 + n
        return self

    def from_udp(self, sock, seconds):
        sock.settimeout(0.2)
        end = time.time() + seconds
        while time.time() < end:
            try:
                self.feed(sock.recv(2048))
            except socket.timeout:
                pass
        return self


# ------------------------------------------------------------------ UDS (ISO 14229-1) diagnostic trouble codes
DTC_INFO = {"P0A80": ("CELL_IMBALANCE", "high", 0x0101, "cell voltage delta {v:.0f} mV", 1.0),
            "P0AFA": ("LOW_14V_SYSTEM_VOLTAGE", "high", 0x0102, "12 V system voltage {v:.1f} V", 0.01)}
DID_FOR = {info[2]: code for code, info in DTC_INFO.items()}


def dtc_to_bytes(code):                 # SAE J2012 text -> 2 bytes, plus a failure-type byte (0x00)
    sys_ = "PCBU".index(code[0])
    v = (sys_ << 14) | (int(code[1]) << 12) | int(code[2:], 16)
    return struct.pack(">HB", v, 0x00)


def bytes_to_dtc(b):
    v = (b[0] << 8) | b[1]
    return "PCBU"[v >> 14] + str((v >> 12) & 3) + format(v & 0xFFF, "03X")


def uds_response(code, raw_value):
    """Two positive responses a tester gets: 0x19 0x02 (DTC list with status) and 0x19 0x04 (freeze frame with one data identifier)."""
    dtc = dtc_to_bytes(code)
    status = 0x09                         # testFailed + confirmedDTC
    lst = bytes([0x59, 0x02, 0xFF]) + dtc + bytes([status])
    did = DTC_INFO[code][2]
    snap = bytes([0x59, 0x04]) + dtc + bytes([status, 0x01, 0x01]) + struct.pack(">HH", did, int(raw_value))
    return lst, snap


def simulate_uds(events, out_log):
    n = 0
    with open(out_log, "w", encoding="utf-8") as f:
        for e in events.itertuples(index=False):
            if e.category != "DTC":
                continue
            raw = float(re.findall(r"\d+(?:\.\d+)?", e.detail)[-1]) / DTC_INFO[e.code][4]      # the measured value is the last number in the text
            lst, snap = uds_response(e.code, round(raw))
            f.write(f"{e.ts} {lst.hex()} {snap.hex()}\n")
            n += 1
    return n


def collect_uds(path):
    out = []
    for line in open(path, encoding="utf-8"):
        date, clock, lst_hex, snap_hex = line.split()
        lst, snap = bytes.fromhex(lst_hex), bytes.fromhex(snap_hex)
        if lst[0] != 0x59 or lst[1] != 0x02 or snap[0] != 0x59 or snap[1] != 0x04:
            continue                      # negative or unexpected response
        code = bytes_to_dtc(lst[3:5])
        did, val = struct.unpack(">HH", snap[-4:])
        reason, sev, expect_did, template, scale = DTC_INFO[code]
        if did != expect_did:
            continue
        out.append({"ts": f"{date} {clock}", "category": "DTC", "code": code, "reason": reason,
                    "detail": template.format(v=val * scale), "severity": sev})
    return out


# ------------------------------------------------------------------ QNX / syslog text
LOG_RE = re.compile(r"^\[(?P<level>[A-Z]+)\] (?P<ts>\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (?P<source>[\w.]+): (?P<rest>.*)$")


def simulate_syslog(logs, out_txt):
    with open(out_txt, "w", encoding="utf-8") as f:
        for r in logs.itertuples(index=False):
            f.write(r.text + "\n")
    return len(logs)


def collect_syslog(path):
    out = []
    for line in open(path, encoding="utf-8"):
        m = LOG_RE.match(line.rstrip("\n"))
        if m:
            out.append({"ts": m["ts"], "level": m["level"], "source": m["source"], "text": line.rstrip("\n")})
    return out
