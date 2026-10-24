"""Set 3 (20 pasted messages) + follow-up dialogues + 64-question regression for three ways of reading a message:
  whole  = the message is one query (PIP2's gate may refuse it whole)
  split  = every sentence/clause routed on its own (the earlier attempt)
  single = ONE query; only unsupported clauses are lifted out as notes, and sensor lists become one multi-sensor request
  python pip3_eval3.py NAME [--mentor qwen2.5:1.5b|none] [--head] [--short]"""
import json
import statistics as st
import sys
from pathlib import Path

import pip3
from pip3 import Router3
from pip3_multi import Dialogue, MessageRouter
from pip3_single import SingleRouter
import vehicle_rag as vr

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
NEUTRAL = ("unclear", "no_data", "out_of_scope")


def grade(parts, outs):
    outcomes = [o["outcome"] for o in outs]
    union = {t for p in parts for t in p} | set(NEUTRAL)
    wrong = [o for o in outs if o["outcome"] not in union]
    matched, used_oos = 0, 0
    oos_pieces = sum(1 for o in outcomes if o == "out_of_scope")
    for p in parts:
        if p == ["out_of_scope"]:
            used_oos += 1
            matched += used_oos <= oos_pieces
        else:
            matched += any(o in p for o in outcomes)
    if matched == len(parts) and not wrong:
        return "PASS", matched, len(wrong)
    return ("PARTIAL" if matched else "FAIL"), matched, len(wrong)


def main():
    name = sys.argv[1]
    mentor = sys.argv[sys.argv.index("--mentor") + 1] if "--mentor" in sys.argv else "qwen2.5:1.5b"
    a = vr.Assistant()
    if mentor != "none":
        for _ in a.ollama_stream(mentor, "Reply OK.", "OK?", num_thread=2, num_predict=3):
            pass
    else:
        mentor = None
    head = str(HERE / "data" / "clf.npz") if "--head" in sys.argv else None
    r = Router3(a, mentor=mentor, head=head, trust="--trust" in sys.argv)
    if "--short" in sys.argv:                       # the fine-tuned reader was trained on a short prompt
        import slm_parser
        a._form_system, a._form_schema = "Fill the car request form for the driver's message.", slm_parser.schema(list(a.lexicon.signals.keys()))
    if "--v2" in sys.argv:
        pip3.use_v2(a, r)
    mr, sr = MessageRouter(r), SingleRouter(r)

    def run(mode, text):
        if mode == "whole":
            x = r.route(text)
            return [dict(piece=text, **{k: x[k] for k in ("outcome", "via", "asked", "options", "slm_ms", "ms")})]
        return mr.route_message(text) if mode == "split" else sr.route_single(text)

    s3 = json.loads((HERE / "set3.json").read_text(encoding="utf-8"))
    res, lines = {"set3": [], "dialogues": []}, []
    asked_n = asked_gold = 0
    for mode in ("whole", "split", "single"):
        verd = {"PASS": 0, "PARTIAL": 0, "FAIL": 0}
        tm = []
        for it in s3["items"]:
            outs = run(mode, it["text"])
            v, m, w = grade(it["parts"], outs)
            verd[v] += 1
            tm.append(sum(o["ms"] for o in outs))
            res["set3"].append(dict(mode=mode, id=it["id"], verdict=v, matched=m, nparts=len(it["parts"]), wrong_pieces=w,
                                    pieces=[(o["piece"][:70], o["outcome"], o["via"], o.get("sensors")) for o in outs]))
        lines.append(f"set3 [{mode:6s}] PASS {verd['PASS']} PARTIAL {verd['PARTIAL']} FAIL {verd['FAIL']} of 20 | "
                     f"median {st.median(tm):.0f} ms, max {max(tm):.0f} ms")
    d = json.loads((pip3.P2 / "wave_dev20.json").read_text(encoding="utf-8"))["items"]
    f = json.loads((pip3.P2 / "wave_questions.json").read_text(encoding="utf-8"))["fresh"]
    g = json.loads((pip3.P2 / "wave_questions2.json").read_text(encoding="utf-8"))["fresh2"]
    for mode in ("whole", "split", "single"):
        c = u = x = 0
        for it in d + f + g:
            outs = run(mode, it["text"])
            gold = set(it["gold"])
            conf = [o["outcome"] for o in outs if o["outcome"] != "unclear"]
            if any(o in gold for o in conf) and not [o for o in conf if o not in gold and o not in NEUTRAL]:
                c += 1
            elif not conf:
                u += 1
                if mode == "single":
                    asked_n += 1
                    asked_gold += bool(gold & set(outs[0]["options"]))
            else:
                x += 1
        lines.append(f"64 earlier questions [{mode:6s}] correct {c} asked {u} WRONG {x}")
    lines.append(f"multiple-choice options (single mode, 64 earlier questions): right topic among the 3 options in {asked_gold} of {asked_n} asked cases")
    ok = tot = 0
    for dl in s3["dialogues"]:
        dg = Dialogue(mr)
        for text, gold in dl["turns"]:
            top, via = dg.turn(text)
            tot += 1
            ok += top in gold
            res["dialogues"].append(dict(id=dl["id"], text=text, got=top, via=via, gold=gold, ok=top in gold))
    lines.append(f"follow-up routing: {ok}/{tot} turns correct")
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(lines))


main()
