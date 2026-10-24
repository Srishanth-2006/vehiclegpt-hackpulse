"""Issue 9: what does the optional AI rewrite do to the final answer text?
  python test_ai_rewrite.py MODEL     e.g. qwen2.5:0.5b
For every question whose verified answer is long enough to get a rewrite (range / what-happened-before explanations), compare
the verified text with the final text the driver would see, and count: rewrites used, rewrites rejected by the checks (fell back
to the verified text), repaired rewrites, invented numbers (a number in the final text that is not in the verified text),
and the number of sentences."""
import json
import re
import statistics as st
import sys
from pathlib import Path

import pip3
import vehicle_rag as vr

HERE = Path(__file__).resolve().parent
P2 = HERE.parent / "pip2_build"
model = sys.argv[1]
a = vr.Assistant()
qs = [x["text"] for x in json.loads((HERE / "set4_100.json").read_text(encoding="utf-8"))["items"]]
qs += [x["text"] for x in json.loads((HERE / "set5_40.json").read_text(encoding="utf-8"))["items"]]
qs += [x["text"] for x in json.loads((P2 / "wave_questions.json").read_text(encoding="utf-8"))["fresh"]]
qs += [x["text"] for x in json.loads((P2 / "wave_questions2.json").read_text(encoding="utf-8"))["fresh2"]]
NUM = re.compile(r"\d+(?:\.\d+)?")
for _ in a.ollama_stream(model, "Reply OK.", "OK?", num_thread=2, num_predict=3):
    pass
rows = []
for q in qs:
    r0 = a._core(q)
    if not a.needs_ai(r0):
        continue
    r = a.answer(q, model=model, ai=True, num_thread=2, use_cache=False)
    ver, fin = r0["answer"], r["answer"]
    vn, fn = set(NUM.findall(ver)), set(NUM.findall(fin))
    rows.append(dict(q=q, used=bool(r.get("ai_used")), fallback=bool(r.get("guard_fallback")), repaired=bool(r.get("ai_repaired")),
                     issues=r.get("completeness_issues"), violations=r.get("guard_violations"), invented=sorted(fn - vn),
                     same=fin.strip() == ver.strip(), sentences=len(re.findall(r"[.!?](?:\s|$)", fin)), words=len(fin.split()),
                     gen_ms=r.get("gen_total_ms"), verified=ver, final=fin))
n = len(rows)
shown = [x for x in rows if x["used"] and not x["fallback"]]
print(f"model {model}: {n} questions got a rewrite attempt")
print(f"  rewrite shown to the driver (passed all checks): {len(shown)}   rejected -> verified text shown: {sum(x['fallback'] for x in rows)}   "
      f"repaired (verified sentence appended): {sum(x['repaired'] for x in rows)}")
print(f"  numbers in the final text that are not in the verified text: {sum(bool(x['invented']) for x in rows)} answers")
print(f"  sentences in shown rewrites: median {st.median([x['sentences'] for x in shown]) if shown else 0}, "
      f"words: median {st.median([x['words'] for x in shown]) if shown else 0} (verified answers: median {st.median([len(x['verified'].split()) for x in rows]) if rows else 0} words)")
gm = [x["gen_ms"] for x in rows if x["gen_ms"]]
print(f"  rewrite time: median {st.median(gm):.0f} ms" if gm else "  rewrite time: n/a")
out = HERE / "results" / f"ai_rewrite_{model.replace(':', '_').replace('.', '_')}.json"
out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
for x in shown[:3]:
    print("\n  Q:", x["q"][:90], "\n  VERIFIED:", x["verified"][:230], "\n  FINAL:   ", x["final"][:230])
for x in [x for x in rows if x["fallback"]][:2]:
    print("\n  REJECTED Q:", x["q"][:90], "| issues:", x["issues"], x["violations"])
