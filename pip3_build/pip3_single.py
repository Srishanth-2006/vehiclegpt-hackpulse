"""PIP3 'one message = one query' routing (replaces per-sentence routing, per the owner's decision 2026-10-16).
The message is routed as ONE unit. Only two things are lifted out of it first:
  - clauses we cannot do (play music, change the radio, arrival time): reported as notes, never as a reason to refuse the rest;
  - a list of several sensors (speed, charge, battery temperature ...): one request carrying every sensor found."""
import re

import vehicle_rag as vr
import pip3_guard as guard
from pip3_multi import ASK_START, NOT_SUPPORTED, MessageRouter

EXPLAIN = re.compile(r"\b(why|cause|causes|reason|compare|explain|warning|fault|code|happened|wrong|better|worse|change[sd]?|"
                     r"ok|okay|fine|normal|healthy|good|safe|low|weak|affect|drain\w*|drop\w*)\b", re.I)   # a state or cause question, not a value list
FILLER = re.compile(r"^(?:also |and |then |so |please |hey,? )+", re.I)


class SingleRouter:
    def __init__(self, router):
        self.r, self.a = router, router.a
        self.mm = MessageRouter(router)

    def is_oos(self, clause):
        ql = vr.normalize_q(clause)
        if guard.NAV_STRONG.search(ql):
            return True
        plain = vr.normalize_q(FILLER.sub("", clause.strip()))
        if NOT_SUPPORTED.search(ql) and not self.mm.has_topic(NOT_SUPPORTED.sub("", ql)):
            return True
        return bool(vr.COMMAND.match(plain)) and not self.mm.has_topic(plain)

    def sensors(self, clause):
        """Sensors a clause asks for. Exact phrase matches count. A fuzzy (embedding) match counts only when it is the single
        clear candidate in the clause: fuzzy matches alone put 'cold' next to charge level and battery health."""
        ms = [m for m in self.a.lexicon.match(vr.normalize_q(clause), use_embeddings=True) if m["kind"] == "signal"]
        exact = [m["concept"] for m in ms if m["method"] == "exact" and m["score"] >= 0.95]
        if exact:
            return exact
        fuzzy = [m for m in ms if m["score"] >= vr.SIGNAL_MIN]
        return [fuzzy[0]["concept"]] if len(fuzzy) == 1 and fuzzy[0]["score"] >= 0.90 else []

    def route_single(self, text):
        clauses = self.mm.pieces(text)
        oos = [c for c in clauses if self.is_oos(c)]
        keep = [c for c in clauses if c not in oos]
        outs = []
        if keep:
            rest = " ".join(keep)
            sens = []
            for c in keep:
                if "?" not in c and not ASK_START.match(c):
                    continue                                 # a statement or command names no value to look up
                for s in self.sensors(c):
                    if s not in sens:
                        sens.append(s)
            if len(sens) >= 2 and not EXPLAIN.search(rest):
                outs.append(dict(piece=rest, outcome="signal_lookup", via="sensors", asked=False, options=[], slm_ms=0.0, ms=0.0,
                                 sensors=sens))
            else:
                x = self.r.route(rest)
                outs.append(dict(piece=rest, outcome=x["outcome"], via=x["via"], asked=x["asked"], options=x["options"],
                                 slm_ms=x["slm_ms"], ms=x["ms"]))
        elif not oos:
            x = self.r.route(text)
            outs.append(dict(piece=text, outcome=x["outcome"], via=x["via"], asked=x["asked"], options=x["options"],
                             slm_ms=x["slm_ms"], ms=x["ms"]))
        for c in oos:                                   # each thing we cannot do is one honest note
            outs.append(dict(piece=c, outcome="out_of_scope", via="unsupported", asked=False, options=[], slm_ms=0.0, ms=0.0))
        return outs
