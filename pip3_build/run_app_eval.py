"""End-to-end check of the whole PIP3 on a question file: is the topic right AND did the driver get a real answer?
  python run_app_eval.py FILE.json NAME"""
import json
import sys
from pathlib import Path

import pip3
import pip3_app
import vehicle_rag as vr
from pip3 import Router3

HERE = Path("C:/Users/Srishanth S/Desktop/Sri folder/Tata Elxi/pip3_build")
file, name = sys.argv[1], sys.argv[2]
items = json.loads((HERE / file).read_text(encoding="utf-8"))["items"]
a = vr.Assistant()
mentor = "vehicle-reader-v2b"
for _ in a.ollama_stream(mentor, "Reply OK.", "OK?", num_thread=2, num_predict=3):
    pass
r = Router3(a, mentor=mentor)
pip3.use_v2(a, r)
r.use_gate = r.use_cues = r.use_rules = True
app = pip3_app.PIP3(a, r)
NEUTRAL = ("unclear", "no_data", "out_of_scope")
rows = []
for it in items:
    out = app.ask(it["text"])
    gold = set(it["gold"])
    conf = [x for x in out["routes"] if x != "unclear"]
    right = any(x in gold for x in conf) and not [x for x in conf if x not in gold and x not in NEUTRAL]
    in_scope = bool(gold - {"no_data", "out_of_scope"}) and any(x in gold for x in conf if x not in NEUTRAL)
    rows.append(dict(id=it["id"], text=it["text"], gold=sorted(gold), routes=out["routes"], right=right, in_scope_right=in_scope,
                     delivered=all(out["delivered"]) if out["delivered"] else None, answer=out["answer"]))
(HERE / "results" / f"app_{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
n = len(rows)
ins = [x for x in rows if x["in_scope_right"]]
print(f"{name}: {n} questions | topic right {sum(x['right'] for x in rows)} | of the {len(ins)} in-scope questions routed right, "
      f"a real answer was delivered for {sum(1 for x in ins if x['delivered'])} (the rest got 'not enough data', a clarifying question or 'no readings')")
for x in ins:
    if not x["delivered"]:
        print("   no real answer:", x["id"], x["routes"], "|", x["text"][:55], "=>", x["answer"][:90])
