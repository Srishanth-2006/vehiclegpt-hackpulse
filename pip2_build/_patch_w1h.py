"""Wave 1, point 11: answer first.
- a yes/no question about tires, battery cooling or efficiency starts with a one-line Yes/No built only from the verified
  numbers (nothing the data does not state; 'A or B' questions and trend questions get no headline);
- jargon: 'between the previous and current window ending <date>' -> 'compared with the previous period (up to <date>)';
  'Also from your data:' -> 'Also relevant:'."""
from pathlib import Path

HERE = Path(__file__).parent


def edit(path, pairs):
    raw = Path(path).read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert a in s, (str(path), a[:90])
        s = s.replace(a, b, 1)
    if crlf:
        s = s.replace("\n", "\r\n")
    Path(path).write_bytes(s.encode("utf-8"))


edit(HERE / "vehicle_rag.py", [
    ('''between the previous and current window ending {p['window'][1]:%Y-%m-%d}."''',
     '''compared with the previous period (up to {p['window'][1]:%Y-%m-%d})."'''),
    ('''        return ai_text.rstrip() + " Also from your data: " + " ".join(extra), True''',
     '''        return ai_text.rstrip() + " Also relevant: " + " ".join(extra), True'''),
    ('''    # ------------------------------------------------------ generation
    @staticmethod
    def template_answer(facts, causes, explain, triggered=None):''',
     '''    # ------------------------------------------------------ generation
    POLAR_START = re.compile(r"^(?:and |also |so |ok |okay )?(?:is|are|was|were|did|does|do|has|have|had)\\b", re.I)
    OK_WORDS = re.compile(r"(?<!\\w)(ok|okay|fine|good|alright|all right|right|enough|healthy|proper|properly|normal|correct)(?!\\w)", re.I)
    LOW_WORDS = re.compile(r"(?<!\\w)(low|under|underinflated|flat|soft|deflated|too low)(?!\\w)", re.I)
    BAD_WORDS = re.compile(r"(?<!\\w)(problem|wrong|failing|failed|faulty|broken|leaking|issue)(?!\\w)", re.I)
    WORSE_EFF = re.compile(r"(?<!\\w)(less efficient|worse|using more|use more|burn\\w* more|consum\\w* more|more energy)(?!\\w)", re.I)
    BETTER_EFF = re.compile(r"(?<!\\w)(more efficient|better|improv\\w*|less energy)(?!\\w)", re.I)

    @classmethod
    def headline(cls, question, intent, facts, triggered=None):
        """One-line Yes/No for a plain yes/no question, from the verified facts only. Empty when the data does not settle it."""
        if not facts or not question:
            return ""
        sent = next((s.strip() for s in re.split(r"(?<=[.?!])\\s+", question) if cls.POLAR_START.match(s.strip())), None)
        if not sent or re.search(r"(?<!\\w)or(?!\\w)", sent, re.I):
            return ""                                   # 'A or B' is not a yes/no question
        f0 = facts[0]
        if intent == "tire" and re.search(r"tire|tyre|pressure", sent, re.I):
            m = re.search(r"([\\d.]+) PSI \\(recommended about ([\\d.]+) PSI\\)", f0)
            if m:
                psi, rec = float(m.group(1)), float(m.group(2))
                low = psi <= rec - 2
                if cls.LOW_WORDS.search(sent):
                    yn = "Yes" if low else "No"
                elif cls.OK_WORDS.search(sent):
                    yn = "No" if low else "Yes"
                else:
                    return ""
                state = "below" if low else "close to"
                return f"{yn}. Tire pressure is {state} the recommended level ({m.group(1)} PSI against about {m.group(2)} PSI)."
        if intent in ("before_warning", "battery_temp") and "R_SEQ_BEFORE_WARNING" in (triggered or []) \\
                and re.search(r"cool|coolant|pump", sent, re.I):
            for f in facts:
                m = re.search(r"Coolant flow fell from ([\\d.]+) L/min to ([\\d.]+) L/min", f)
                if m:
                    if cls.OK_WORDS.search(sent):
                        yn = "No"
                    elif cls.BAD_WORDS.search(sent):
                        yn = "Yes"
                    else:
                        return ""
                    return f"{yn}. Coolant flow fell from {m.group(1)} to {m.group(2)} L/min before the battery warning."
        if intent == "range_drop" and (cls.WORSE_EFF.search(sent) or cls.BETTER_EFF.search(sent)) \\
                and not re.search(r"going to|will|would", sent, re.I):
            m = re.search(r"changed ([+-]\\d+)% \\((\\d+) -> (\\d+) Wh/km\\)", f0)
            if m:
                chg = int(m.group(1))
                worse = bool(cls.WORSE_EFF.search(sent))
                if abs(chg) < 3:
                    return f"No. Energy use per km is about the same ({m.group(2)} to {m.group(3)} Wh/km)."
                up = chg > 0
                yn = "Yes" if (up == worse) else "No"
                return f"{yn}. Energy use per km is {'up' if up else 'down'} {abs(chg)}% ({m.group(2)} to {m.group(3)} Wh/km)."
        return ""

    @staticmethod
    def template_answer(facts, causes, explain, triggered=None):'''),
    ('''        template = self.template_answer(facts, causes, explain, triggered)
        if fallback_note and template and template != ABSTAIN:
            template = fallback_note + " " + template''',
     '''        template = self.template_answer(facts, causes, explain, triggered)
        if fallback_note and template and template != ABSTAIN:
            template = fallback_note + " " + template
        head = self.headline(question, p["intent"], facts, triggered) if (facts and template != ABSTAIN) else ""
        if head:
            template = head + " " + template                      # answer first: a plain yes/no question gets Yes/No up front
            r["headline"] = head'''),
])
print("patched W1h")
