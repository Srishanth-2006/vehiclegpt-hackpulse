"""Round 5: trip words beat the generic 'summarise' rule; one ask keeps its context; month-name dates in the guard."""
from pathlib import Path

p = Path(__file__).parent / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert a in s, a[:90]
    s = s.replace(a, b, 1)


rep('''        if intent == "unknown" and not p["refuse"] and re.search(r"(?<!\\w)(summar\\w*|recap|overview)(?!\\w)", ql):
            intent = "overview"''', '''        if (intent == "unknown" and not p["refuse"] and re.search(r"(?<!\\w)(trips?|drives?|driving|journeys?|commutes?)(?!\\w)", ql)
                and re.search(r"(?<!\\w)(summar\\w*|recap|overview|sum up|how many|how far|tell me about|how was|how did)(?!\\w)", ql)):
            intent = "trip_summary"   # "summarise my trips" is about driving, not about faults
        if intent == "unknown" and not p["refuse"] and re.search(r"(?<!\\w)(summar\\w*|recap|overview)(?!\\w)", ql):
            intent = "overview"''')

rep('''            if len(asks) == 1:
                return [asks[0]]
            return [t]''', '''            if len(asks) == 1:
                if parse_query(normalize_q(asks[0]))["intent"] == "unknown":
                    return [t]                       # the one ask has no topic of its own: keep the context sentence
                return [asks[0]]
            return [t]''')

rep('''        years = {float(y) for d_ in ctx_dt for y in re.findall(r"(?<!\\d)(\\d{4})(?!\\d)", d_)}''',
    '''        years = {float(y) for d_ in ctx_dt for y in re.findall(r"(?<!\\d)(\\d{4})(?!\\d)", d_)}
        if re.search(r"(?<!\\w)(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*(?!\\w)", ans_n, re.I):
            for d_ in ctx_dt:                      # "October 10" is a rewording of 2026-10-10: its day and month are fine
                m_ = re.match(r"\\d{4}-(\\d{2})-(\\d{2})", d_)
                if m_:
                    allowed |= {float(m_.group(1)), float(m_.group(2))}''')
p.write_text(s, encoding="utf-8")
print("0x08:", p.read_bytes().count(b"\x08"))
