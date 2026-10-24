"""PIP3 front end (design 1): domain gate -> strict recipe cache -> independent views -> SLM mentor -> multiple-choice.
The part after retrieval is PIP2 unchanged. This module only decides WHAT the question is (the recipe topic).

  r = Router3(assistant, mentor="gemma3:1b", cache=RecipeCache(...)).route("question")
  r -> {"outcome", "via", "asked", "options", "slm_ms", "ms"}
Nothing here writes numbers or answers; the mentor only fills the same fixed form PIP2's reader uses.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
P2 = _HERE if (_HERE / "vehicle_rag.py").exists() else _HERE.parent / "pip2_build"      # flat Raspberry Pi bundle, or the PC layout
sys.path.insert(0, str(P2))
os.chdir(P2)
import slm_parser  # noqa: E402
import pip3_guard as guard  # noqa: E402
import vehicle_rag as vr  # noqa: E402
from wave_eval import outcome  # noqa: E402

TOPICS = [t for t in slm_parser.TOPICS if t not in ("out_of_scope", "unclear")]
ENTERTAIN = re.compile(r"(?<!\w)(jokes?|riddles?|poems?|songs?|sing|stor(?:y|ies)|funny|movies?|trivia|horoscope)(?!\w)", re.I)
CODE_RE = re.compile(r"\b[pcbu][0-9a-f]{4}\b", re.I)
NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
DAYWORDS = re.compile(r"\b(today|yesterday|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday|week|month|day|days|hours?)\b", re.I)
QTYPE = [("why", re.compile(r"\b(why|how come|reason|cause)\b", re.I)),
         ("count", re.compile(r"\bhow (many|often)\b", re.I)),
         ("compare", re.compile(r"\b(compare|versus|vs|than|or)\b", re.I)),
         ("meaning", re.compile(r"\b(what does|what is|mean)\b", re.I))]
HIT_SIM, HIT_GAP = 0.90, 0.05          # fixed in advance; not tuned on any question set


def qtype(ql):
    return next((n for n, rx in QTYPE if rx.search(ql)), "plain")


def details(ql):
    return {m.lower() for m in CODE_RE.findall(ql)} | set(NUM_RE.findall(ql)) | {m.lower() for m in DAYWORDS.findall(ql)}


class RecipeCache:
    """Stores recipes (topic labels for a question), never answers. A hit needs: very close meaning, a clear gap to the nearest
    entry with a different topic, the same details (codes, numbers, day words) and the same kind of question."""
    def __init__(self, embed):
        self.embed, self.e = embed, []

    def add(self, q, intent, state="confirmed"):
        ql = vr.normalize_q(q)
        self.e.append(dict(vec=self.embed(ql), intent=intent, det=details(ql), qt=qtype(ql), state=state, ql=ql))

    def lookup(self, ql, qvec=None):
        if not self.e:
            return None
        qvec = self.embed(ql) if qvec is None else qvec
        sims = np.array([float(x["vec"] @ qvec) for x in self.e])
        i = int(sims.argmax())
        best = self.e[i]
        if sims[i] < HIT_SIM:
            return None
        other = [s for s, x in zip(sims, self.e) if x["intent"] != best["intent"]]
        if other and max(other) > sims[i] - HIT_GAP:
            return None
        if details(ql) - best["det"] or qtype(ql) != best["qt"]:
            return None
        return best["intent"]


SHORT_SYSTEM = "Fill the car request form for the driver's message."


def schema_v2(sensors):
    """The form schema of PIP2's reader plus the new 'no_data' topic (things the car does not record)."""
    sc = slm_parser.schema(sensors)
    sc["properties"]["topic"] = {"type": "string", "enum": list(slm_parser.TOPICS) + ["no_data"]}
    return sc


def parse_form(a, question):
    """Same call as slm_parser.parse, but the topic may also be 'no_data' (fine-tuned v2 readers)."""
    model = getattr(a, "_nlu_model", None)
    if not model:
        return None
    out = []
    for kind, v in a.ollama_stream(model, a._form_system, f"Message: {question}", num_thread=getattr(a, "_nlu_threads", None),
                                   num_predict=60, fmt=a._form_schema, num_ctx=2048):
        if kind == "tok":
            out.append(v)
    try:
        f = json.loads("".join(out))
    except ValueError:
        return None
    sensors = list(a.lexicon.signals.keys()) + ["none"]
    ok = (f.get("topic") in list(slm_parser.TOPICS) + ["no_data"] and f.get("sensor") in sensors
          and f.get("statistic") in slm_parser.STATS and f.get("period") in slm_parser.PERIODS)
    return f if ok else None


def use_v2(a, router):
    """Switch a router to the v2 reader: short prompt, schema with no_data, parse_form."""
    a._form_system, a._form_schema = SHORT_SYSTEM, schema_v2(list(a.lexicon.signals.keys()))
    router.allow_no_data = True


class ClfHead:
    """Numpy-only softmax head on the sentence embedding (trained by train_clf.py)."""
    def __init__(self, path, embed):
        z = np.load(path)
        self.W, self.b, self.classes = z["W"], z["b"], [str(c) for c in z["classes"]]
        self.T1, self.T2, self.embed = float(z["T1"]), float(z["T2"]), embed

    def probs(self, text):
        lg = self.W @ self.embed(text) + self.b
        e = np.exp(lg - lg.max())
        return e / e.sum()


class Router3:
    def __init__(self, a, mentor=None, cache=None, head=None, trust=False):
        self.a, self.mentor, self._ev = a, mentor, {}
        self.allow_no_data = False
        self.use_gate = False                # domain gate (no vehicle word -> not about this car)
        self.use_rules = False               # no-data list, navigation/shop rule, plain value questions
        self.use_cues = False                # battery topics must be confirmed by cue words
        self.trust = trust                   # accept the reader's topic without another view agreeing (exploratory)
        self.head = ClfHead(head, self.embed) if head else None
        self.cache = cache if cache is not None else RecipeCache(self.embed)
        a._nlu_model, a._nlu_threads, a._form_system = mentor, 2, None
        self.desc = {t: self.embed(slm_parser.DESCRIPTIONS[t]) for t in TOPICS}

    def embed(self, text):
        v = self._ev.get(text)
        if v is None:
            v = self.a.embedder.encode([text], normalize_embeddings=True, show_progress_bar=False)[0].astype("float32")
            self._ev[text] = v
        return v

    def roundtrip_ok(self, topic, qvec):
        """The recipe, put back into words, must be among the 3 topic descriptions closest to the question."""
        ranked = sorted(self.desc, key=lambda t: -float(self.desc[t] @ qvec))[:3]
        return topic in ranked

    def route(self, q):
        a, t0 = self.a, time.perf_counter()
        ql = vr.normalize_q(q)
        qvec = self.embed(ql)
        p = a.refine(vr.parse_query(q), q, nlu=False)
        base = outcome(p)
        res = dict(pip2=base, asked=False, options=[], slm_ms=0.0, via="")

        def done(o, via, **kw):
            if self.use_cues and via in ("views", "mentor") and o == "compare_city_hwy":
                act, val = guard.compare_check(o, ql)
                if act == "switch":
                    o, via = val, via + "+cue"
                elif act == "ask":
                    o, via, kw = "unclear", "ask+cue", dict(asked=True, options=val, something_else=True)
            if self.use_cues and via in ("views", "mentor") and o in guard.BATTERY_FAMILY:
                act, val = guard.battery_check(o, ql)
                if act == "switch":
                    o, via = val, via + "+cue"
                elif act == "ask":
                    o, via, kw = "unclear", "ask+cue", dict(asked=True, options=val, something_else=True)
            res.update(outcome=o, via=via, ms=(time.perf_counter() - t0) * 1000, **kw)
            return res

        soft = p.get("refuse") == "unsupported" and a.lexicon.in_domain(ql)   # "tomorrow", "warm up" next to a car topic
        if (p.get("refuse") and not soft) or p.get("status") == "no_data":
            return done(base, "gate")                                   # PIP2's refusals and honest no-data stay
        if soft:
            p["refuse"] = None
        if self.use_gate and not guard.has_vehicle_word(ql, a.lexicon):
            if len(ql.split()) <= 3:
                return done("unclear", "ask", asked=True, options=[])
            return done("out_of_scope", "domain-gate")           # no vehicle word at all: not about this car, no reader call
        if self.use_rules:
            if guard.NAV_STRONG.search(ql):
                return done("out_of_scope", "nav-rule")
            if guard.no_data_hit(ql):
                return done("no_data", "no-data-rule")
            vr_ = guard.value_rule(ql, a.lexicon)
            if vr_:
                return done(vr_, "value-rule")
        cls, conf = a.classify_intent(ql)
        margin, top3 = a.last_margin, [n for n, _ in a.last_top]
        old_top3 = list(top3)
        pr = hc = None
        head_ok = False
        if self.head:                                                   # trained head replaces the prototype classifier
            pr, hc = self.head.probs(q), self.head.classes
            order = np.argsort(-pr)
            cls, conf, lead = hc[order[0]], float(pr[order[0]]), float(pr[order[0]] - pr[order[1]])
            head_ok = conf >= self.head.T1 and lead >= self.head.T2
            top3 = [hc[i] for i in order if hc[i] != "unclear"][:3]
            if head_ok and cls == "out_of_scope" and p["intent"] == "unknown":
                return done("out_of_scope", "gate")
        if p["intent"] == "unknown" and (ENTERTAIN.search(ql) or (margin < 0 and not a.lexicon.in_domain(ql))):
            return done("out_of_scope", "gate")                         # domain gate: never wakes the cache or the SLM
        if p.get("status", "ok").startswith("clarify") and p["intent"] != "unknown":
            return done("unclear", "slot-ask", asked=True)              # PIP2's own question about a missing detail
        R = p["intent"] if p.get("intent_source") == "keyword" and p["intent"] != "unknown" else None
        if self.head:
            C = cls if head_ok and cls not in ("unclear", "out_of_scope") else None
        else:
            C = cls if (conf >= vr.CLASSIFY_MIN and margin >= vr.MARGIN_MIN and cls not in ("vague", "unknown")) else None
        K = self.cache.lookup(ql, qvec)
        votes = [v for v in (R, C, K) if v]
        res["votes"] = {"rules": R, "classifier": C, "cache": K}
        topic = None
        if votes and len(set(votes)) == 1:
            t = votes[0]
            if len(votes) >= 2 and self.roundtrip_ok(t, qvec):
                topic = t
            elif (len(votes) == 1 and R and not C and not K and self.roundtrip_ok(R, qvec)
                  and (pr is None or R not in hc or pr[list(hc).index(R)] >= 0.15)):   # one keyword must not outvote the whole sentence
                topic = R                                              # keyword alone, nobody contradicts, round trip fine
            elif len(votes) == 1 and C and conf >= vr.SOFT_ACCEPT and self.roundtrip_ok(C, qvec):
                topic = C
        if topic:
            return done(topic, "views")
        # unsure: the mentor fills the form; an answer is used only if it agrees with another view
        t = None
        if self.mentor:
            t1 = time.perf_counter()
            form = parse_form(a, q) if self.allow_no_data else slm_parser.parse(a, q)
            res["slm_ms"] = (time.perf_counter() - t1) * 1000
            t = form["topic"] if form else None
            res["mentor_topic"] = t
        if t == "no_data" and not votes:
            return done("no_data", "mentor")                            # nothing else names a car topic: honest 'I do not have that data'
        if t in TOPICS and (self.trust or t in votes or t in top3):
            return done(t, "mentor")
        if t == "out_of_scope" and (not a.lexicon.in_domain(ql) or margin < 0.10):
            return done("out_of_scope", "mentor")
        # multiple-choice options: one candidate from each independent source, so one weak ranker cannot fill all three
        sig = any(m["kind"] == "signal" and m["score"] >= vr.SIGNAL_MIN for m in a.lexicon.match(ql, use_embeddings=False))
        cand = [p["intent"], old_top3[0] if old_top3 else None, top3[0] if (self.head and top3) else None,
                t if t in TOPICS else None, "signal_lookup" if sig else None,
                old_top3[1] if len(old_top3) > 1 else None, top3[1] if (self.head and len(top3) > 1) else None] + votes + top3
        opts = []
        for x in cand:
            if x in TOPICS and x not in opts:
                opts.append(x)
        return done("unclear", "ask", asked=True, options=opts[:3] + (["no_data", "out_of_scope"] if self.use_rules else []), something_else=True)
