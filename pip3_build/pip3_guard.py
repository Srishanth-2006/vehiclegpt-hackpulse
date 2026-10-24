"""Two cheap, explainable checks that sit around the router (owner's design, 2026-10-18):

1. DOMAIN GATE. A message with no vehicle word at all (not in the lexicon's domain words, nor in the vehicle vocabulary below)
   is not about this car: say so, do not wake the reader. Very short messages with no vehicle word get a clarifying question instead.
2. BATTERY CUES. "battery" alone does not decide the topic. A battery topic is confirmed only by cue words that belong to it
   (charge level / health / temperature / range-energy / 12 V). If the cues name another battery topic the topic is switched;
   if no cue (or conflicting cues) is present the driver is asked which battery question is meant.
No model is involved in either check."""
import re

# vehicle vocabulary. Stems of length <= 3 must match a whole word; longer stems match as a prefix (tire -> tires, tyres).
# Words that are common outside cars (event, update, light, window, current, power, signal, city, alert) are deliberately left out.
VEHICLE_STEMS = (
    "car", "ev", "ecu", "adas", "ota", "fan", "gps", "obd", "dtc", "psi", "kwh", "km", "mph", "kph",
    "vehicle", "batter", "charg", "range", "tire", "tyre", "wheel", "pressure", "temperat", "speed", "kilomet", "mile", "odomet",
    "brak", "acceler", "steer", "cruis", "lane", "assist", "sensor", "camera", "collision", "adaptive",
    "engine", "motor", "coolant", "cooling", "heater", "hvac", "cabin", "climate", "defrost",
    "energy", "consum", "efficien", "regen", "voltage", "volt", "amp", "cell", "pack",
    "fault", "diagnos", "warning", "dashboard", "mechanic", "servic", "mainten", "warrant", "firmware", "software",
    "trip", "journey", "commut", "driving", "driver", "highway", "motorway", "freeway", "unusual", "performance",
    "problem", "system", "odometer", "tread", "puncture", "flat", "overheat", "thermal", "idling", "idle", "distance", "travel", "soc", "drives", "logs", "readings", "error", "abnormal",
)


def has_vehicle_word(ql, lexicon):
    toks = re.findall(r"[a-z0-9]+", ql)
    if lexicon is not None and lexicon.in_domain(ql):
        return True
    for t in toks:
        for s in VEHICLE_STEMS:
            if (len(s) <= 3 and t == s) or (len(s) > 3 and t.startswith(s)):
                return True
    return False


# ---- battery cues (word stems; matched as prefixes of tokens, or as a phrase for the 12 V battery)
CUES = {
    "signal_lookup": ("percent", "level", "left", "remain", "reserve", "full", "empty", "soc", "state of charge", "% "),
    "soh": ("health", "healthy", "degrad", "capacity", "aging", "ageing", "wear", "worn", "lost", "lifespan", "life", "replace"),
    "battery_temp": ("hot", "hotter", "temperat", "temp", "overheat", "heat", "warm", "thermal", "cool"),
    "range_drop": ("drain", "range", "consum", "efficien", "faster", "farther", "further", "usage", "energy", "cold", "colder", "heater", "weather"),
    "low_voltage": ("12v", "12 v", "12-v", "12 volt", "auxiliary", "accessory", "small battery", "14v"),
}
BATTERY_FAMILY = ("signal_lookup", "soh", "battery_temp", "range_drop", "low_voltage")
BATTERY_WORD = re.compile(r"\bbatter(?:y|ies)\b|\bthe pack\b|\bcharge\b(?! (?:you|me))", re.I)


def cue_topics(ql):
    toks = re.findall(r"[a-z0-9%]+", ql)
    found = {}
    for topic, cues in CUES.items():
        n = 0
        for c in cues:
            if " " in c:
                n += c in ql
            else:
                n += any(t == c or (len(c) > 3 and t.startswith(c)) for t in toks)
        if n:
            found[topic] = n
    return found


def battery_check(topic, ql):
    """-> ("ok", topic) | ("switch", new_topic) | ("ask", options). Only applies to a battery-family topic on a battery question."""
    if topic not in BATTERY_FAMILY or not BATTERY_WORD.search(ql):
        return "ok", topic
    cues = cue_topics(ql)
    if topic in cues and cues[topic] >= max(cues.values()):
        return "ok", topic                            # the routed topic is confirmed by its own cue words
    others = {t: n for t, n in cues.items() if t != topic}
    if others:
        best = max(others.values())
        winners = [t for t, n in others.items() if n == best]
        if len(winners) == 1:
            return "switch", winners[0]
    opts = [t for t in sorted(cues, key=lambda t: -cues[t])][:3]
    for t in ("signal_lookup", "battery_temp", "soh", "range_drop"):
        if t not in opts and len(opts) < 3:
            opts.append(t)
    return "ask", opts


# ---------------------------------------------------------------- rules added 2026-10-18 (no model involved)
# NO DATA: things a driver may ask about that this car's log does not record. Medium-length list: the six concepts the lexicon
# already declares (charging, location, fuel, tire wear, brakes, cabin temperature) plus service, idling, parking sensors,
# harsh driving, warranty/money, and door/seat state. Software/OTA is NOT here: update events are in the log.
NO_DATA_RE = re.compile(
    r"\b(?:service|servicing|serviced|maintenance|inspection|warranty|insurance|resale|repair cost|"
    r"idl(?:e|ing)|"
    r"parking (?:sensor|sensors|assist|camera)|reverse camera|proximity sensor|rear sensors?|"
    r"charging (?:stop|stops|time|session|sessions|cost|speed|power|rate)|fast[- ]charg\w*|how long (?:does|did|to) (?:it )?(?:charge|take to charge)|"
    r"brake (?:pad|pads|wear|fluid|condition)|brakes?\b.{0,20}\b(?:worn|wear|condition|shape)|braking system|"
    r"(?:brak\w+|accelerat\w+|corner\w+)\b.{0,15}\b(?:hard|harder|harsh|aggressive\w*)|harsh|"
    r"tread (?:depth|left|wear)|how much tread|is the tread|tyre wear|tire wear|worn (?:tires|tyres)|wear on the (?:tires|tyres|brakes)|"
    r"cabin (?:temperature|temp|cool\w*|heat\w*|warm\w*)|inside (?:temperature|the car)|"
    r"fuel|petrol|diesel|gasoline|"
    r"gps|where (?:am i|did i park)|route i took|"
    r"(?:door|doors|window|windows|sunroof|boot|trunk|seat|seatbelt|seatbelts)\b.{0,15}\b(?:open|closed|shut|locked|fastened|status)|"
    r"(?:spend|spent|cost|bill|price|pay)\w*\b.{0,25}\bcharg\w*|charg\w*\b.{0,25}\b(?:cost|bill|price|spend|spent)\b|"
    r"which driver|who (?:was|is) (?:driving|using)|driver (?:name|id|identity)|"
    r"charging stops?)\b", re.I)
SUPPORTED_STEMS = ("batter", "pressure", "psi", "range", "fault", "code", "warning", "lane", "cruise", "coolant", "speed",
                   "efficien", "energy", "trip", "dtc", "voltage", "regen", "odomet")


def no_data_hit(ql):
    """True when the question is about something the log does not record AND names nothing the log does record."""
    if len(ql.split()) > 20:
        return False                      # long texts are descriptions, not the short questions this list is for
    m = NO_DATA_RE.search(ql)
    if not m:
        return False
    rest = (ql[:m.start()] + " " + ql[m.end():])
    toks = re.findall(r"[a-z0-9]+", rest)
    return not any(t.startswith(s) for t in toks for s in SUPPORTED_STEMS)


# NAVIGATION, SHOPS, CALLS, MEDIA: never about this car's data, even when a car word is also present.
NAV_STRONG = re.compile(
    r"\bnavigat\w*|\bdirections\b|"
    r"\b(?:plan|find|suggest|show|take|get|give|help)\w*\b.{0,30}\b(?:route|routes|way home|way to)\b|\broutes? (?:to|with|home|for)\b|"
    r"\b(?:coffee|cafe|restaurant|hotel|pharmacy|atm|mall|supermarket)\b|\b(?:petrol|gas) station\b|\bcharging station\b|"
    r"\b(?:nearest|closest)\b.{0,30}\b(?:station|place|shop|restaurant|charger|hospital)\b|"
    r"\bavoid\w*\b.{0,20}\b(?:toll|traffic|roads?|highways?)\b|"
    r"\b(?:call|phone|whatsapp)\b (?:my|me|him|her|the)\b|"
    r"\b(?:play|put on|turn up|turn down|lower|raise|skip)\b.{0,25}\b(?:songs?|music|playlist|radio|volume|podcasts?|track)\b|"
    r"\bsongs?\b|\bplaylist\b|\bpodcasts?\b|\bremind me\b", re.I)          # weather and traffic are left to the domain gate: 'hot weather affects the battery' is a car question

STAT_WORD = re.compile(r"\b(?:average|mean|highest|top|max|maximum|lowest|min|minimum|latest|current)\b", re.I)
EXPLAIN_WORD = re.compile(r"\b(?:why|cause|causes|reason|compare|explain|warning|fault|code|happened|wrong|better|worse|change[sd]?|"
                          r"ok|okay|fine|normal|healthy|good|safe|low|weak|affect|drain\w*|drop\w*)\b", re.I)
DIST_Q = re.compile(r"\b(?:how many|how much|total)\s+(?:kilometers|kilometres|km|miles|distance)\b.{0,30}\b(?:travel\w*|driv\w*|cover\w*|did i|have i)\b", re.I)


def value_rule(ql, lexicon):
    """A plain value question ('highest speed this week', 'current 12 V voltage') or a distance-driven question needs no reader."""
    if len(ql.split()) > 16:
        return None                       # value questions are short; long texts are descriptions
    if DIST_Q.search(ql) and not EXPLAIN_WORD.search(ql.replace("compared with", "")):
        return "trip_summary"
    if STAT_WORD.search(ql) and not EXPLAIN_WORD.search(ql):
        ms = [m for m in lexicon.match(ql, use_embeddings=False) if m["kind"] == "signal" and m["method"] == "exact" and m["score"] >= 0.95]
        if len({m["concept"] for m in ms}) == 1:
            return "signal_lookup"
    return None


ROAD_WORDS = ("city", "town", "urban", "highway", "motorway", "freeway", "expressway", "stop-and-go", "traffic", "cruising")
ENERGY_WORDS = ("energy", "consum", "usage", "battery", "efficien", "range")


def compare_check(topic, ql):
    """'compare ... vs ...' alone is not a city/highway question: it needs a road-type word. -> ("ok"|"switch"|"ask", value)"""
    if topic != "compare_city_hwy":
        return "ok", topic
    toks = re.findall(r"[a-z0-9-]+", ql)
    if any(t.startswith(w) for t in toks for w in ROAD_WORDS):
        return "ok", topic
    if any(t.startswith(w) for t in toks for w in ENERGY_WORDS):
        return "switch", "range_drop"
    return "ask", ["range_drop", "trip_summary", "compare_city_hwy"]
