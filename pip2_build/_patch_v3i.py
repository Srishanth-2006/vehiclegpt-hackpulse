"""Round 4: SLM second opinion is opt-in and agreement-gated; local out-of-scope rule always on; trip-readiness phrasing."""
from pathlib import Path

p = Path(__file__).parent / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert a in s, a[:90]
    s = s.replace(a, b, 1)


rep('''NLU_SOFT = 0.68''', '''NLU_ENABLED = os.environ.get("VEHICLE_NLU") == "1"   # off: with the shipped 1.5B model the SLM added wrong answers
NLU_SOFT = 0.68''')

# refine: always run the cheap local rule; the SLM part is gated inside
rep('''        if nlu and getattr(self, "_nlu_model", None):
            self._second_opinion(p, question)
        return p''', '''        if nlu:
            self._second_opinion(p, question)
        return p''')

rep('''        if not self._nlu_needed(p):
            return
        w = explicit_window(ql)
        lab = self._slm_label(question)
        p["nlu_label"] = lab
        if lab == "out_of_scope":''', '''        if not (getattr(self, "nlu_enabled", NLU_ENABLED) and getattr(self, "_nlu_model", None)):
            return
        if not self._nlu_needed(p):
            return
        w = explicit_window(ql)
        lab = self._slm_label(question)
        p["nlu_label"] = lab
        # agreement gate: an SLM label is used only if the embedding classifier also ranks it in its top three
        # (measured: without the gate the 1.5B model produced 6 more wrong answers on 36 questions)
        if lab not in ("out_of_scope", "vague", None) and lab not in [t[0] for t in self.last_top[:3]]:
            lab = None
        if lab == "out_of_scope":''')

rep('''        if not override and getattr(self, "_nlu_model", None):
            before = (p["intent"], p.get("refuse"), p.get("status"))''', '''        if not override:
            before = (p["intent"], p.get("refuse"), p.get("status"))''')

rep('''"a warning light came on and then went away", "why did random warning lights appear on the dashboard"],''',
    '''"a warning light came on and then went away", "why did random warning lights appear on the dashboard",
                 "is the car ready for a long trip", "can I take the car on a long road trip",
                 "check everything before we leave on a journey", "is it safe to drive a long distance"],''')
p.write_text(s, encoding="utf-8")

t = Path(__file__).parent / "tests_understanding_v3.py"
x = t.read_text(encoding="utf-8")
x = x.replace('a._slm_label = stub\na._nlu_model = "stub"', 'a._slm_label = stub\na._nlu_model = "stub"\na.nlu_enabled = True')
t.write_text(x, encoding="utf-8")
print("patched; 0x08:", p.read_bytes().count(b"\x08"))
