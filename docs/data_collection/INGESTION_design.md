# Vehicle data collection layer (Case Study 5, "Vehicle Data Collection")

Code: `ingest_build/` (ingest_lib.py, ingest.py, run_ingest_test.py, answers_dump.py, run/vehicle.dbc). Written 2026-10-18.

## What it does
Five read-only collectors turn protocol traffic into the three tables the assistant already queries (telemetry, events, logs).
The assistant's rule engine then builds `findings` from the telemetry exactly as before, so nothing downstream changed.

| Source | Library / format | Output | Notes |
|---|---|---|---|
| CAN / CAN-FD | python-can + cantools, DBC file (5 messages, 15 signals) | telemetry | Live (socketcan on the Pi) or a candump log. Frames are grouped on the 10 s tick. Unknown or malformed frames are counted, never fatal. |
| Android Vehicle HAL | property values; IDs checked against AOSP `VehicleProperty.aidl`: ENV_OUTSIDE_TEMPERATURE 0x11600703 (Celsius), TIRE_PRESSURE 0x17600309 (kPa, wheel areas 1/2/4/8) | telemetry (outside temperature, tire pressure) | kPa is averaged over four wheels and converted to PSI. |
| SOME/IP over UDP | pure-Python 16-byte header codec (service, event 0x8001, length, session, protocol 1, NOTIFICATION) | events (ADAS 0x2000, BMS 0x3000, OTA 0x4000, SYSTEM 0x5000) | Header rules are checked (length, protocol version, message type, known service); anything else is rejected and counted. |
| UDS diagnostics (ISO 14229) | ReadDTCInformation 0x19 0x02 (DTC list) and 0x19 0x04 (freeze frame) | events (fault codes with measured value) | DTC text <-> SAE J2012 bytes; the freeze-frame data identifier carries the measured value. |
| QNX / syslog text | `[LEVEL] time source: text` lines | logs | |

## Test (run_ingest_test.py)
Simulated ECUs turn the existing database into protocol traffic. The collectors see only that traffic. Result of the last run:
- 45,300 CAN frames, 45,300 VHAL values, 30 SOME/IP notifications, 2 UDS responses, 49 log lines.
- Live paths: 200/200 CAN frames decoded correctly on an in-process virtual bus; 30/30 SOME/IP notifications over UDP loopback.
- Ingested database vs original: telemetry 9,060/9,060 rows, every column within 1e-6; events 32/32; logs 49/49; findings 39/39.
- The assistant gives exactly the same answer on both databases for 144/144 questions (100 pasted + 44 earlier).

## Limits (stated plainly)
- The ECU side is simulated from our own database. This proves the decoding and storage path, not behaviour on a real vehicle's signals, timing or noise.
- Not tested on the Raspberry Pi: socketcan/vcan input (python-can supports it; commands below).
- SOME/IP: simplified payload; no service discovery or segmentation. UDS: no ISO-TP/DoIP transport; the tester side is read-only polling by design.
- VHAL: replayed property values, not a running Android Automotive / Cuttlefish instance. Syslog: text lines, not binary slog2.
- Camera feeds are not ingested. ADAS camera state reaches the assistant as SOME/IP events (for example CAMERA_OBSCURED).
- Safety: collectors only listen. No code path writes to a vehicle network.

## Pi / virtual CAN (not run here)
```
sudo modprobe vcan && sudo ip link add dev vcan0 type vcan && sudo ip link set up vcan0
python -c "import can; bus = can.Bus(interface='socketcan', channel='vcan0')"   # then CanCollector.from_bus(bus, seconds)
```

## Retention
Telemetry at a 10 s cadence is about 9,060 rows for four weeks (a few MB). The deck should state the retention rule (rolling window, daily compaction) as a design choice; it is not implemented here.

## Append-only growth of the stored data (2026-10-18)
`ingest_build/append_ingest.py` adds new traffic to an EXISTING database and can never change what is stored:
backup first; SQLite refuses UPDATE / DELETE / DROP / ALTER on telemetry, events and logs during the run; rows already stored are skipped
(same timestamp, or an identical event/log row); afterwards the old rows are re-read and must be identical, otherwise the backup is restored;
the findings table is then rebuilt from the larger telemetry. `test_append.py` (10 checks, all passed): a repeated feed adds 0 rows; four new weeks add 9,060 telemetry /
32 events / 49 logs; every old row is unchanged and in place; repeating the new feed adds nothing; the four forbidden statements are refused; a backup exists.
Limit: tested on simulated traffic and a copy of the database; a retention (rolling window) rule is still a design choice, not built.
