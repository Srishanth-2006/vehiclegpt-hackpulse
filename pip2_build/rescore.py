"""Re-score stored raw model answers with the current guard (no model calls)."""
import json, statistics as st, sys
import vehicle_rag as vr
from benchmark import score_answer, fmt_ok
from eval_set import EVAL

names = {"qwen2.5_1.5b": "qwen2.5:1.5b", "gemma3_1b": "gemma3:1b", "qwen3_1.7b": "qwen3:1.7b",
         "qwen2.5_0.5b": "qwen2.5:0.5b", "llama3.2_1b": "llama3.2:1b", "phi3_mini": "phi3:mini"}
a = vr.Assistant()
ctx = {}
for it in EVAL:
    r = a.answer(it["q"], model=None, use_cache=False)
    sysp, user = a.make_prompt(it["q"], r.get("facts", []), r.get("causes", []))
    ctx[it["id"]] = (user, r["answer"])
out = {}
for k, m in names.items():
    d = json.load(open(f"results/model_{k}_t2.json"))
    fin, raw, fb, wrong_small = [], [], 0, 0
    slm = 0
    for row, it in zip(d["rows"], EVAL):
        if row["path"] != "slm":
            fin.append(row["final"]); raw.append(row["raw"]); continue
        slm += 1
        user, template = ctx[it["id"]]
        bad = a.guard(row["raw_answer"], user, it["q"])
        text = template if bad else row["raw_answer"]
        fb += bool(bad)
        fin.append(score_answer(it, text)["score"]); raw.append(row["raw"])
    ans = [i for i, it in enumerate(EVAL) if not it.get("abstain")]
    out[m] = dict(raw=st.mean(raw), final=st.mean(fin), final_answerable=st.mean(fin[i] for i in ans),
                  fallback_rate=fb / slm if slm else None)
    print(f"{m:14s} raw={out[m]['raw']:.2f} final={out[m]['final']:.2f} answerable_final={out[m]['final_answerable']:.2f} fallback={out[m]['fallback_rate']:.0%}")
json.dump(out, open("results/rescored.json", "w"), indent=2)
