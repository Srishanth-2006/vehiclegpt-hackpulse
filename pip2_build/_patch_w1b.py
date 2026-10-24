"""Wave 1, point 9 and the routing parts of points 6 and 7: everyday phrases, readiness questions, cold-weather questions,
future words that no longer refuse a vehicle check, no-data phrases for brakes and engine, notes for unsupported asks.
"""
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
    # ---- parse_query: readiness / whole-car phrases before the single-topic keywords
    ('''        out["intent"] = "adas_events"
    elif has("compare") or (has("city") and has("highway")):''',
     '''        out["intent"] = "adas_events"
    elif OVERVIEW_RE.search(ql) or _system_count(ql) >= 3:
        out["intent"] = "overview"      # "ready for the journey", "check everything", "are you alright": a whole-car check
    elif has("compare") or (has("city") and has("highway")):'''),
    # ---- parse_query: cold weather that affects the car is a range question (unless a temperature or voltage is asked)
    ('''        out["intent"] = "range_drop"
    elif has("12 volt", "12v", "12-volt", "low voltage", "auxiliary battery", "dc-dc"):''',
     '''        out["intent"] = "range_drop"
    elif (has("cold", "freezing", "frost", "snow", "winter", "chilly", "icy")
          and has("affect", "hurt", "drain", "reduc", "impact", "shorten", "how far", "performance", "range", "efficien")
          and not has("temperature", "temp", "hot", "overheat", "heat", "voltage", "12v", "12 volt")):
        out["intent"] = "range_drop"
    elif has("12 volt", "12v", "12-volt", "low voltage", "auxiliary battery", "dc-dc"):'''),
    ('''    elif has("tire", "tyre", "psi"):
        out["intent"] = "tire"''',
     '''    elif has("tire", "tyre", "psi", "air pressure"):
        out["intent"] = "tire"'''),
    # ---- helpers for the overview rules
    ('''TIER_OF = {"dtc_meaning": "easy",''',
     '''OVERVIEW_RE = re.compile(
    r"(ready|fit|good|set|prepared) for (the |a |our |this )?(long )?(trip|journey|drive|road ?trip)|good to go|"
    r"(look|go|check)(ing)? over (the |your )?(car|vehicle)|check (the |your )?(car|vehicle) over|"
    r"overall (condition|health|state)|(whole|entire) (car|vehicle)|check everything|"
    r"are you (okay|ok|alright|all right|fine|well)|how are you (doing|feeling)|(feeling|doing) (okay|ok|alright|all right|fine|well)")
SYSTEM_RES = [re.compile(p) for p in (r"batter", r"tire|tyre", r"brake", r"engine|motor", r"coolant|cooling",
                                      r"warning|light", r"fault|code", r"12 ?v|12.volt")]


def _system_count(ql):
    """How many different vehicle systems a message names ('check the battery, tires and brakes' = 3)."""
    return sum(bool(rx.search(ql)) for rx in SYSTEM_RES) if re.search(r"check|look|inspect|condition|ready|everything", ql) else 0


TIER_OF = {"dtc_meaning": "easy",'''),
    # ---- future words refuse only when they are not part of a readiness check of the vehicle
    ('''COMMAND = re.compile(r"^(please |plz |pls |hey |can you )?(open|close|turn|switch|set|start|stop|lock|unlock|call|play|"''',
     '''FUTURE_WORDS = re.compile(r"(?<!\\w)(tomorrow|next week|next month|tonight|will it)(?!\\w)")
FUTURE_OK = re.compile(r"(good to go|ready|look(?:ing)? over|check|inspect|fit for)")
COMMAND = re.compile(r"^((?:please|plz|pls|hey|also|and|then|so|ok|okay|just),?\\s+)*(?:can you |could you |would you |will you )?(open|close|turn|switch|set|start|stop|lock|unlock|call|play|"'''),
    ('''storm|tomorrow|next week|next month|tonight|going to rain|will it|navigate|directions|''',
     '''storm|going to rain|navigate|directions|'''),
    ('''        elif UNSUPPORTED.search(ql):
            p["refuse"] = "unsupported"
''', '''        elif UNSUPPORTED.search(ql):
            p["refuse"] = "unsupported"
        elif FUTURE_WORDS.search(ql) and not (FUTURE_OK.search(ql) and self.lexicon is not None and self.lexicon.in_domain(ql)):
            p["refuse"] = "unsupported"
'''),
    # ---- prototypes: general wordings (checked afterwards against the test sentences for near-copies)
    ('''INTENT_PROTOS["battery_temp"] += ["the car is overheating", "you seem to overheat often", "the motor is getting too hot"]''',
     '''INTENT_PROTOS["battery_temp"] += ["the car is overheating", "you seem to overheat often", "the motor is getting too hot"]
INTENT_PROTOS["range_drop"] += ["does winter weather make the battery drain quicker", "will freezing temperatures cut my driving distance",
                                "is the frost going to shorten how far I can drive"]
INTENT_PROTOS["overview"] += ["is the vehicle doing alright", "does the car have any problems I should know about",
                              "can I rely on the car for a long journey", "give the car a once-over before we set off",
                              "something seems off with the vehicle lately", "how is the car's condition overall"]
INTENT_PROTOS["battery_temp"] += ["the car runs hot after long drives", "the battery gets very warm when I drive a lot"]
INTENT_PROTOS["tire"] += ["one of the tyres seems soft", "how much air is in the tyres"]
INTENT_PROTOS["adas_events"] += ["lane keeping stopped working while I was driving", "the cruise assistant cancelled itself"]'''),
    # ---- notes for asks the vehicle data cannot answer
    ('''    (re.compile(r"(drive|driving) better|driving (tips|advice|coaching)|improve my driving|suggest.{0,30}driv", re.I),
     "I don't have driving-coaching advice; I can only report what the vehicle data shows."),
]''',
     '''    (re.compile(r"(drive|driving) better|driving (tips|advice|coaching)|improve my driving|suggest.{0,30}driv|"
                r"what can i improve|any mistakes|did i make|was i driving well|how was my braking", re.I),
     "I don't have driving-coaching advice; I can only report what the vehicle data shows."),
    (re.compile(r"(?is)(?=.*(?:tire|tyre))(?=.*(?:condition|damage|replace|punctur|tread|worn|wear|new tire|new one))"),
     "I only have tire pressure; I can't judge tire condition, wear, damage or a puncture."),
    (re.compile(r"(?i)\\bis it safe\\b|safe (?:to|for me to) (?:use|keep using|drive|continue|rely)|(?:ok|okay|fine) to (?:use|keep using|drive)"),
     "I can't certify that something is safe to use; I can only report what the vehicle data shows."),
    (re.compile(r"(?i)(?<!\\w)(brakes?|engine|gearbox|transmission|suspension)(?!\\w)"),
     "I don't have brake or engine data, so those are not covered."),
]'''),
])

edit(HERE / "lexicon.yaml", [
    ('''  brakes:          {label: "brake wear", phrases: ["brake pad", "brake wear", "brake fluid", "brake pads"]}''',
     '''  brakes:          {label: "brake wear", phrases: ["brake pad", "brake wear", "brake fluid", "brake pads", "brake condition",
                    "condition of the brakes", "condition of the brake", "state of the brakes", "brakes are worn", "pads are worn",
                    "pads worn", "worn pads", "worn brake", "brake discs", "brake rotors"]}
  engine:          {label: "engine or transmission", phrases: ["engine condition", "engine health", "engine oil", "oil level",
                    "oil pressure", "transmission fluid", "gearbox condition"]}'''),
])
print("patched W1b")
