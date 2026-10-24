"""Worker for lexicon_update.regress: run the golden sets with the lexicon found in a given folder.
  python lexicon_regress_worker.py FOLDER OUT.json
FOLDER holds lexicon.yaml, faq.yaml and the rulebook. Routing uses the rules and views only (no SLM), so the run is deterministic."""
import json
import sys
from pathlib import Path

import pip3
import vehicle_rag as vr
from pip3 import Router3
from pip3_single import SingleRouter

folder, out = Path(sys.argv[1]), sys.argv[2]
HERE = Path("C:/Users/Srishanth S/Desktop/Sri folder/Tata Elxi/pip3_build")
vr.HERE = folder                    # the assistant reads lexicon.yaml, faq.yaml and the rulebook relative to this folder
a = vr.Assistant()
r = Router3(a, mentor=None)
r.use_gate = r.use_cues = r.use_rules = True
sr = SingleRouter(r)
NEUTRAL = ("unclear", "no_data", "out_of_scope")
items = []
for f in ("set4_100.json", "set5_40.json", "set6_standalone.json"):
    items += json.loads((HERE / f).read_text(encoding="utf-8"))["items"]
items += [x for x in json.loads((HERE / "real_test.json").read_text(encoding="utf-8"))["items"] if x["cat"] == "massive_not_car"]
routes = {}
for it in items:
    outs = sr.route_single(it["text"])
    conf = [o["outcome"] for o in outs if o["outcome"] != "unclear"]
    gold = set(it["gold"])
    ok = any(o in gold for o in conf) and not [o for o in conf if o not in gold and o not in NEUTRAL]
    routes[it["id"]] = {"verdict": "correct" if ok else ("asked" if not conf else "WRONG"), "outcome": ",".join(o["outcome"] for o in outs)}
qs = [x["text"] for x in json.loads((HERE / "set4_100.json").read_text(encoding="utf-8"))["items"]]
P2 = HERE.parent / "pip2_build"
qs += [x["text"] for x in json.loads((P2 / "wave_questions.json").read_text(encoding="utf-8"))["fresh"]]
qs += [x["text"] for x in json.loads((P2 / "wave_questions2.json").read_text(encoding="utf-8"))["fresh2"]]
answers = {q: " ".join(a.answer(q, model=None, ai=False, use_cache=False)["answer"].split()) for q in qs}
Path(out).write_text(json.dumps({"routes": routes, "answers": answers}, ensure_ascii=False), encoding="utf-8")
print("ok", len(routes), len(answers))
