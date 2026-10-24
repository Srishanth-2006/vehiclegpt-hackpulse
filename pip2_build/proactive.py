"""Proactive alerts (H3): the assistant can speak first, deterministically and without a model.

  alerts = proactive.scan(con, rules, since, now)
Looks at findings and events that appeared after `since`, ranks them by severity, de-duplicates (one alert per rule per
day) and phrases them from the rulebook explanation. A caller keeps `since` (or an Alerts object) between scans so the
same condition is announced once, and again only if it recurs on a new day.
"""
import json
from datetime import datetime, timedelta

SEV_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}
FMT = "%Y-%m-%d %H:%M:%S"
# only conditions that deserve an interruption; info-level rules stay answer-on-request
ALERT_RULES = {"R_BATT_OVERTEMP", "R_BATT_WARM", "R_CELL_IMBALANCE", "R_LV_12V_LOW", "R_RANGE_TIRE"}
ALERT_EVENTS = {("DTC", None), ("ADAS", "SYSTEM_FAULT")}


class Alerts:
    """Keeps what has already been announced."""

    def __init__(self):
        self.seen = set()

    def new(self, items):
        out = []
        for it in items:
            if it["key"] not in self.seen:
                self.seen.add(it["key"])
                out.append(it)
        return out


def scan(con, rules_by_id, since, now):
    items = []
    s, e = since.strftime(FMT), now.strftime(FMT)
    try:
        rows = con.execute("SELECT rule_id, ts_start, duration_s, peak, minv FROM findings WHERE ts_start>? AND ts_start<=? "
                           "ORDER BY ts_start", (s, e)).fetchall()
    except Exception:  # noqa: BLE001  (no findings table on this database yet)
        rows = []
    for r in rows:
        rid = r["rule_id"] if hasattr(r, "keys") else r[0]
        if rid not in ALERT_RULES or rid not in rules_by_id:
            continue
        ts = r["ts_start"] if hasattr(r, "keys") else r[1]
        dur = (r["duration_s"] if hasattr(r, "keys") else r[2]) or 0
        peak = r["peak"] if hasattr(r, "keys") else r[3]
        minv = r["minv"] if hasattr(r, "keys") else r[4]
        rule = rules_by_id[rid]
        try:
            body = rule["explanation"].format(duration_min=dur / 60.0, peak=peak or 0, minv=minv or 0, count=1,
                                              base=0, recent=0, delta=0, rel=0, lookback=30)
        except Exception:  # noqa: BLE001
            body = rule["title"]
        items.append({"key": (rid, ts[:10]), "severity": rule.get("severity", "info"), "rule": rid, "ts": ts,
                      "text": f"{rule['title']} at {ts[11:16]} on {ts[:10]}. {body}"})
    try:
        ev = con.execute("SELECT ts, category, code, reason, detail FROM events WHERE ts>? AND ts<=? ORDER BY ts", (s, e)).fetchall()
    except Exception:  # noqa: BLE001
        ev = []
    for x in ev:
        g = (lambda k, i: x[k] if hasattr(x, "keys") else x[i])
        cat, code, reason, ts = g("category", 1), g("code", 2), g("reason", 3), g("ts", 0)
        if (cat, None) in ALERT_EVENTS or (cat, reason) in ALERT_EVENTS:
            items.append({"key": (f"{cat}:{code or reason}", ts[:10]), "severity": "medium" if cat == "DTC" else "low",
                          "rule": f"{cat}:{code or reason}", "ts": ts,
                          "text": f"{cat} event {code or reason} at {ts[11:16]} on {ts[:10]}."})
    best = {}
    for it in items:                       # one alert per rule per day: keep the first occurrence
        best.setdefault(it["key"], it)
    return sorted(best.values(), key=lambda i: (SEV_ORDER.get(i["severity"], 9), i["ts"]))
