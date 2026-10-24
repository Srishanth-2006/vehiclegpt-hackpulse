"""Follow-up chains of set6 through PIP2's converse() alone and through the follow-up wrapper.
Turn 1: topic must be in its accepted list. Turn 2 ('same'): same intent as turn 1 and the answer is not a refusal. Turn 3: accepted list."""
import json
from pathlib import Path

import pip3
import pip3_dialog as pd
import vehicle_rag as vr

HERE = Path("C:/Users/Srishanth S/Desktop/Sri folder/Tata Elxi/pip3_build")
chains = json.loads((HERE / "set6_chains.json").read_text(encoding="utf-8"))["chains"]
a = vr.Assistant()
REFUSAL = ("outside what I can do", "I don't have enough data", "which one", "do you want")


def run(cls, label):
    ok = tot = 0
    rows = []
    for c in chains:
        conv = cls(a, sid=f"{label}-{c['id']}")
        prev = None
        for i, t in enumerate(c["turns"]):
            out = conv.turn(t["q"])
            it, ans = out.get("intent"), out["answer"]
            if t.get("same_as_prev"):
                good = it == prev and not any(r in ans for r in REFUSAL)
            else:
                good = it in t["gold"]
            tot += 1
            ok += good
            rows.append((c["id"], i + 1, t["q"][:48], it, good))
            prev = it
    print(f"{label:8s}: {ok}/{tot} turns correct")
    return rows


r1 = run(pd.PlainConversation, "plain")
r2 = run(pd.Conversation, "wrapper")
for x in r2:
    if not x[4]:
        print("   wrapper miss:", x[:4])
