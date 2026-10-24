"""SLM as the question reader: free text in, a small validated request form out.

  form = parse(assistant, question)     -> {"topic","sensor","statistic","period"} or None
  apply(assistant, p, form, question)   -> fills the pipeline's existing frame `p` from the form

The model only FILLS A FORM whose every field is an enumerated value (the model server enforces a JSON schema).
It never writes SQL and never produces a number: our code turns the form into the same intent/signal/window the
keyword matcher produces, so everything downstream (database, rules, checks) is unchanged.
"""
import json
import os
import re
from datetime import timedelta

TOPICS = ["range_drop", "overview", "trip_summary", "battery_temp", "before_warning", "adas_events", "tire",
          "low_voltage", "dtc_list", "soh", "compare_city_hwy", "drop_date", "signal_lookup", "out_of_scope", "unclear"]
STATS = ["latest", "average", "highest", "lowest", "none"]
PERIODS = ["unspecified", "today", "yesterday", "last_24_hours", "last_7_days", "last_14_days", "last_30_days"]
STAT_TO_AGG = {"latest": "last", "average": "avg", "highest": "max", "lowest": "min"}

DESCRIPTIONS = {
    "range_drop": "car goes less far per charge, uses more energy, effect of cold or heater on range",
    "overview": "general check: is everything ok, warning light, ready for a trip, anything wrong",
    "trip_summary": "how my driving or week went: trips, distance driven",
    "battery_temp": "battery or motor too hot, overheating",
    "before_warning": "what happened before a specific warning or alert",
    "adas_events": "lane keeping or cruise assist switched off or not working",
    "tire": "tire pressure, flat or soft tires",
    "low_voltage": "12 V system or auxiliary battery",
    "dtc_list": "fault codes or diagnostic trouble codes",
    "soh": "battery health, ageing, lost capacity",
    "compare_city_hwy": "energy use in city versus highway",
    "drop_date": "which day the efficiency dropped",
    "signal_lookup": "wants one sensor value (highest, average, latest) of speed, temperature, voltage, odometer...",
    "out_of_scope": "not about this car's data: music, calls, navigation, weather, changing settings, general knowledge",
    "unclear": "too vague to tell",
}


SMALL_MODEL_RE = re.compile(r"(?<![\d.])0\.\d+b\b", re.I)      # e.g. qwen2.5:0.5b


def reader_allowed(model):
    """Measured on 36 colloquial and 20 independent questions: as the question reader the 0.5B scored 26/36 and 13/20
    (10 and 7 wrong answers) against 33/36 and 18/20 (3 and 2 wrong) for the 1.5B, and it defaults to 'driver assist'
    for unfamiliar wording. Models under 1B are therefore not used as the reader unless explicitly allowed."""
    if os.environ.get("VEHICLE_ALLOW_SMALL_READER") == "1":
        return True
    return not SMALL_MODEL_RE.search(model or "")


def _examples(sensors):
    sp = "speed" if "speed" in sensors else sensors[0]
    od = "odometer" if "odometer" in sensors else sensors[0]
    amb = "ambient_temperature" if "ambient_temperature" in sensors else sensors[0]
    rows = [
        ("why is my car going less distance than before", "range_drop", "none", "none", "unspecified"),
        ("is winter making the battery worse", "range_drop", "none", "none", "unspecified"),
        ("is everything ok with the car", "overview", "none", "none", "unspecified"),
        ("a light flashed on the dash last night", "overview", "none", "none", "last_24_hours"),
        ("how was my driving this week", "trip_summary", "none", "none", "last_7_days"),
        ("is the battery getting too hot", "battery_temp", "none", "none", "unspecified"),
        ("what happened before the alert came on", "before_warning", "none", "none", "unspecified"),
        ("why did lane keeping stop working", "adas_events", "none", "none", "unspecified"),
        ("check my tyre pressure", "tire", "none", "none", "unspecified"),
        ("is the 12v battery weak", "low_voltage", "none", "none", "unspecified"),
        ("show me any fault codes", "dtc_list", "none", "none", "unspecified"),
        ("how much capacity has the battery lost", "soh", "none", "none", "unspecified"),
        ("do I use more energy in town or on the highway", "compare_city_hwy", "none", "none", "unspecified"),
        ("which day did efficiency fall", "drop_date", "none", "none", "unspecified"),
        (f"highest {sp} this month", "signal_lookup", sp, "highest", "last_30_days"),
        ("what does the odometer say", "signal_lookup", od, "latest", "unspecified"),
        ("what is the temperature outside right now", "signal_lookup", amb, "latest", "today"),
        ("play me a song", "out_of_scope", "none", "none", "unspecified"),
        ("what will the weather be tomorrow", "out_of_scope", "none", "none", "unspecified"),
        ("the thing with the stuff", "unclear", "none", "none", "unspecified"),
    ]
    return rows


def schema(sensors):
    return {"type": "object",
            "properties": {"topic": {"type": "string", "enum": TOPICS},
                           "sensor": {"type": "string", "enum": list(sensors) + ["none"]},
                           "statistic": {"type": "string", "enum": STATS},
                           "period": {"type": "string", "enum": PERIODS}},
            "required": ["topic", "sensor", "statistic", "period"]}


def system_prompt(sensors):
    topics = "\n".join(f"- {t}: {DESCRIPTIONS[t]}" for t in TOPICS)
    ex = "\n".join(f"Message: {m}\n{json.dumps({'topic': t, 'sensor': s, 'statistic': st, 'period': pe})}"
                   for m, t, s, st, pe in _examples(list(sensors)))
    return ("You turn a driver's message about their car into a request form. Fill the form only; do not answer.\n"
            "Topics:\n" + topics + "\n\nExamples:\n" + ex)


def parse(assistant, question):
    """Returns the validated form dict, or None if the model is unavailable or returned something invalid."""
    model = getattr(assistant, "_nlu_model", None)
    if not model or not reader_allowed(model):
        return None
    sensors = list(assistant.lexicon.signals.keys()) if assistant.lexicon else []
    if getattr(assistant, "_form_system", None) is None:
        assistant._form_system = system_prompt(sensors)
        assistant._form_schema = schema(sensors)
    out = []
    for kind, v in assistant.ollama_stream(model, assistant._form_system, f"Message: {question}",
                                           num_thread=getattr(assistant, "_nlu_threads", None), num_predict=60,
                                           fmt=assistant._form_schema, num_ctx=2048):
        if kind == "tok":
            out.append(v)
    try:
        f = json.loads("".join(out))
    except ValueError:
        return None
    ok = (f.get("topic") in TOPICS and f.get("sensor") in sensors + ["none"] and f.get("statistic") in STATS
          and f.get("period") in PERIODS)
    return f if ok else None


def window_for(period, now):
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return {"today": (day0, now), "yesterday": (day0 - timedelta(days=1), day0),
            "last_24_hours": (now - timedelta(hours=24), now), "last_7_days": (now - timedelta(days=7), now),
            "last_14_days": (now - timedelta(days=14), now), "last_30_days": (now - timedelta(days=30), now)}.get(period)


def apply(assistant, p, form, question, now, explicit_window_found):
    """Fill the pipeline frame from the form. Returns True if the form was used."""
    topic = form["topic"]
    if topic == "unclear":
        return False
    if topic == "out_of_scope":
        p.update(refuse="out_of_scope", intent="unknown", status="ok", clarify=None, options=[], signal=None)
        return True
    lex = assistant.lexicon
    if topic == "signal_lookup":
        sensor = form["sensor"]
        if sensor == "none" or sensor not in lex.signals:
            return False
        meta = lex.signals[sensor]
        agg = STAT_TO_AGG.get(form["statistic"], "last")
        if agg not in meta["aggregates"]:
            agg = "last" if "last" in meta["aggregates"] else meta["aggregates"][0]
        p.update(intent="signal_lookup", intent_source="slm", intent_conf=1.0, status="ok", clarify=None, options=[],
                 refuse=None, aggregate=agg,
                 signal={"concept": sensor, "column": meta["column"], "unit": meta["unit"], "label": meta["label"]})
        p.pop("window_defaulted", None)
        w = window_for(form["period"], now) if not explicit_window_found else None
        if w:
            p["window"], p["window_explicit"] = w, True
        elif not p.get("window_explicit"):
            p["window"] = assistant._signal_window(agg)
            p["window_defaulted"] = True
        return True
    p.update(intent=topic, intent_source="slm", intent_conf=1.0, status="ok", clarify=None, options=[], refuse=None,
             signal=None, aggregate=None)
    p.pop("window_defaulted", None)
    w = window_for(form["period"], now) if not explicit_window_found else None
    if w:
        p["window"], p["window_explicit"] = w, True
    return True
