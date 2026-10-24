"""One-off patch: understanding v3 (SLM second opinion, whole-answer merge, wording, truncation, cause check)."""
from pathlib import Path

p = Path(__file__).parent / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")


def rep(a, b, count=1):
    global s
    assert a in s, a[:80]
    s = s.replace(a, b, count)


# ---------------------------------------------------------------- constants
rep('''COMMAND_REFUSAL = "I can only report on vehicle data. I can't control the car."
''', '''COMMAND_REFUSAL = "I can only report on vehicle data. I can't control the car."
OUT_OF_SCOPE = ("That's outside what I can do. I can report on this vehicle's data (range, battery, tires, driver-assist, "
                "fault codes, the 12 V system), but I can't control the car, play music, make calls or navigate.")
AI_MAX_TOKENS = int(os.environ.get("VEHICLE_AI_TOKENS", "90"))   # chosen by the cap experiment (see results)
NLU_SOFT = 0.80   # a classifier guess below this similarity gets a second opinion from the SLM
NLU_LABELS = {
    "range_drop": "the car goes less far per charge, uses more energy, battery drains faster, cold or heater effect on range",
    "overview": "overall vehicle check or summary of a period: is everything ok, ready for a trip, a warning light came on "
                "and went away, how was my week or my driving",
    "battery_temp": "battery or motor overheating, battery temperature",
    "before_warning": "what led up to a specific warning or alert",
    "adas_events": "driver assist such as lane keeping or cruise assist switched off or not working",
    "tire": "tire pressure, flat or soft tires",
    "low_voltage": "the 12 V system, auxiliary battery, low voltage",
    "dtc_list": "fault codes, diagnostic trouble codes",
    "soh": "battery health, ageing, lost capacity",
    "compare_city_hwy": "city versus highway energy use",
    "drop_date": "on which day efficiency dropped",
    "signal_lookup": "asks for one sensor number: highest, average or latest value of speed, temperature, voltage, odometer",
    "out_of_scope": "not about this vehicle's data: music, calls, navigation, weather, changing settings, general knowledge",
    "vague": "too unclear to tell what is being asked",
}
NLU_SYSTEM = ("Classify the driver's message about their car into exactly one label from the list. "
              "Reply with the label only.\\n" + "\\n".join(f"{k}: {v}" for k, v in NLU_LABELS.items()))
WHYLIKE = re.compile(r"(?<!\\w)(why|reason|cause|what do you think|how come|what happened)(?!\\w)", re.I)
ASK_NOTES = [
    (re.compile(r"(?<!\\w)(change|adjust|fix|avoid|stop it|make it)(?!\\w).{0,40}(settings?|next time|it\\b|faster|warm)", re.I),
     "I can't change settings or fix things myself; I can only report what the vehicle data shows."),
    (re.compile(r"(drive|driving) better|driving (tips|advice|coaching)|improve my driving|suggest.{0,30}driv", re.I),
     "I don't have driving-coaching advice; I can only report what the vehicle data shows."),
]
# which rules explain which topic, and how to recognise the topic of the thing being explained
RULE_TOPICS = {
    "range": ["R_RANGE_COLD", "R_RANGE_HVAC", "R_RANGE_TIRE"],
    "thermal": ["R_BATT_OVERTEMP", "R_BATT_WARM", "R_SEQ_BEFORE_WARNING"],
    "cells": ["R_CELL_IMBALANCE", "R_DTC_P0A80"],
    "v12": ["R_LV_12V_LOW", "R_DTC_P0AFA"],
    "adas": ["R_ADAS_CAMERA_OBSCURED", "R_ADAS_LANE_MARKINGS", "R_ADAS_DRIVER_OVERRIDE", "R_ADAS_SYSTEM_FAULT"],
    "soh": ["R_SOH_TREND"],
}
EFFECT_TOPIC_RE = [
    ("v12", re.compile(r"12 ?v|12-volt|12 volt|low[- ]voltage|auxiliary|system voltage", re.I)),
    ("adas", re.compile(r"lane|cruise|assist|adas|steering|disengag|switch(?:ed)? off", re.I)),
    ("thermal", re.compile(r"overheat|over-temperature|battery temperature|coolant|too hot|cooling", re.I)),
    ("cells", re.compile(r"cell|module|imbalance", re.I)),
    ("range", re.compile(r"range|energy use|efficien|distance|per km|per charge|consumption", re.I)),
    ("soh", re.compile(r"health|capacity|degrad", re.I)),
]
INTENT_TOPIC = {"range_drop": "range", "tire": "range", "adas_events": "adas", "battery_temp": "thermal",
                "before_warning": "thermal", "low_voltage": "v12", "soh": "soh"}
CAUSE_GENERIC = {"vehi", "syst", "logg", "issu", "diag", "prob", "caus", "happ", "ther", "some", "also", "user", "driv",
                 "this", "that", "like", "more", "over", "main", "ener", "tota", "valu", "time", "mins", "minu"}
''')

# ---------------------------------------------------------------- refine: SLM second opinion
rep('''    def refine(self, p, question):
        """Synonyms, bare words, dates/weekdays, semantic intent, out-of-scope and command refusal."""''',
    '''    def refine(self, p, question, nlu=True):
        """Synonyms, bare words, dates/weekdays, semantic intent, out-of-scope and command refusal.
        With nlu=True and a model available, an uncertain result gets a second opinion from the SLM."""''')
rep('''        self._stage2(p, ql, w)
        return p
''', '''        self._stage2(p, ql, w)
        if nlu and getattr(self, "_nlu_model", None) and self._nlu_needed(p):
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
        return p

    def _nlu_needed(self, p):
        """Only uncertain results pay for a second opinion: a fast, clear answer is never delayed."""
        if p.get("refuse") or p.get("status") == "no_data":
            return False
        st = p.get("status", "ok")
        if st.startswith("clarify"):
            return True
        if p["intent"] == "unknown":
            return True
        if p.get("intent_source") == "classifier" and p.get("intent_conf", 1.0) < NLU_SOFT:
            return True
        if p["intent"] == "signal_lookup" and p.get("signal_method") == "embed":
            return True
        return False

    def _slm_label(self, question):
        model = getattr(self, "_nlu_model", None)
        if not model:
            return None
        out = []
        for kind, v in self.ollama_stream(model, NLU_SYSTEM, f"Message: {question}\\nLabel:",
                                          num_thread=getattr(self, "_nlu_threads", None), num_predict=8):
            if kind == "tok":
                out.append(v)
        txt = "".join(out).lower()
        best, pos = None, 10 ** 6
        for lab in NLU_LABELS:
            i = txt.find(lab)
            if 0 <= i < pos:
                best, pos = lab, i
        return best
''')

# ---------------------------------------------------------------- stage 2: 'today/now' needs no aggregate question; remember method
rep('''            if sig:
                meta = lex.signals[sig["concept"]]
                if agg and agg in meta["aggregates"]:''', '''            if sig:
                meta = lex.signals[sig["concept"]]
                if agg is None and "last" in meta["aggregates"] and re.search(
                        r"(?<!\\w)(today|right now|at the moment|currently|this morning|this afternoon|tonight)(?!\\w)", ql):
                    agg = "last"   # "the temperature today" asks for the current value; do not ask which statistic
                if agg and agg in meta["aggregates"]:''')
rep('''            p["intent"] = "signal_lookup"
            p["signal"] = {"concept": sig["concept"],''', '''            p["intent"] = "signal_lookup"
            p["signal_method"] = sig.get("method")
            p["signal"] = {"concept": sig["concept"],''')

# ---------------------------------------------------------------- refusal wording
rep('''            msg = COMMAND_REFUSAL if p["refuse"] == "command" else ABSTAIN''',
    '''            msg = COMMAND_REFUSAL if p["refuse"] == "command" else OUT_OF_SCOPE''')

# ---------------------------------------------------------------- warning-light questions are a general check, not 12 V
rep('''"low_voltage": ["is there a problem with the 12v battery", "why did random warning lights appear on the dashboard",
                    "electrical problems and low voltage",''', '''"low_voltage": ["is there a problem with the 12v battery",
                    "electrical problems and low voltage",''')
rep('''"vehicle health check", "anything unusual happened"],''', '''"vehicle health check", "anything unusual happened",
                 "a warning light came on and then went away", "why did random warning lights appear on the dashboard",
                 "is the car ready for a long trip", "how was my week of driving"],''')

# ---------------------------------------------------------------- causal check + truncation inside completeness/stream
rep('''    @staticmethod
    def repair(ai_text, verified, issues):''', '''    @staticmethod
    def trim_to_sentence(text):
        """A reply that stopped at the token cap is cut back to its last complete sentence.
        Returns (text, truncated_without_any_sentence)."""
        t = text.rstrip()
        if not t or re.search(r"[.!?][\\"')\\]]*$", t):
            return t, False
        ends = list(re.finditer(r"[.!?](?=\\s|$)", t))
        if ends and ends[-1].end() >= 25:
            return t[:ends[-1].end()], False
        return t, True

    @staticmethod
    def _topic_vocab(topic, rule_by_id):
        words = set()
        for rid in RULE_TOPICS.get(topic, []):
            texts = list((rule_by_id.get(rid) or {}).get("causes", [])) + CAUSE_TERMS.get(rid, [])
            for t in texts:
                words |= {w[:4] for w in tokenize(t) if len(w) > 3 and w not in STOP}
        return words - CAUSE_GENERIC

    @staticmethod
    def causal_problems(ai_text, intent, rule_by_id):
        """A sentence of the form 'X because Y' must be explained by a cause the rulebook lists for the topic of X.
        The word-overlap guard cannot see this: 'battery' and 'voltage' appear in the facts, but not as causes of X."""
        bad = []
        for m in CAUSE_RE.finditer(ai_text):
            start = max(ai_text.rfind(".", 0, m.start()), ai_text.rfind("\\n", 0, m.start())) + 1
            effect = ai_text[start:m.start()].lower()
            clause = re.split(r"[.;\\n]", ai_text[m.end():])[0].lower()
            stems = {w[:4] for w in tokenize(clause) if len(w) > 3 and w not in STOP} - CAUSE_GENERIC
            topic = next((t for t, rx in EFFECT_TOPIC_RE if rx.search(effect)), None) or INTENT_TOPIC.get(intent)
            if not stems or topic is None:
                continue
            vocab = Assistant._topic_vocab(topic, rule_by_id)
            if len(stems & vocab) / len(stems) < 0.5:
                bad.append(f"cause:{topic}:" + " ".join(sorted(stems - vocab))[:40])
        return bad

    @staticmethod
    def repair(ai_text, verified, issues):''')
rep('''    def completeness(ai_text, verified, triggered, facts=None, question=""):''',
    '''    def completeness(ai_text, verified, triggered, facts=None, question="", intent=None, rule_by_id=None):''')
rep('''        if NODATA_RE.search(ai_text) and not NODATA_RE.search(verified) and facts:
            bad.append("nodata")
        return bad''', '''        if NODATA_RE.search(ai_text) and not NODATA_RE.search(verified) and facts:
            bad.append("nodata")
        if rule_by_id:
            bad += Assistant.causal_problems(ai_text, intent, rule_by_id)
        return bad''')

rep('''        T0 = time.perf_counter()
        r0 = self._core(question, parallel=parallel, use_cache=use_cache and override is None, override=override)''',
    '''        T0 = time.perf_counter()
        self._nlu_model, self._nlu_threads = model, num_thread   # second-opinion model for uncertain questions
        r0 = self._core(question, parallel=parallel, use_cache=use_cache and override is None, override=override)''')
rep('''                npred = num_predict or 60''', '''                npred = num_predict or AI_MAX_TOKENS''')
rep('''            text = "".join(buf).strip()
            bad = self.guard(text, user_p, question)
            incomplete = [] if bad else self.completeness(text, r0["answer"], r0.get("triggered"), r0.get("facts"), question)
            hard = [x for x in incomplete if x.startswith(("code:", "nodata"))]''', '''            text = "".join(buf).strip()
            hit_cap = (stats.get("gen_tokens") or 0) >= npred - 1
            no_sentence = False
            if hit_cap:
                text, no_sentence = self.trim_to_sentence(text)
            bad = self.guard(text, user_p, question)
            incomplete = [] if bad else self.completeness(text, r0["answer"], r0.get("triggered"), r0.get("facts"),
                                                          question, r0.get("intent"), self.rule_by_id)
            if no_sentence:
                incomplete = incomplete + ["truncated"]
            hard = [x for x in incomplete if x.startswith(("code:", "nodata", "cause:", "truncated"))]''')

# ---------------------------------------------------------------- whole-answer merge
a = s.index("    def _multi(self, sess, parts, model, num_thread):")
b = s.index("    def _known(self, text):")
new_multi = '''    def _multi(self, sess, parts, model, num_thread):
        """One answer for a question that asks several things: the answered parts are merged into a single text
        (duplicates removed); parts that cannot be answered are summarised in one closing sentence."""
        sents, seen, notes, unanswered, clar = [], set(), [], [], []
        causes, first_ms, oos = [], 0.0, False
        for part in parts:
            r = self.answer(part, model=model, num_thread=num_thread, use_cache=False)
            first_ms += r.get("verified_ms") or r.get("total_ms") or 0.0
            path = r.get("path")
            if path in ("template", "slm", "cache", "faq"):
                self._remember(sess, r, part)
                causes = r.get("causes") or causes
                for sen in re.split(r"(?<=[.!?])\\s+", r["answer"]):
                    key = re.sub(r"\\W+", " ", sen.lower()).strip()
                    if key and key not in seen:
                        seen.add(key)
                        sents.append(sen)
            elif path == "refuse":
                oos = True
            elif path == "no_data":
                notes.append(r["answer"])
            elif path == "clarify":
                clar.append((part, r))
            elif WHYLIKE.search(part) and causes:
                sen = "Likely causes: " + "; ".join(causes[:3]) + "."
                if sen.lower() not in seen:
                    seen.add(sen.lower())
                    sents.append(sen)
            elif len(part.split()) >= 6:
                unanswered.append(part)
        if not sents:
            if clar:
                part, r = clar[0]
                sess.clarifications += 1
                sess.pending = {"question": part, "clarify": r["clarify"], "frame": r.get("frame")}
                return self._wrap(r)
            msg = OUT_OF_SCOPE if oos else (notes[0] if notes else ABSTAIN)
            return {"answer": msg, "status": "refuse" if oos else "abstain", "needs_reply": False, "options": [],
                    "intent": "unknown", "path": "refuse" if oos else "abstain", "frame": None,
                    "result": {"parts": parts}, "first_answer_ms": first_ms}
        if oos:
            notes.append("I can't control the car, play music, make calls or navigate; I can only report on this "
                         "vehicle's data.")
        if unanswered:
            notes.append("I couldn't answer: " + "; ".join(f"\\u201c{u.strip(' ?.!')[:70]}\\u201d" for u in unanswered) + ".")
        for ql_, r_ in clar:
            notes.append(f"I wasn't sure what you meant by \\u201c{ql_.strip(' ?.!')[:60]}\\u201d.")
        text = " ".join(sents + notes)
        return {"answer": text, "status": "ok", "needs_reply": False, "options": [], "intent": "multi",
                "path": "multi", "frame": None, "result": {"parts": parts}, "first_answer_ms": first_ms}

    def _split_parts(self, text):
        """Split only when at least two pieces are real, separate asks; otherwise the whole text is one question."""
        t = text.strip()
        segs = re.split(r"(?<=\\?)\\s+(?=\\S)|\\s*;\\s*|\\s+and also\\s+|\\s+as well as\\s+", t)
        segs = [x.strip(" ?.!") for x in segs if x and len(x.split()) >= 2]
        if len(segs) > 1:
            return segs[:4]
        two = re.split(r"\\s+and\\s+", t)
        if len(two) == 2 and all(len(x.split()) >= 2 for x in two) and all(self._known(x) for x in two):
            return [x.strip(" ?.!") for x in two]
        return [t]

'''
s = s[:a] + new_multi + s[b:]
rep('''        p = self.refine(parse_query(text), text)
        return p["intent"] != "unknown" and p.get("status", "ok") == "ok" and not p.get("refuse")''',
    '''        p = self.refine(parse_query(text), text, nlu=False)
        return p["intent"] != "unknown" and p.get("status", "ok") == "ok" and not p.get("refuse")''')

# ---------------------------------------------------------------- single answers: note what cannot be done
rep('''        sess.clarifications = 0
        self._remember(sess, r, text)
        return self._wrap(r)

    def _multi''', '''        sess.clarifications = 0
        self._remember(sess, r, text)
        out = self._wrap(r)
        if r.get("path") in ("template", "slm", "cache"):
            extra = [msg for rx, msg in ASK_NOTES if rx.search(text)]
            if extra:
                out["answer"] = out["answer"].rstrip() + " " + " ".join(extra)
        return out

    def _multi''')
rep('''        return {"answer": r["answer"], "status": status, "needs_reply": status == "clarify",
                "options": r.get("options", []), "intent": r.get("intent"), "path": path,
                "frame": r.get("frame"), "result": r}''', '''        return {"answer": r["answer"], "status": status, "needs_reply": status == "clarify",
                "options": r.get("options", []), "intent": r.get("intent"), "path": path,
                "frame": r.get("frame"), "result": r,
                "first_answer_ms": r.get("verified_ms", r.get("total_ms"))}''')

p.write_text(s, encoding="utf-8")
print("patched; 0x08 bytes:", p.read_bytes().count(b"\x08"))
