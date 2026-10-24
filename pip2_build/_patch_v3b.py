"""Follow-up patch: no-data wording for 'unsupported' data questions, warning-light prototypes, dialog test update."""
from pathlib import Path

HERE = Path(__file__).parent
p = HERE / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert a in s, a[:80]
    s = s.replace(a, b, 1)


rep('''"vehicle health check", "anything unusual happened"],''',
    '''"vehicle health check", "anything unusual happened",
                 "a warning light came on and then went away", "why did random warning lights appear on the dashboard"],''')
rep('''"low_voltage": ["is there a problem with the 12v battery", "why did random warning lights appear on the dashboard",
                    "electrical problems and low voltage",''', '''"low_voltage": ["is there a problem with the 12v battery",
                    "electrical problems and low voltage",''')
rep('''            msg = COMMAND_REFUSAL if p["refuse"] == "command" else OUT_OF_SCOPE
            return {"answer": msg, "path": "refuse", "tier": "easy", "intent": p["intent"],
                    "total_ms": (time.perf_counter() - T0) * 1000, "frame": frame, **res_t}''',
    '''            nd = self.lexicon.no_data_match(normalize_q(question)) if (p["refuse"] == "unsupported" and self.lexicon) else None
            if nd:   # a vehicle question about data this car does not record: say that, not "outside what I can do"
                return {"answer": f"I don't have {nd} data in the stored vehicle logs.", "path": "no_data", "tier": "easy",
                        "intent": "unknown", "total_ms": (time.perf_counter() - T0) * 1000, "frame": frame, **res_t}
            msg = COMMAND_REFUSAL if p["refuse"] == "command" else OUT_OF_SCOPE
            return {"answer": msg, "path": "refuse", "tier": "easy", "intent": p["intent"],
                    "total_ms": (time.perf_counter() - T0) * 1000, "frame": frame, **res_t}''')
p.write_text(s, encoding="utf-8")

t = HERE / "tests_stage2.py"
ts_ = t.read_text(encoding="utf-8")
old = '''t["path"] == "multi" and t["answer"].count("\\n") == 1 and "1)" in t["answer"] and "2)" in t["answer"]'''
assert old in ts_, "dialog 8 test line not found"
new = '''t["path"] == "multi" and "1)" not in t["answer"] and "\\n" not in t["answer"] and len(t["answer"].split()) > 12'''
t.write_text(ts_.replace(old, new, 1), encoding="utf-8")
print("patched; 0x08:", p.read_bytes().count(b"\x08"))
