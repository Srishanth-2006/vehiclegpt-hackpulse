"""Round 3: second opinion only for unknown/clarify, sentence-level asks, no AI on overview, honest 'nothing logged'."""
from pathlib import Path

p = Path(__file__).parent / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert a in s, a[:90]
    s = s.replace(a, b, 1)


# 1 --- the SLM must not overrule a reasonably confident classifier answer
rep("NLU_SOFT = 0.80   # a classifier guess below this similarity gets a second opinion from the SLM",
    "NLU_SOFT = 0.68   # only a weak classifier guess (below this similarity) gets a second opinion from the SLM")

# 2 --- no AI rewrite on the overview: it is a list of verified facts, and the 1.5B model once wrote 'no electrical issues'
rep('''AI_INTENTS ={"range_drop", "before_warning", "overview"}''', '''AI_INTENTS = {"range_drop", "before_warning"}''')

# 3 --- a quiet window says so
rep('''            adas = [x for x in evl if x["category"] == "ADAS"]
            if adas:''', '''            if not codes and not any(f["rule_id"] in ("R_BATT_OVERTEMP", "R_LV_12V_LOW") for f in evs.get("findings", [])):
                facts.insert(0, f"No fault codes or battery/12 V warnings were logged between {win}.")
            adas = [x for x in evl if x["category"] == "ADAS"]
            if adas:''')

# 4 --- notes for things that cannot be answered from data
rep('''    (re.compile(r"(drive|driving) better|driving (tips|advice|coaching)|improve my driving|suggest.{0,30}driv", re.I),''',
    '''    (re.compile(r"how long.{0,30}(manage|last|go on|keep driving|drive on)", re.I),
     "I can't predict how long something will last; I can only report what the vehicle data shows now."),
    (re.compile(r"(drive|driving) better|driving (tips|advice|coaching)|improve my driving|suggest.{0,30}driv", re.I),''')

# 5 --- sentence-level asks
a = s.index("    def _is_ask(self, seg):")
b = s.index("    def _known(self, text):")
s = s[:a] + '''    def _is_ask(self, seg):
        """A question, an instruction to check/tell, or a sentence with its own vehicle topic. A bare statement
        ('It is cold this morning', 'I did not say it to switch off') is context and is not answered on its own."""
        sg = seg.strip()
        return (sg.endswith("?") or bool(self.ASK_START.match(sg)) or "tell me" in sg.lower()
                or parse_query(normalize_q(sg.strip(" ?.!")))["intent"] != "unknown")

    def _split_parts(self, text):
        t = text.strip()
        sents = [x.strip() for x in re.split(r"(?<=[.!?])\\s+|\\s*;\\s*|\\s+and also\\s+|\\s+as well as\\s+", t) if x and x.strip()]
        sents = [x for x in sents if len(x.split()) >= 2]
        if len(sents) > 1:
            asks = []
            for x in sents:
                if not self._is_ask(x):
                    continue
                bare = x.strip(" ?.!")
                if asks and len(bare.split()) <= 4 and parse_query(normalize_q(bare))["intent"] == "unknown":
                    asks[-1] += " " + bare            # "check the issue": belongs to the ask before it
                else:
                    asks.append(bare)
            if len(asks) >= 2:
                return asks[:4]
            if len(asks) == 1:
                return [asks[0]]
            return [t]
        two = re.split(r"\\s+and\\s+(?=(?:what|why|how|when|where|which|is|are|do|does|did|can|will|tell|show|list|any)\\b)", t, flags=re.I)
        if len(two) == 2 and all(len(x.split()) >= 2 for x in two) and all(self._known(x) for x in two):
            return [x.strip(" ?.!") for x in two]
        return [t]

''' + s[b:]
p.write_text(s, encoding="utf-8")
print("patched; 0x08:", p.read_bytes().count(b"\x08"))
