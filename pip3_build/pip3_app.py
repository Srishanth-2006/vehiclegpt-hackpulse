"""PIP3 end to end: one message in, the answer text out.
 front end (domain gate, rules, views, fine-tuned reader, cue checks)  ->  topic(s) / no data / not about the car / clarify
 -> PIP2's verified answer for the topic (override of the intent)      ->  presentation layer (Yes/No first, plain wording, time note)
Until now PIP3 was only tested on the topic it picked; this class produces what the driver would actually read."""
import re

import pip3
import pip3_answer as pa
import vehicle_rag as vr
from pip3_single import SingleRouter

ANSWERABLE = {"range_drop", "overview", "trip_summary", "battery_temp", "before_warning", "adas_events", "tire", "low_voltage",
              "dtc_list", "dtc_meaning", "soh", "compare_city_hwy", "drop_date", "signal_lookup"}
STAT_WORD = {"current": "latest", "latest": "latest", "average": "average", "mean": "average", "highest": "highest", "top": "highest",
             "max": "highest", "maximum": "highest", "lowest": "lowest", "min": "lowest", "minimum": "lowest"}
TIME = re.compile(r"(today|yesterday|this week|last week|this month|last month|past \d+ days|last \d+ days|this morning|last night)", re.I)
STAT = re.compile(r"\b(average|mean|highest|top|max|maximum|lowest|min|minimum|latest|current)\b", re.I)
PLAIN = {"range_drop": "range and energy use", "overview": "a general check", "trip_summary": "my trips", "battery_temp": "battery temperature",
         "before_warning": "what happened before a warning", "adas_events": "driver-assist events", "tire": "tire pressure",
         "low_voltage": "the 12 V battery", "dtc_list": "fault codes", "dtc_meaning": "what a fault code means", "soh": "battery health",
         "compare_city_hwy": "city versus highway", "drop_date": "the day efficiency dropped", "signal_lookup": "battery charge level or another reading",
         "no_data": "I don't have that data", "out_of_scope": "not about the car"}
NOT_ANSWER = ("I don't have enough data", "outside what I can do", "do you want", "which one")


class PIP3:
    def __init__(self, assistant, router):
        self.a, self.r = assistant, router
        self.single = SingleRouter(router)

    def _topic(self, q, topic):
        r = self.a.answer(q, model=None, ai=False, override={"intent": topic}, use_cache=False)
        self.a._nlu_model, self.a._nlu_threads = self.r.mentor, 2        # PIP2's answer() clears the reader; put it back
        return pa.present(q, r), not any(x in r["answer"] for x in NOT_ANSWER)

    def _plain(self, q):
        r = self.a.answer(q, model=None, ai=False, use_cache=False)
        self.a._nlu_model, self.a._nlu_threads = self.r.mentor, 2
        return pa.present(q, r), not any(x in r["answer"] for x in NOT_ANSWER)

    def _readings(self, piece, sensors):
        """One clear request per sensor, in the words PIP2 understands (latest / average / highest / lowest + the sensor's name + the
        time phrase). PIP2 asks 'which statistic?' for a bare 'current ...', so 'current' becomes 'latest'."""
        m = STAT.search(piece)
        stat = STAT_WORD.get(m.group(1).lower(), "latest") if m else "latest"
        t = TIME.search(piece)
        when = " " + t.group(1) if t else ""
        return [self._plain(f"{stat} {self.a.lexicon.signals[x]['label']}{when}") for x in sensors]

    def _value(self, piece):
        sensors = self.single.sensors(piece)
        return self._readings(piece, sensors) if sensors else [self._plain(piece)]

    def ask(self, text):
        outs = self.single.route_single(text)
        answers, notes, routes, delivered = [], [], [], []
        for o in outs:
            k, piece = o["outcome"], o["piece"]
            routes.append(k)
            if o.get("sensors"):
                for t, ok in self._readings(piece, o["sensors"]):
                    answers.append(t)
                    delivered.append(ok)
            elif k == "signal_lookup":
                for t, ok in self._value(piece):
                    answers.append(t)
                    delivered.append(ok)
            elif k in ANSWERABLE:
                t, ok = self._topic(piece, k)
                answers.append(t)
                delivered.append(ok)
            elif k == "no_data":
                nd = self.a.lexicon.no_data_match(vr.normalize_q(piece))
                answers.append(f"I don't have {nd} data in the stored vehicle logs." if nd else "I don't have that data in the stored vehicle logs.")
            elif k == "out_of_scope":
                notes.append(piece)
            else:
                opts = [PLAIN.get(x, x) for x in o.get("options", [])[:5]]
                answers.append("Do you mean: " + ", ".join(opts) + ", or something else?" if opts else "Can you say a bit more about what you want to know?")
        if notes and all(x in ("unclear", "out_of_scope") for x in routes) and not any(o.get("options") for o in outs):
            answers = []                      # only a context sentence plus a request we cannot do: the refusal alone is the answer
        if notes:
            answers.append(vr.OUT_OF_SCOPE if not answers else "I can't help with the rest of that (it isn't about this car's data).")
        return {"answer": " ".join(answers), "routes": routes, "delivered": delivered, "slm_ms": sum(o.get("slm_ms", 0.0) for o in outs)}
