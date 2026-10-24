"""Make the SLM second opinion lazy and cheap: after FAQ/refusals, never for clear out-of-scope, shorter prompt."""
from pathlib import Path

p = Path(__file__).parent / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert a in s, a[:80]
    s = s.replace(a, b, 1)


# ---- shorter labels = shorter prompt = less prefill time on a small CPU
a = s.index("NLU_LABELS = {")
b = s.index("WHYLIKE = re.compile")
s = s[:a] + '''NLU_LABELS = {
    "range_drop": "less range, more energy use, cold or heater effect",
    "overview": "overall check, summary of a period, warning light, ready for a trip",
    "battery_temp": "battery or motor overheating",
    "before_warning": "what led up to a warning",
    "adas_events": "lane keeping or cruise assist switched off",
    "tire": "tire pressure, flat tires",
    "low_voltage": "12 V system, auxiliary battery",
    "dtc_list": "fault codes",
    "soh": "battery health or ageing",
    "compare_city_hwy": "city versus highway energy",
    "drop_date": "which day efficiency dropped",
    "signal_lookup": "one sensor value: highest, average, latest",
    "out_of_scope": "music, calls, navigation, weather, settings, general knowledge",
    "vague": "too unclear",
}
NLU_SYSTEM = ("Pick the one label that best fits the driver's message about their car. Answer with the label only.\\n"
              + "\\n".join(f"{k}: {v}" for k, v in NLU_LABELS.items()))
OOS_MARGIN = -0.02   # an out-of-scope prototype clearly beats every in-scope one: refuse without asking the SLM
''' + s[b:]

# ---- refine: the application of the second opinion is its own method (still callable from refine for tests)
a = s.index('        if nlu and getattr(self, "_nlu_model", None) and self._nlu_needed(p):')
b = s.index("    def _nlu_needed(self, p):")
s = s[:a] + '''        if nlu and getattr(self, "_nlu_model", None):
            self._second_opinion(p, question)
        return p

    def _second_opinion(self, p, question):
        """Clear out-of-scope is refused locally; only a genuinely uncertain result pays for the SLM."""
        ql = normalize_q(question)
        if p.get("refuse") or p.get("status") == "no_data":
            return
        if (p["intent"] == "unknown" and self.last_top and self.last_margin <= OOS_MARGIN
                and not (self.lexicon and self.lexicon.in_domain(ql))):
            p.update(refuse="out_of_scope", status="ok", clarify=None, options=[], signal=None)
            return
        if not self._nlu_needed(p):
            return
        w = explicit_window(ql)
        lab = self._slm_label(question)
        p["nlu_label"] = lab
        if lab == "out_of_scope":
            p.update(refuse="out_of_scope", intent="unknown", status="ok", clarify=None, options=[], signal=None)
        elif lab in TOPIC_LABELS and lab != p["intent"]:
            p.update(intent=lab, intent_source="slm", intent_conf=1.0, status="ok", clarify=None, options=[],
                     signal=None, aggregate=None, refuse=None)
            p.pop("window_defaulted", None)
            if not p.get("window_explicit") and not w:
                p["window"] = (NOW - timedelta(days=DEFAULT_DAYS.get(lab, 14)), NOW)

''' + s[b:]

# ---- _core: second opinion after the cache, FAQ and clear refusals
rep('''        p = self.refine(parse_query(question), question)
        if override:''', '''        p = self.refine(parse_query(question), question, nlu=False)
        if override:''')
rep('''        if p.get("refuse"):
            nd = self.lexicon.no_data_match(normalize_q(question)) if (p["refuse"] == "unsupported" and self.lexicon) else None''',
    '''        if not override and getattr(self, "_nlu_model", None):
            before = (p["intent"], p.get("refuse"), p.get("status"))
            self._second_opinion(p, question)
            if (p["intent"], p.get("refuse"), p.get("status")) != before:   # the frame changed: refresh what depends on it
                tier = TIER_OF.get(p["intent"], "medium")
                frame = {"intent": p["intent"], "signal": p.get("signal"), "aggregate": p.get("aggregate"),
                         "window": [ts(p["window"][0]), ts(p["window"][1])], "explicit": bool(p.get("window_explicit")),
                         "status": p.get("status", "ok")}
                key0, key = key, (norm, p["window"][0].date().isoformat(), p["window"][1].date().isoformat(), self.data_version)
            res_t["nlu_label"] = p.get("nlu_label")
        if p.get("refuse"):
            nd = self.lexicon.no_data_match(normalize_q(question)) if (p["refuse"] == "unsupported" and self.lexicon) else None''')

# cache the result under the question's pre- and post-second-opinion keys
rep('''        key = (norm, p["window"][0].date().isoformat(), p["window"][1].date().isoformat(), self.data_version)
        if use_cache and key in self.cache:''', '''        key = (norm, p["window"][0].date().isoformat(), p["window"][1].date().isoformat(), self.data_version)
        key0 = None
        if use_cache and key in self.cache:''')
rep('''        if use_cache:
            self.cache[key] = r
            if len(self.cache) > 256:''', '''        if use_cache:
            self.cache[key] = r
            if key0 is not None:
                self.cache[key0] = r
            if len(self.cache) > 256:''')
p.write_text(s, encoding="utf-8")
print("0x08:", p.read_bytes().count(b"\x08"))
