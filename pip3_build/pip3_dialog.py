"""Follow-up handling (issue 7). Design chosen by the owner's brief: remember the last question and its time window for the whole
conversation; a short follow-up that has no topic of its own inherits them; a follow-up that names a topic of its own starts fresh.
PIP2's converse() already handles 'and last week?', 'how about <window>?' and bare 'why?'. This wrapper adds the three that failed:
  'and the day before?'   -> the previous day, as an explicit date
  'and P0AFA?'            -> the same kind of question about the new fault code
  'when was the last one?' -> the newest event of that kind, read from the event log (timestamp, code, reason)
Everything else is passed to converse() unchanged."""
import re
import sqlite3
from datetime import datetime, timedelta

import pip3_answer as pa
import pip3_guard as guard
import vehicle_rag as vr

CODE_RE = re.compile(r"\b([PCBU][0-9A-F]{4})\b", re.I)
DAY_BEFORE = re.compile(r"^(?:and |what about |how about )?(?:the )?(?:day before(?: that| yesterday)?|previous day|day prior)\b", re.I)
WHEN_LAST = re.compile(r"^(?:and )?when (?:was|did) (?:the )?(?:last|latest|most recent|previous)\b|\bwhen was (?:that|it)\b", re.I)
TIME_WORD = re.compile(r"\b(today|yesterday|week|month|day|days|ago|since|last|past|this morning|tonight)\b", re.I)
CANON = {"low_voltage": "How is the 12 V battery?", "soh": "How healthy is my battery?", "battery_temp": "What is the battery temperature?",
         "signal_lookup": "What is my battery charge level?", "range_drop": "Why is my battery draining faster?"}
CATEGORY = {"adas_events": ("ADAS", "driver-assist disengagement"), "dtc_list": ("DTC", "fault code"), "dtc_meaning": ("DTC", "fault code"),
            "before_warning": ("BMS", "battery warning"), "battery_temp": ("BMS", "battery warning")}


class Conversation:
    def __init__(self, assistant, sid="conv"):
        self.a, self.sid = assistant, sid
        self.last_q = self.last_intent = self.last_window = None

    def _events(self, cat, start, end):
        con = sqlite3.connect(vr.DB)
        try:
            return con.execute("SELECT ts, code, reason FROM events WHERE category=? AND ts>=? AND ts<=? ORDER BY ts DESC",
                               (cat, start, end)).fetchall()
        finally:
            con.close()

    def _rewrite(self, text):
        t = text.strip()
        words = len(t.split())
        if self.last_q is None or words > 8:
            return None, None
        if DAY_BEFORE.match(t) and self.last_window:
            s = datetime.strptime(self.last_window[0], "%Y-%m-%d %H:%M:%S")
            e = datetime.strptime(self.last_window[1], "%Y-%m-%d %H:%M:%S")
            if (e - s) <= timedelta(days=1, hours=1):
                d = (s - timedelta(days=1)).date()
                base = re.sub(r"\b(yesterday|today|last night|this morning)\b", "", self.last_q, flags=re.I).rstrip(" ?.")
                return f"{base} on {d:%Y-%m-%d}?", None
        cues = guard.cue_topics(vr.normalize_q(t))
        if len(cues) == 1 and not TIME_WORD.search(t) and self.last_intent in guard.BATTERY_FAMILY:
            topic = next(iter(cues))
            if topic != self.last_intent and topic in CANON:       # "and the 12 V one?": a different battery topic, not the same one again
                return CANON[topic], None
        m = CODE_RE.search(t)
        if m and self.last_intent in ("dtc_meaning", "dtc_list"):
            return f"what does {m.group(1).upper()} mean?", None
        if WHEN_LAST.search(t) and self.last_intent in CATEGORY and self.last_window:
            cat, label = CATEGORY[self.last_intent]
            ev = self._events(cat, *self.last_window)
            if ev:
                ts, code, reason = ev[0]
                return None, f"The most recent {label} in that period was at {ts}: {code} ({reason.replace('_', ' ').lower()})."
            return None, f"There was no {label} in that period."
        return None, None

    def turn(self, text):
        rewritten, canned = self._rewrite(text)
        if canned is not None:
            return {"answer": canned, "intent": self.last_intent, "frame": {"window": self.last_window}, "via": "event-log"}
        q = rewritten or text
        out = self.a.converse(self.sid, q, model=None, ai=False)
        fr = out.get("frame") or {}
        if out.get("intent") not in (None, "unknown") and fr.get("window"):
            self.last_intent, self.last_window = out["intent"], fr["window"]
            if not rewritten and guard.has_vehicle_word(vr.normalize_q(text), self.a.lexicon) and len(text.split()) > 2:
                self.last_q = text
            elif rewritten:
                self.last_q = rewritten
        out["answer"] = pa.present(q, {**out, **(out.get("result") or {}), "answer": out["answer"]})
        out["via"] = "rewrite" if rewritten else "converse"
        return out


class PlainConversation:
    """Baseline: PIP2's own converse() with no wrapper."""
    def __init__(self, assistant, sid="plain"):
        self.a, self.sid = assistant, sid

    def turn(self, text):
        out = self.a.converse(self.sid, text, model=None, ai=False)
        out["via"] = "converse"
        return out
