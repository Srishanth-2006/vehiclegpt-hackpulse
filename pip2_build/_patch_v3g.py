"""Round 2 of fixes found by the independent questions (see INDEPENDENT_first_run_results.md and the re-run)."""
from pathlib import Path

HERE = Path(__file__).parent
p = HERE / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert a in s, a[:90]
    s = s.replace(a, b, 1)


# 1 --- local out-of-scope refusal only when it is clear
rep("OOS_MARGIN = -0.02", "OOS_MARGIN = -0.10")

# 2 --- trip / driving summary: a capability two writers asked for
rep('''TIER_OF["overview"] = "hard"''', '''TIER_OF["overview"] = "hard"
TIER_OF["trip_summary"] = "medium"''')
rep('''"before_warning": 28, "overview": 28}''', '''"before_warning": 28, "overview": 28, "trip_summary": 7}''')
rep('''"dtc_list": "fault codes", "overview": "an overall vehicle check"}''',
    '''"dtc_list": "fault codes", "overview": "an overall vehicle check", "trip_summary": "your trips and driving"}''')
rep('''INTENT_PROTOS["vague"] = [''', '''INTENT_PROTOS["trip_summary"] = ["how was my driving this week", "summarise my trips", "tell me about my driving journey",
                                 "how far did I drive this week", "how many trips did I take", "how did my week of driving go",
                                 "give me a summary of my drives"]
INTENT_PROTOS["battery_temp"] += ["the car is overheating", "you seem to overheat often", "the motor is getting too hot"]
INTENT_PROTOS["vague"] = [''')
rep('''    "overview": "overall check, summary of a period, warning light, ready for a trip",''',
    '''    "overview": "overall check, is everything ok, warning light, ready for a trip",
    "trip_summary": "how my driving or week went, trips, distance driven",''')
rep('''        if intent == "compare_city_hwy":
            for name, cond in''', '''        if intent == "trip_summary":
            def trips(a, b):
                r = con.execute(
                    "SELECT COUNT(DISTINCT trip_id) n, COUNT(DISTINCT substr(ts,1,10)) days, SUM(dist_km) dist, "
                    "SUM(energy_wh) en, SUM(CASE WHEN energy_wh IS NOT NULL THEN dist_km END) edist, "
                    "AVG(speed_kmh) spd, MAX(speed_kmh) vmax FROM telemetry WHERE ts>=? AND ts<?", (ts(a), ts(b))).fetchone()
                d = dict(r)
                d["eff"] = d["en"] / d["edist"] if d.get("edist") else None
                return d
            out["trips"], out["trips_prev"] = trips(s, e), trips(bs, s)
            lg = con.execute("SELECT trip_id, SUM(dist_km) d, MIN(ts) t0 FROM telemetry WHERE ts>=? AND ts<? "
                             "GROUP BY trip_id ORDER BY d DESC LIMIT 1", (ts(s), ts(e))).fetchone()
            out["longest"] = dict(lg) if lg else None
        if intent == "compare_city_hwy":
            for name, cond in''')
rep('''        elif intent == "drop_date" and tel.get("drop"):''', '''        elif intent == "trip_summary" and (tel.get("trips") or {}).get("n"):
            t, pv = tel["trips"], tel.get("trips_prev") or {}
            facts.append(f"Between {win} you drove {t['dist'] or 0:.0f} km in {t['n']} trip(s) over {t['days']} day(s)"
                         f" (about {(t['dist'] or 0) / t['n']:.0f} km per trip); average speed {t['spd'] or 0:.0f} km/h, "
                         f"top speed {t['vmax'] or 0:.0f} km/h.")
            if t.get("eff"):
                line = f"Energy use averaged {t['eff']:.0f} Wh/km"
                if pv.get("eff"):
                    line += f" (previous period {pv['eff']:.0f} Wh/km, {'better' if t['eff'] < pv['eff'] else 'worse'})"
                facts.append(line + ".")
            lg = tel.get("longest")
            if lg and lg.get("d"):
                facts.append(f"Longest trip: {lg['d']:.0f} km on {lg['t0'][:10]}.")
        elif intent == "drop_date" and tel.get("drop"):''')
rep('''        else:
            parts.extend(facts[:2])
        return " ".join(parts)''', '''        else:
            parts.extend(facts[:4] if facts and facts[0].startswith("Between ") and "you drove" in facts[0] else facts[:2])
        return " ".join(parts)''')

# 3 --- a raw log line is supporting detail, never the whole answer
rep('''        if tier == "hard" and res.get("logs"):''', '''        if tier == "hard" and res.get("logs") and facts:''')

# 4 --- a polite refusal written by the AI although facts exist
rep('''NODATA_RE = re.compile(r"\\b(?:no (?:information|data|readings?)|not enough (?:data|information)|"''',
    '''NODATA_RE = re.compile(r"\\b(?:no (?:information|data|readings?)|not enough (?:data|information)|i'?m sorry|"
                       r"(?:do|does) not (?:contain|include|have|provide)|cannot (?:answer|provide|determine)|"''')

# 5 --- ai=False: second opinion allowed, rewrite skipped (parts of a merged answer, instant replies)
rep('''    def answer_stream(self, question, model=None, parallel=True, use_cache=True, num_thread=None,
                      style="selective", num_predict=None, override=None):''',
    '''    def answer_stream(self, question, model=None, parallel=True, use_cache=True, num_thread=None,
                      style="selective", num_predict=None, override=None, ai=None):''')
rep('''        T0 = time.perf_counter()
        self._nlu_model, self._nlu_threads = model, num_thread   # second-opinion model for uncertain questions''',
    '''        T0 = time.perf_counter()
        if ai is None:
            ai = getattr(self, "_ai_flag", True)
        self._nlu_model, self._nlu_threads = model, num_thread   # second-opinion model for uncertain questions''')
rep('''        if model and self.needs_ai(r0, style):''', '''        if model and ai and self.needs_ai(r0, style):''')
rep('''    def answer(self, question, model=None, parallel=True, use_cache=True, num_thread=None, style="selective",
               num_predict=None, override=None):''', '''    def answer(self, question, model=None, parallel=True, use_cache=True, num_thread=None, style="selective",
               num_predict=None, override=None, ai=None):''')
rep('''                                     num_thread=num_thread, style=style, num_predict=num_predict,
                                     override=override):''', '''                                     num_thread=num_thread, style=style, num_predict=num_predict,
                                     override=override, ai=ai):''')
rep('''    def converse(self, session_id, text, model=None, num_thread=None):
        """One turn of dialogue: handles replies to clarifications, follow-ups, multi-part questions."""
        sess = self.sessions.setdefault(session_id, Session())''', '''    def converse(self, session_id, text, model=None, num_thread=None, ai=True):
        """One turn of dialogue: handles replies to clarifications, follow-ups, multi-part questions.
        ai=False returns the verified answer without waiting for the AI rewrite (the fast path of a real UI)."""
        sess = self.sessions.setdefault(session_id, Session())
        self._ai_flag = ai''')

# 6 --- splitting: only real, separate asks; statements are context; 'why' parts inherit the previous topic
a = s.index("    def _split_parts(self, text):")
b = s.index("    def _known(self, text):")
s = s[:a] + '''    ASK_START = re.compile(r"^(?:(?:hey|please|so|and|also|then|ok|okay)\\s+)*(?:can you |could you |would you |do you )?"
                           r"(what|why|how|when|where|which|who|is|are|do|does|did|can|could|will|should|check|tell|show|list|"
                           r"give|find|explain|let me know|any)\\b", re.I)

    def _is_ask(self, seg):
        sg = seg.strip()
        return sg.endswith("?") or bool(self.ASK_START.match(sg)) or "tell me" in sg.lower() or self._known(sg.strip(" ?.!"))

    def _split_parts(self, text):
        """Split only into separate asks. A plain statement ('It's so cold this morning') is context, not a question."""
        t = text.strip()
        raw = [x for x in re.split(r"(?<=\\?)\\s+(?=\\S)|\\s*;\\s*|\\s+and also\\s+|\\s+as well as\\s+", t) if x and len(x.split()) >= 2]
        if len(raw) > 1:
            asks = [x for x in raw if self._is_ask(x)]
            segs = [x.strip(" ?.!") for x in (asks if len(asks) >= 1 else raw)]
            if len(segs) > 1:
                return segs[:4]
            if len(asks) == 1 and len(raw) > 1:
                return [" ".join(x.strip(" ?.!") for x in raw)]   # keep the context sentence with the one real ask
        two = re.split(r"\\s+and\\s+(?=(?:what|why|how|when|where|which|is|are|do|does|did|can|will|tell|show|list|any)\\b)", t, flags=re.I)
        if len(two) == 2 and all(len(x.split()) >= 2 for x in two) and all(self._known(x) for x in two):
            return [x.strip(" ?.!") for x in two]
        return [t]

''' + s[b:]

rep('''        for part in parts:
            r = self.answer(part, model=model, num_thread=num_thread, use_cache=False)
            first_ms += r.get("verified_ms") or r.get("total_ms") or 0.0
            path = r.get("path")''', '''        for part in parts:
            if causes and WHYLIKE.search(part) and not self._known(part):   # "why did that happen": the topic just answered
                sen = "Likely causes: " + "; ".join(causes[:3]) + "."
                if sen.lower() not in seen:
                    seen.add(sen.lower())
                    sents.append(sen)
                continue
            r = self.answer(part, model=model, num_thread=num_thread, use_cache=False, ai=False)
            first_ms += r.get("verified_ms") or r.get("total_ms") or 0.0
            path = r.get("path")''')
p.write_text(s, encoding="utf-8")

# lexicon: 'the temperature today / here' is the outside-temperature sensor
lx = HERE / "lexicon.yaml"
t = lx.read_text(encoding="utf-8")
old = '''"how hot it got outside", "temperature outside", "outside air temperature", "coldest outside"]'''
assert old in t
t = t.replace(old, '''"how hot it got outside", "temperature outside", "outside air temperature", "coldest outside",
              "temperature today", "temperature here", "temperature in this area", "temperature around here",
              "how warm is it", "how cold is it", "temperature right now"]''', 1)
lx.write_text(t, encoding="utf-8")
print("patched; 0x08:", p.read_bytes().count(b"\x08"))
