"""Wave 1: take back the over-general 'something seems off' prototypes. The stage-2 tests showed they turned two statements
that ask nothing ('something is off with the vehicle') into confident overview answers; explicit check phrases are routed
by the keyword rule instead."""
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
    ('''INTENT_PROTOS["overview"] += ["is the vehicle doing alright", "does the car have any problems I should know about",
                              "can I rely on the car for a long journey", "give the car a once-over before we set off",
                              "something seems off with the vehicle lately", "how is the car's condition overall"]''',
     '''INTENT_PROTOS["overview"] += ["does the car have any problems I should know about",
                              "can I rely on the car for a long journey", "give the car a once-over before we set off"]'''),
])
print("patched W1b2")
