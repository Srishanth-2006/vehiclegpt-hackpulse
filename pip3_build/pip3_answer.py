"""Answer presentation layer (issues 5 and 6). Works on the FINAL verified text of PIP2's answer; it adds nothing that is not in
the verified facts, so the guards and the AI checks upstream are unaffected.
  - a plain yes/no question about tires, battery cooling or efficiency starts with Yes. / No. built only from the verified numbers
  - 'between the previous and current window ending X' and 'Also from your data:' are replaced by plain wording
  - a question about 'now' says how old the newest reading is (the log is stored data, not a live feed)"""
import re
import sqlite3

import pip3  # noqa: F401  (sets up the path to pip2_build)
import vehicle_rag as vr

POLAR_START = re.compile(r"^(?:and |also |so |ok |okay )?(?:is|are|was|were|did|does|do|has|have|had)\b", re.I)
OK_WORDS = re.compile(r"(?<!\w)(ok|okay|fine|good|alright|all right|right|enough|healthy|proper|properly|normal|correct)(?!\w)", re.I)
LOW_WORDS = re.compile(r"(?<!\w)(low|under|underinflated|flat|soft|deflated|too low)(?!\w)", re.I)
BAD_WORDS = re.compile(r"(?<!\w)(problem|wrong|failing|failed|faulty|broken|leaking|issue)(?!\w)", re.I)
WORSE_EFF = re.compile(r"(?<!\w)(less efficient|worse|using more|use more|burn\w* more|consum\w* more|more energy)(?!\w)", re.I)
BETTER_EFF = re.compile(r"(?<!\w)(more efficient|better|improv\w*|less energy)(?!\w)", re.I)
NOW_RE = re.compile(r"(?<!\w)(right now|currently|at the moment|now|current)(?!\w)", re.I)


def headline(question, intent, facts, triggered=None):
    if not facts or not question:
        return ""
    sent = next((s.strip() for s in re.split(r"(?<=[.?!])\s+", question) if POLAR_START.match(s.strip())), None)
    if not sent or re.search(r"(?<!\w)or(?!\w)", sent, re.I):
        return ""                                       # 'A or B' is not a yes/no question
    f0 = facts[0]
    if intent == "tire" and re.search(r"tire|tyre|pressure", sent, re.I):
        m = re.search(r"([\d.]+) PSI \(recommended about ([\d.]+) PSI\)", f0)
        if m:
            low = float(m.group(1)) <= float(m.group(2)) - 2
            if LOW_WORDS.search(sent):
                yn = "Yes" if low else "No"
            elif OK_WORDS.search(sent):
                yn = "No" if low else "Yes"
            else:
                return ""
            return f"{yn}. Tire pressure is {'below' if low else 'close to'} the recommended level ({m.group(1)} PSI against about {m.group(2)} PSI)."
    if intent in ("before_warning", "battery_temp") and "R_SEQ_BEFORE_WARNING" in (triggered or []) and re.search(r"cool|coolant|pump", sent, re.I):
        for f in facts:
            m = re.search(r"Coolant flow fell from ([\d.]+) L/min to ([\d.]+) L/min", f)
            if m:
                yn = "No" if OK_WORDS.search(sent) else "Yes" if BAD_WORDS.search(sent) else ""
                return f"{yn}. Coolant flow fell from {m.group(1)} to {m.group(2)} L/min before the battery warning." if yn else ""
    if intent == "range_drop" and (WORSE_EFF.search(sent) or BETTER_EFF.search(sent)) and not re.search(r"going to|will|would", sent, re.I):
        m = re.search(r"changed ([+-]\d+)% \((\d+) -> (\d+) Wh/km\)", f0)
        if m:
            chg, worse = int(m.group(1)), bool(WORSE_EFF.search(sent))
            if abs(chg) < 3:
                return f"No. Energy use per km is about the same ({m.group(2)} to {m.group(3)} Wh/km)."
            up = chg > 0
            return f"{'Yes' if up == worse else 'No'}. Energy use per km is {'up' if up else 'down'} {abs(chg)}% ({m.group(2)} to {m.group(3)} Wh/km)."
    return ""


def latest_reading():
    con = sqlite3.connect(vr.DB)
    try:
        return con.execute("SELECT MAX(ts) FROM telemetry").fetchone()[0]
    finally:
        con.close()


def plain(text):
    text = re.sub(r"between the previous and current window ending (\d{4}-\d\d-\d\d)", r"compared with the previous period (up to \1)", text)
    return text.replace("Also from your data:", "Also relevant:")


def present(question, result):
    """result: the dict returned by Assistant.answer. Returns the text the driver should see."""
    text = plain(result.get("verified_answer") and result["answer"] or result["answer"])
    head = headline(question, result.get("intent"), result.get("facts"), result.get("triggered"))
    if head and not text.startswith(head):
        text = head + " " + text
    if NOW_RE.search(question) and result.get("path") in ("template", "cache", "slm") and "not live" not in text:
        ts = latest_reading()
        if ts:
            text += f" (Newest stored reading: {ts[:16]}; this is stored data, not live.)"
    return text


ADVICE_RE = re.compile(r"\byou should\b|\bI (?:recommend|suggest|advise)\b|\bmake sure\b|\bit is (?:best|recommended)\b|\bI would\b", re.I)
CLAIM_START = re.compile(r"^\s*(?:yes|no|sure|definitely|absolutely|certainly)\b", re.I)
NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def rewrite_ok(final, verified, question=""):
    """Extra acceptance test for an AI rewrite, on top of PIP2's own checks (numbers/codes/causes/order/false all-clear).
    Found by test_ai_rewrite.py: the 0.5B model opens with 'Yes, ...' or advice the data does not state, and misstates units.
    Returns (ok, reason)."""
    if CLAIM_START.match(final) and not CLAIM_START.match(verified):
        return False, "opens with a yes/no claim the data did not state"
    if ADVICE_RE.search(final) and not ADVICE_RE.search(verified):
        return False, "gives advice the data did not state"
    if re.search(r"per 100 ?k", final, re.I) and "Wh/km" in final and not re.search(r"per 100 ?k", verified, re.I):
        return False, "misstates a unit (Wh/km is not per 100 km)"
    extra = set(NUM_RE.findall(final)) - set(NUM_RE.findall(verified)) - set(NUM_RE.findall(question))
    if extra:
        return False, f"numbers not in the verified text: {sorted(extra)}"
    return True, ""


class Answerer:
    def __init__(self, assistant, model=None):
        self.a, self.model = assistant, model

    def ask(self, question, ai=False):
        r = self.a.answer(question, model=self.model, ai=ai, num_thread=2)
        if r.get("ai_used") and not r.get("guard_fallback"):
            ok, why = rewrite_ok(r["answer"], r.get("verified_answer", r["answer"]), question)
            if not ok:                       # keep the verified text; record why the rewrite was refused
                r = {**r, "answer": r["verified_answer"], "pip3_rewrite_refused": why}
        return present(question, r), r
