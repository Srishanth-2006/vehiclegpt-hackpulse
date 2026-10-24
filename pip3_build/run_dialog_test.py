"""python run_dialog_test.py -> plain converse() vs the wrapper on dialog_test.json"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pip3
import pip3_dialog as pd
import vehicle_rag as vr

HERE = Path(__file__).resolve().parent
tests = json.loads((HERE / "dialog_test.json").read_text(encoding="utf-8"))["dialogues"]
a = vr.Assistant()
FMT = "%Y-%m-%d %H:%M:%S"


def days(fr):
    w = (fr or {}).get("window")
    if not w:
        return None
    return round((datetime.strptime(w[1], FMT) - datetime.strptime(w[0], FMT)).total_seconds() / 86400)


def run(cls, label):
    ok_turns = tot = 0
    bad = []
    for d in tests:
        conv = cls(a, sid=f"{label}-{d['id']}")
        prev = None
        for i, tn in enumerate(d["turns"]):
            out = conv.turn(tn["q"])
            fr = out.get("frame") or {}
            good = out.get("intent") in tn["topic"]
            if good and "days" in tn:
                dd = days(fr)
                good = dd is not None and abs(dd - tn["days"]) <= 1
            if good and "has" in tn:
                good = tn["has"] in out["answer"]
            if good and tn.get("earlier") and prev and fr.get("window"):
                good = fr["window"][0] < prev[0]
            tot += 1
            ok_turns += good
            if not good:
                bad.append((d["id"], i + 1, tn["q"], out.get("intent"), days(fr), out["answer"][:90]))
            prev = fr.get("window") or prev
    print(f"{label:8s}: {ok_turns}/{tot} turns correct")
    for b in bad:
        print("    miss", b)


run(pd.PlainConversation, "plain")
run(pd.Conversation, "wrapper")
