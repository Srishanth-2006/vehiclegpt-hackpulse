"""Run the 100 pasted questions (set4_100.json) through PIP2 (baseline) and PIP3 ways of reading a message.
  python pip3_eval4.py NAME [--mode whole|single] [--mentor qwen2.5:1.5b|none|<ollama name>] [--head] [--short]
Verdict per question: correct = a route in 'gold' and no confident route outside gold; asked = only clarifying questions;
WRONG = any other confident route. Raw rows go to results/NAME.json."""
import json
import sys
from pathlib import Path

import pip3
from pip3 import Router3
from pip3_single import SingleRouter
import vehicle_rag as vr
from wave_eval import outcome

HERE = Path(__file__).resolve().parent
NEUTRAL = ("unclear", "no_data", "out_of_scope")


def verdict(outs, gold):
    conf = [o["outcome"] for o in outs if o["outcome"] != "unclear"]
    if any(o in gold for o in conf) and not [o for o in conf if o not in gold and o not in NEUTRAL]:
        return "correct"
    return "asked" if not conf else "WRONG"


def main():
    name = sys.argv[1]
    arg = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d  # noqa: E731
    mode, mentor = arg("--mode", "single"), arg("--mentor", "qwen2.5:1.5b")
    a = vr.Assistant()
    if mentor != "none":
        for _ in a.ollama_stream(mentor, "Reply OK.", "OK?", num_thread=2, num_predict=3):
            pass
    else:
        mentor = None
    r = Router3(a, mentor=mentor, head=str(HERE / "data" / "clf.npz") if "--head" in sys.argv else None, trust="--trust" in sys.argv)
    if "--short" in sys.argv:
        import slm_parser
        a._form_system, a._form_schema = "Fill the car request form for the driver's message.", slm_parser.schema(list(a.lexicon.signals.keys()))
    if "--v2" in sys.argv:
        pip3.use_v2(a, r)
    r.use_gate, r.use_cues, r.use_rules = "--gate" in sys.argv, "--cues" in sys.argv, "--rules" in sys.argv
    sr = SingleRouter(r)
    items = json.loads((HERE / arg("--file", "set4_100.json")).read_text(encoding="utf-8"))["items"]
    rows, tally, cats = [], {"pip2": {}, "pip3": {}}, {}
    for it in items:
        gold = set(it["gold"])
        p = a.refine(vr.parse_query(it["text"]), it["text"], nlu=False)
        v2 = verdict([dict(outcome=outcome(p))], gold)
        outs = [dict(outcome=x["outcome"], via=x["via"], options=x["options"], slm_ms=x["slm_ms"], ms=x["ms"])
                for x in ([r.route(it["text"])] if mode == "whole" else sr.route_single(it["text"]))]
        v3 = verdict(outs, gold)
        tally["pip2"][v2] = tally["pip2"].get(v2, 0) + 1
        tally["pip3"][v3] = tally["pip3"].get(v3, 0) + 1
        c = cats.setdefault(it["cat"], {"pip2": [0, 0, 0], "pip3": [0, 0, 0]})
        for k, v in (("pip2", v2), ("pip3", v3)):
            c[k][["correct", "asked", "WRONG"].index(v)] += 1
        rows.append(dict(id=it["id"], cat=it["cat"], text=it["text"], gold=it["gold"], pip2=outcome(p), pip2_verdict=v2,
                         pip3=[(o["outcome"], o["via"]) for o in outs], pip3_verdict=v3,
                         options=outs[0]["options"], slm_ms=sum(o["slm_ms"] for o in outs), ms=sum(o["ms"] for o in outs)))
    (HERE / "results" / f"{name}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    t2, t3 = tally["pip2"], tally["pip3"]
    print(f"100 questions | PIP2: correct {t2.get('correct', 0)} asked {t2.get('asked', 0)} WRONG {t2.get('WRONG', 0)} | "
          f"PIP3 [{mode}, mentor {mentor}]: correct {t3.get('correct', 0)} asked {t3.get('asked', 0)} WRONG {t3.get('WRONG', 0)}")
    for k, v in cats.items():
        print(f"  {k:18s} PIP2 {v['pip2']}  PIP3 {v['pip3']}   (correct, asked, wrong)")
    asked = [x for x in rows if x["pip3_verdict"] == "asked"]
    print("asked cases with the right topic among the options:", sum(bool(set(x["gold"]) & set(x["options"])) for x in asked), "of", len(asked))
    print("PIP3 wrong:")
    for x in rows:
        if x["pip3_verdict"] == "WRONG":
            print("  ", x["id"], x["pip3"], "gold", x["gold"], "|", x["text"][:70])


main()
