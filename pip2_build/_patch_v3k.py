"""SLM question reader modes: off | label (old) | fallback (SLM only when the matcher is unsure) | first (SLM reads every question)."""
from pathlib import Path

p = Path(__file__).parent / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert a in s, a[:90]
    s = s.replace(a, b, 1)


rep("import datatrust\n", "import datatrust\nimport slm_parser\n")
rep('''NLU_ENABLED = os.environ.get("VEHICLE_NLU") == "1"''',
    '''NLU_MODE = os.environ.get("VEHICLE_NLU_MODE", "off")   # off | label | fallback | first (see slm_parser.py)
NLU_ENABLED = os.environ.get("VEHICLE_NLU") == "1"''')

rep('''    def ollama_stream(model, system, user, num_thread=None, num_predict=60, host="http://localhost:11434"):''',
    '''    def ollama_stream(model, system, user, num_thread=None, num_predict=60, host="http://localhost:11434", fmt=None):''')
rep('''        if num_thread:
            body["options"]["num_thread"] = num_thread
        if model.startswith("qwen3"):''', '''        if fmt:
            body["format"] = fmt          # the model server forces the output to match this JSON schema
        if num_thread:
            body["options"]["num_thread"] = num_thread
        if model.startswith("qwen3"):''')

rep('''        if not (getattr(self, "nlu_enabled", NLU_ENABLED) and getattr(self, "_nlu_model", None)):
            return
        if not self._nlu_needed(p):
            return
        w = explicit_window(ql)
        lab = self._slm_label(question)''', '''        mode = getattr(self, "nlu_mode", None) or (
            "label" if getattr(self, "nlu_enabled", NLU_ENABLED) else NLU_MODE)
        if mode == "off" or not getattr(self, "_nlu_model", None):
            return
        if mode in ("fallback", "label") and not self._nlu_needed(p):
            return
        w = explicit_window(ql)
        if mode in ("fallback", "first"):
            form = slm_parser.parse(self, question)
            p["nlu_form"] = form
            if form and slm_parser.apply(self, p, form, question, NOW, bool(w) or bool(p.get("window_explicit"))):
                if p.get("intent") not in ("unknown", None) and not p.get("window_explicit"):
                    p["window"] = (NOW - timedelta(days=DEFAULT_DAYS.get(p["intent"], 14)), NOW)
            return
        lab = self._slm_label(question)''')
p.write_text(s, encoding="utf-8")
print("0x08:", p.read_bytes().count(b"\x08"))
