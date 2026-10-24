"""Answer the same questions from a given database and dump the (deterministic, no SLM) answers.
  python answers_dump.py DB_PATH OUT.json"""
import json
import os
import sys
from pathlib import Path

db, out = Path(sys.argv[1]).resolve(), sys.argv[2]
os.environ["VEHICLE_DB"] = str(db)
HERE = Path(__file__).resolve().parent
P2 = HERE.parent / "pip2_build"
os.chdir(P2)
sys.path.insert(0, str(P2))
import vehicle_rag as vr  # noqa: E402

qs = [x["text"] for x in json.loads((HERE.parent / "pip3_build" / "set4_100.json").read_text(encoding="utf-8"))["items"]]
qs += [x["text"] for x in json.loads((P2 / "wave_questions.json").read_text(encoding="utf-8"))["fresh"]]
qs += [x["text"] for x in json.loads((P2 / "wave_questions2.json").read_text(encoding="utf-8"))["fresh2"]]
a = vr.Assistant()
res = {q: " ".join(a.answer(q, model=None, ai=False, use_cache=False)["answer"].split()) for q in qs}
Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
print("answered", len(res))
