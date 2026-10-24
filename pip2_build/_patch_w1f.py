"""Wave 1: third round.
- a short question ('What's your current temperature') is its own ask; only short imperatives ('check the issue') join the ask before;
- generic fragments ('what should I do', 'should I do anything before we leave') are never routed on their own;
- 'causing' / 'caused' count as a why-question."""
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
    ('''                    if asks and len(bare.split()) <= 4 and not own:
                        asks[-1] += " " + bare                       # "check the issue": belongs to the ask before it''',
     '''                    if asks and len(bare.split()) <= 4 and not own and not self.QUESTION_START.match(bare):
                        asks[-1] += " " + bare                       # "check the issue": belongs to the ask before it'''),
    ('''    PRONOUN = re.compile(''',
     '''    QUESTION_START = re.compile(r"^(?:and |also |so )?(?:what|why|how|when|where|which|who|is|are|was|were|do|does|did|can|could|"
                                r"will|would|should|has|have|had)\\b", re.I)
    PRONOUN = re.compile('''),
    (r'''        r"what happened|what can i do|what should i do|what do i do|is there anything (?:i|we) can do|anything (?:i|we) should do|"
        r"what were you trying to tell me|should i be worried|is it normal|is everything (?:ok|okay|fine|alright)|"''',
     r'''        r"what happened|what can i do|what should i do|what do i do|is there anything (?:i|we) can do|anything (?:i|we) should do|"
        r"should (?:i|we) do (?:anything|something)|what were you trying to tell me|should i be worried|is it normal|"'''),
    ('''            dependent = prev and not own and bool(self.PRONOUN.search(part))''',
     '''            if not own and self.GENERIC_ASK.search(part.strip()):
                continue                      # "what should I do": never routed on its own; a note covers what we cannot say
            dependent = prev and not own and bool(self.PRONOUN.search(part))'''),
    (r'''WHYLIKE = re.compile(r"(?<!\w)(why|reason|cause|what do you think|how come|what happened)(?!\w)", re.I)''',
     r'''WHYLIKE = re.compile(r"(?<!\w)(why|reason|caus(?:e|es|ed|ing)|what do you think|how come|what happened)(?!\w)", re.I)'''),
    (r'''                r"(?:anything|what)\s+(?:i|we)\s+(?:can|should)\s+do|what do i do|''',
     r'''                r"(?:anything|what)\s+(?:i|we)\s+(?:can|should)\s+do|should\s+(?:i|we)\s+do\s+(?:anything|something)|what do i do|'''),
])
print("patched W1f")
