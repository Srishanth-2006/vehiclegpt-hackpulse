"""Follow-up: sentence start must ignore decimal points; merged answers also note impossible asks."""
from pathlib import Path

HERE = Path(__file__).parent
p = HERE / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert a in s, a[:80]
    s = s.replace(a, b, 1)


rep('''            start = max(ai_text.rfind(".", 0, m.start()), ai_text.rfind("\\n", 0, m.start())) + 1''',
    '''            bounds = [x.end() for x in re.finditer(r"[.!?](?=\\s)|\\n", ai_text[:m.start()])]
            start = bounds[-1] if bounds else 0   # a decimal point such as 11.5 is not a sentence end''')
rep('''        if oos:
            notes.append("I can't control the car, play music, make calls or navigate; I can only report on this "
                         "vehicle's data.")''', '''        if oos:
            notes.append("I can't control the car, play music, make calls or navigate; I can only report on this "
                         "vehicle's data.")
        whole = " ".join(parts)
        notes += [msg for rx, msg in ASK_NOTES if rx.search(whole) and msg not in notes]''')
p.write_text(s, encoding="utf-8")

t = HERE / "tests_understanding_v3.py"
x = t.read_text(encoding="utf-8")
old = 'r = a.answer(q4, use_cache=False)\ncheck("  with the out-of-scope wording'
assert old in x
x = x.replace(old, 'r = a.answer(q4, model="stub", use_cache=False)\ncheck("  with the out-of-scope wording', 1)
t.write_text(x, encoding="utf-8")
print("patched; 0x08:", p.read_bytes().count(b"\x08"))
