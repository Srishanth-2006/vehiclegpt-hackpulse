"""Wave 1: second round after reading the first results of the whole-message handling.
- a message made only of requests we cannot do (and statements) is refused, not clarified;
- 'check what has changed' style fragments are not flagged; today-words in a context statement do not become a data window;
- a 'why / what does it mean / what should we do' piece that refers to the answer just given reuses its causes;
- 'how far can I drive' is the remaining range, not a trip summary;
- notes for 'what can I do' (advice) and fuel questions; 'battery or fuel' means the charge level."""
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
    # (a) only requests we cannot do: refuse
    ('''        seg = self._segments(text)
        if len(seg["asks"]) >= 2 or (seg["asks"] and seg["oos"]):''',
     '''        seg = self._segments(text)
        if seg["oos"] and not seg["asks"]:
            msg = COMMAND_REFUSAL if all(COMMAND.match(normalize_q(x)) for x in seg["oos"]) else OUT_OF_SCOPE
            return self._wrap({"answer": msg, "path": "refuse", "intent": "unknown", "frame": None})
        if len(seg["asks"]) >= 2 or (seg["asks"] and seg["oos"]):'''),
    # (b) generic fragments
    (r'''        r"can you (?:check|figure|help|look|find out)|tell me what we should do|how come|be honest)", re.I)''',
     r'''        r"can you (?:check|figure|help|look|find out)|tell me what we should do|how come|be honest|"
        r"check what(?:'s| is| has| have)? (?:been )?(?:going on|wrong|happening|changed)|what has changed|check (?:it|that|this|everything))", re.I)
    TODAY_RE = re.compile(r"\s*\b(?:this (?:morning|afternoon|evening)|tonight|today|right now|at the moment)\b", re.I)'''),
    # (c) a weather statement is context: 'this morning' there is not a data window
    ('''                    elif ctx and not own:
                        asks.append(" ".join(x + "." for x in ctx) + " " + bare)''',
     '''                    elif ctx and not own:
                        asks.append(" ".join(self.TODAY_RE.sub("", x).strip() + "." for x in ctx) + " " + bare)'''),
    # (d) dependent why/meaning/advice pieces reuse the causes just given
    ('''            own = self._own_topic(part)
            if prev and not own and (WHYLIKE.search(part) or self.MEANING.search(part)) and causes and not self._known(part):
                sen = "Likely causes: " + "; ".join(causes[:3]) + "."
                if sen.lower() not in seen:
                    seen.add(sen.lower())
                    sents.append(sen)
                continue
            if prev and not own and self.PRONOUN.search(part):
                continue                      # "is it safe to use again?": about the answer just given; a note covers what we cannot say''',
     '''            own = self._own_topic(part)
            dependent = prev and not own and bool(self.PRONOUN.search(part))
            whylike = bool(WHYLIKE.search(part) or self.MEANING.search(part))
            if prev and not own and whylike and causes and (dependent or not self._known(part)):
                sen = "Likely causes: " + "; ".join(causes[:3]) + "."
                if sen.lower() not in seen:
                    seen.add(sen.lower())
                    sents.append(sen)
                continue
            if dependent:
                continue                      # "is it safe to use again?": about the answer just given; a note covers what we cannot say'''),
    # (e) remaining range is not a trip summary
    (r'''r"battery|charge|behind|cause\w*|reason)(?!\w)", ql)):''',
     r'''r"battery|charge|behind|cause\w*|reason|can i|can we|still|left|remaining)(?!\w)", ql)):'''),
    # (f) notes
    (r'''    (re.compile(r"(?<!\w)(change|adjust|fix|avoid|stop it|make it)(?!\w).{0,40}(settings?|next time|it\b|faster|warm)", re.I),''',
     r'''    (re.compile(r"(?<!\w)(change|adjust|fix|avoid|stop it|make it)(?!\w).{0,40}(settings?|next time|it\b|faster|warm)|"
                r"(?:anything|what)\s+(?:i|we)\s+(?:can|should)\s+do|what do i do|how (?:do|can|should) (?:i|we) (?:fix|avoid|stop|prevent)", re.I),'''),
    (r'''    (re.compile(r"(?i)(?<!\w)(brakes?|engine|gearbox|transmission|suspension)(?!\w)"),''',
     r'''    (re.compile(r"(?i)(?<!\w)(fuel|petrol|diesel|gasoline)(?!\w)"),
     "This is an electric vehicle, so I have no fuel data; the battery charge level is the equivalent."),
    (re.compile(r"(?i)(?<!\w)(brakes?|engine|gearbox|transmission|suspension)(?!\w)"),'''),
])
edit(HERE / "lexicon.yaml", [
    ('''              "charge left", "charge remaining", "how much juice"]''',
     '''              "charge left", "charge remaining", "how much juice", "battery or fuel", "fuel or battery", "charge or fuel",
              "fuel or charge"]'''),
])
print("patched W1e")
