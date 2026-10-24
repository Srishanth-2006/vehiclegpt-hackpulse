"""PIP3 multi-part messages and follow-ups (added after the first PIP3 test showed whole-message refusals)."""
import re

import vehicle_rag as vr
from pip3 import CODE_RE

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
CLAUSE_SPLIT = re.compile(
    r",\s*(?:and\s+|or\s+|also\s+|then\s+)?(?=(?:what|how|when|where|which|why|who|is|are|was|can|could|will|should|does|do|did)\b)"
    r"|,\s*(?:and\s+|or\s+)?(?=(?:play|call|navigate|find|pick|send|open|turn|set|change|switch|text|put)\b)"
    r"|\s+and\s+(?=(?:tell|let|how|what|why|when|where|is|are|give|find|check|figure|identify|pick|call|play)\b)"
    r"|,\s*or\s+(?=\w)|;\s*", re.I)
ASK_START = re.compile(r"^(?:also |and |then |so |ok |okay |hey,? )*(?:what|why|how|when|where|which|who|is|are|was|were|do|does|did|can|could|"
                       r"will|would|should|has|have|check|tell|give|find|compare|show|let me|explain|figure|identify|pick|play|call|"
                       r"navigate|list|summar)", re.I)
NOT_SUPPORTED = re.compile(
    r"(?<!\w)(play|call|navigate|playlist|music|songs?|restaurants?|directions|petrol station|gas station)(?!\w)"
    r"|how (?:long|much time) .*(?:reach|get to|get home|arrive|take)|(?<!\w)(?:arrival time|eta|when will i arrive)(?!\w)", re.I)
ADDENDUM = re.compile(r"^(?:and |also |then )?(?:tell|let me know|explain|figure|identify|find out|give me|show me|please)", re.I)
FOLLOW = re.compile(r"^(?:and |also |so )?(?:what about|how about|and|why|when|then)\b|^(?:why|when was|and the|the)\b", re.I)


class MessageRouter:
    """Splits a message into sentences/clauses, routes every question piece on its own and keeps what the driver said before
    as context. A piece we cannot do becomes a note; it never cancels the pieces we can answer."""
    def __init__(self, router):
        self.r, self.a = router, router.a

    def has_topic(self, piece):
        ql = vr.normalize_q(piece)
        return self.a.lexicon.in_domain(ql) or vr.parse_query(piece)["intent"] != "unknown"

    def pieces(self, text):
        out = []
        for s in SENT_SPLIT.split(text.strip()):
            for c in CLAUSE_SPLIT.split(s):
                c = c.strip(" ,")
                if c:
                    out.append(c)
        return out

    def segments(self, text):
        asks, ctx, used = [], [], False
        for pc in self.pieces(text):
            ql = vr.normalize_q(pc)
            ask = "?" in pc or bool(ASK_START.match(pc))
            if NOT_SUPPORTED.search(ql) and not self.has_topic(NOT_SUPPORTED.sub("", ql)):
                asks.append(("oos", pc, pc))
            elif not ask:
                ctx.append(pc)                                   # a statement: context for the question that follows
            elif asks and asks[-1][0] == "ask" and not self.has_topic(pc):
                if ADDENDUM.match(pc):                           # "and tell me what's causing it": part of the ask before
                    asks[-1] = ("ask", asks[-1][1] + " " + pc, asks[-1][-1])
                else:                                            # a new question about the same thing: keep the topic words
                    asks.append(("ask", asks[-1][1] + " " + pc, pc))
            elif not self.has_topic(pc) and ctx and not used:
                asks.append(("ask", " ".join(ctx[-2:]) + " " + pc, pc))
                used = True
            else:
                asks.append(("ask", pc, pc))
        if not asks and ctx:
            asks.append(("ask", " ".join(ctx), " ".join(ctx)))
        elif ctx and not used and asks and asks[0][0] == "ask" and not self.has_topic(asks[0][1]):
            asks[0] = ("ask", " ".join(ctx[:2]) + " " + asks[0][1], asks[0][-1])
        return asks

    def route_message(self, text):
        outs = []
        for kind, pc, own in self.segments(text):
            if kind == "oos":
                outs.append(dict(piece=pc, outcome="out_of_scope", via="unsupported", asked=False, options=[], slm_ms=0.0, ms=0.0))
                continue
            x = self.r.route(pc)                             # the piece with the sentence around it as context
            outs.append(dict(piece=pc, outcome=x["outcome"], via=x["via"], asked=x["asked"], options=x["options"],
                             slm_ms=x["slm_ms"], ms=x["ms"]))
        return outs


class Dialogue:
    """Follow-ups: a short turn without its own topic keeps the last topic ('and last week?', 'why?', 'and P0AFA?')."""
    def __init__(self, mr):
        self.mr, self.prev = mr, None

    def turn(self, text):
        ql = vr.normalize_q(text)
        short = len(ql.split()) <= 7
        if self.prev and short and FOLLOW.match(text.strip()) and not self.mr.has_topic(text):
            return self.prev, "followup"
        if self.prev == "dtc_meaning" and CODE_RE.search(ql) and short:
            return self.prev, "followup"
        outs = self.mr.route_message(text)
        top = next((o["outcome"] for o in outs if o["outcome"] not in ("unclear", "out_of_scope", "no_data")), outs[0]["outcome"])
        if top not in ("unclear", "out_of_scope"):
            self.prev = top
        return top, outs[0]["via"]
