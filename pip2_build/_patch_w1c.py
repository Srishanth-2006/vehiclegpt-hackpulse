"""Wave 1, points 6 and 7: read the whole message, split it into its real asks (sentences and clauses), put context statements
in front of the ask that needs them, never read fragments with the SLM, answer every supported ask even when another one is out of
scope, and try the whole message once before asking a clarification. Also: phrases for 'how much battery is left' and
'how far can I drive', and arrival-time questions are refused as out of scope."""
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


# ---- replace the whole message-handling block
path = HERE / "vehicle_rag.py"
raw = path.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
i = s.index("    def _turn(self, sess, text, model, num_thread):")
j = s.index("    def _resolve_reply(self, sess, ql, text):")
block = (HERE / "_w1c_block.txt").read_text(encoding="utf-8")
s = s[:i] + block + s[j:]
path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))

edit(path, [
    ('''speed limit|music|song|radio''',
     '''speed limit|when will (?:i|we) (?:get|arrive|reach|be)|arrival time|eta|how long (?:until|to get|to reach)|music|song|radio'''),
])
edit(HERE / "lexicon.yaml", [
    ('''    phrases: ["state of charge", "soc", "battery level", "battery percentage", "charge level", "how much charge", "battery charge"]''',
     '''    phrases: ["state of charge", "soc", "battery level", "battery percentage", "charge level", "how much charge", "battery charge",
              "how much battery do i have", "how much battery is left", "how much battery left", "battery left", "battery remaining",
              "charge left", "charge remaining", "how much juice"]'''),
    ('''    phrases: ["remaining range", "range left", "estimated range", "how much range", "distance remaining",
              "km remaining", "kilometres remaining", "range remaining"]''',
     '''    phrases: ["remaining range", "range left", "estimated range", "how much range", "distance remaining",
              "km remaining", "kilometres remaining", "range remaining", "how many km can i still", "how many kilometers can we still",
              "how many kilometres can we still", "how many km left", "kilometers left", "how far can i drive", "how far can i go",
              "how far can i still go", "how much further can i go"]'''),
])
print("patched W1c")
