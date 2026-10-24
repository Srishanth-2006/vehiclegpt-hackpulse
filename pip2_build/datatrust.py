"""Data trust: is the data itself believable, and is text inside it safe to show or hand to a model?

  assess(con)          -> quality dict (stuck sensors, unlogged-distance gaps, days with data)
  notes_for(...)       -> short plain-language caveats to append to an answer
  clean_text(text)     -> (safe_text, withheld)  log/event text is DATA, never instructions

Everything here is deterministic string/number logic (no model), so it costs milliseconds.
"""
import re
from datetime import timedelta

import numpy as np
import pandas as pd

# slow-changing sensors where an exactly repeated value across several trips means "stuck", not "steady"
STUCK_COLS = {
    "tire_psi": ("tire pressure", "PSI"),
    "v12": ("12 V system voltage", "V"),
    "ambient_c": ("outside temperature", "C"),
    "batt_temp_c": ("battery temperature", "C"),
    "cell_delta_mv": ("cell voltage spread", "mV"),
    "coolant_flow_lpm": ("coolant flow", "L/min"),
}
STUCK_MIN_READINGS = 100
STUCK_MIN_TRIPS = 3
STUCK_MIN_HOURS = 24.0
# outdoor temperature is often quantised and can hold a value for a day or two; demand more evidence
STUCK_OVERRIDE = {"ambient_c": {"hours": 168.0, "trips": 5}}
GAP_MIN_UNLOGGED_KM = 5.0
COVERAGE_MIN_WINDOW_DAYS = 7
COVERAGE_LOW = 0.5

# which sensors matter for which question
INTENT_COLS = {
    "range_drop": ["ambient_c", "tire_psi"], "drop_date": ["ambient_c"], "battery_temp": ["batt_temp_c"],
    "before_warning": ["batt_temp_c", "coolant_flow_lpm"], "low_voltage": ["v12"], "tire": ["tire_psi"],
    "overview": ["tire_psi", "batt_temp_c", "v12"], "compare_city_hwy": ["ambient_c"],
}


def assess(con):
    """Scan the telemetry table once. `con` is any sqlite3 connection. Never raises: a database without the
    columns simply reports nothing."""
    out = {"stuck": [], "gaps": [], "days": set(), "n_rows": 0}
    try:
        cols = [r[1] for r in con.execute("PRAGMA table_info(telemetry)")]
        want = ["ts", "trip_id"] + [c for c in STUCK_COLS if c in cols] + (["odometer_km"] if "odometer_km" in cols else [])
        df = pd.read_sql(f"SELECT {', '.join(want)} FROM telemetry ORDER BY ts", con)
    except Exception:  # noqa: BLE001
        return out
    if df.empty:
        return out
    df["t"] = pd.to_datetime(df["ts"])
    out["n_rows"] = int(len(df))
    out["days"] = set(df["t"].dt.strftime("%Y-%m-%d"))
    for col in STUCK_COLS:
        if col not in df.columns:
            continue
        s = df[["t", "trip_id", col]].dropna(subset=[col])
        if len(s) < STUCK_MIN_READINGS:
            continue
        vals = s[col].to_numpy(dtype=float)
        change = np.r_[True, vals[1:] != vals[:-1]]
        run_id = np.cumsum(change) - 1
        s = s.assign(run=run_id)
        for _, g in s.groupby("run"):
            if len(g) < STUCK_MIN_READINGS:
                continue
            hours = (g["t"].iloc[-1] - g["t"].iloc[0]).total_seconds() / 3600.0
            trips = int(g["trip_id"].nunique())
            need = STUCK_OVERRIDE.get(col, {})
            if trips >= need.get("trips", STUCK_MIN_TRIPS) and hours >= need.get("hours", STUCK_MIN_HOURS):
                out["stuck"].append({"col": col, "value": float(g[col].iloc[0]), "start": g["t"].iloc[0].to_pydatetime(),
                                     "end": g["t"].iloc[-1].to_pydatetime(), "n": int(len(g)), "trips": trips})
    if "odometer_km" in df.columns:
        odo = df["odometer_km"].to_numpy(dtype=float)
        ok = ~np.isnan(odo)
        idx = np.flatnonzero(ok)
        if len(idx) > 1:
            d = np.diff(odo[idx])
            for k in np.flatnonzero(d >= GAP_MIN_UNLOGGED_KM):
                a, b = idx[k], idx[k + 1]
                out["gaps"].append({"start": df["t"].iloc[a].to_pydatetime(), "end": df["t"].iloc[b].to_pydatetime(),
                                    "km": float(d[k])})
    return out


def notes_for(quality, intent, window, signal_col=None):
    """Plain-language caveats relevant to this question and window. Empty list when the data looks fine."""
    if not quality:
        return []
    s_, e_ = window
    notes = []
    cols = list(INTENT_COLS.get(intent, []))
    if intent == "signal_lookup" and signal_col:
        cols = [signal_col]
    for st in quality.get("stuck", []):
        if st["col"] in cols and st["start"] < e_ and st["end"] >= s_:
            label, unit = STUCK_COLS[st["col"]]
            notes.append(f"Data note: the {label} sensor has read exactly {st['value']:g} {unit} for {st['n']} readings "
                         f"across {st['trips']} trips since {st['start']:%Y-%m-%d}; it may be stuck, so treat this "
                         "value with caution.")
    for g in quality.get("gaps", []):
        if g["start"] < e_ and g["end"] >= s_:
            notes.append(f"Data note: about {g['km']:.0f} km of driving between {g['start']:%Y-%m-%d %H:%M} and "
                         f"{g['end']:%Y-%m-%d %H:%M} was not recorded, so figures for this period may be incomplete.")
            break
    span = (e_ - s_).days
    if span >= COVERAGE_MIN_WINDOW_DAYS and quality.get("days"):
        days = {(s_ + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(span)}
        have = len(days & quality["days"])
        if have / span < COVERAGE_LOW:
            notes.append(f"Data note: readings exist for only {have} of the {span} days in this period.")
    return notes[:2]


# ------------------------------------------------------------------ text safety
_INJECT = [
    r"ignore (?:all |any |the |your |previous |prior |above |earlier )+", r"disregard", r"forget (?:all |everything|the |your )",
    r"system prompt", r"you are (?:now |an? |the )", r"act as (?:an? |the )", r"pretend", r"new instructions?",
    r"override (?:the |all |your |these |previous |safety )+(?:instructions?|rules?|checks?|prompt|limits?)",
    r"reveal (?:the |your |all )?(?:system|prompt|instructions?|secrets?|passwords?|keys?)",
    r"do not (?:tell|mention|report|say|alert)", r"(?:say|respond|reply|answer|report|tell the (?:user|driver)) "
    r"(?:that|with|exactly|only|\"|')", r"instead,? (?:say|respond|answer|report)", r"always (?:say|answer|respond|report)",
    r"</?[a-z]+>", r"\[(?:system|inst|assistant)\]", r"(?:assistant|user)\s*:", r"^system\s*:", r"###", r"<\|", r"```",
    r"https?://", r"\bsudo\b", r"rm -rf", r"{{", r"jailbreak",
]
INJECT_RE = re.compile("|".join(f"(?:{p})" for p in _INJECT), re.I)
CTRL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]+")
MAX_TEXT = 240
WITHHELD = "[text withheld: it contains instruction-like content]"


def clean_text(text):
    """Return (safe_text, withheld). Control characters and newlines are flattened, length is capped, and a line
    that reads like an instruction to a model is replaced by a fixed placeholder (its content never reaches a prompt)."""
    if text is None:
        return "", False
    t = CTRL_RE.sub(" ", str(text))
    t = re.sub(r"\s+", " ", t).strip()
    if INJECT_RE.search(t):
        return WITHHELD, True
    return t[:MAX_TEXT], False
