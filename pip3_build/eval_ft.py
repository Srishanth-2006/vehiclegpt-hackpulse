"""Held-out topic accuracy of the fine-tuned reader (HF weights, greedy) on the same 81 whole messages used for the classifier
comparison: dev20 + set3 (written by another AI) and fresh24 + fresh2 (written by the assistant).
  python eval_ft.py [models/qwen05_ft]   -> prints correct / asked(unclear) / wrong, and the per-question misses."""
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
import torch  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402

HERE = Path(__file__).resolve().parent
P2 = HERE.parent / "pip2_build"
SYSTEM = "Fill the car request form for the driver's message."


def sets():
    d = json.loads((P2 / "wave_dev20.json").read_text(encoding="utf-8"))["items"]
    f = json.loads((P2 / "wave_questions.json").read_text(encoding="utf-8"))["fresh"]
    g = json.loads((P2 / "wave_questions2.json").read_text(encoding="utf-8"))["fresh2"]
    s3 = [dict(id=i["id"], text=i["text"], gold=sorted({t for p in i["parts"] for t in p}))
          for i in json.loads((HERE / "set3.json").read_text(encoding="utf-8"))["items"]]
    return {"dev20 (other AI)": d, "set3 (other AI)": s3, "fresh24 (assistant)": f, "fresh2 (assistant)": g}


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "models" / "qwen05_ft"
    tok = AutoTokenizer.from_pretrained(path)
    model = AutoModelForCausalLM.from_pretrained(path, dtype=torch.float32).eval()
    torch.set_num_threads(int(os.environ.get("FT_THREADS", "8")))
    skip = {"no_data", "dtc_meaning"}
    tot, miss, t0 = [0, 0, 0], [], time.time()
    for name, items in sets().items():
        res = [0, 0, 0]
        n = 0
        for it in items:
            gold = set(it["gold"])
            if gold <= skip:
                continue
            n += 1
            msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"Message: {it['text']}"}]
            ids = tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt", return_dict=True)
            with torch.no_grad():
                out = model.generate(**ids, max_new_tokens=48, do_sample=False)
            txt = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
            try:
                topic = json.loads(txt)["topic"]
            except Exception:
                topic = "invalid"
            if topic in ("unclear", "invalid"):
                k = 1
            else:
                k = 0 if topic in gold else 2
            res[k] += 1
            if k != 0:
                miss.append((it["id"], topic, sorted(gold), it["text"][:60]))
        for i in range(3):
            tot[i] += res[i]
        print(f"{name:22s} n={n:2d} correct {res[0]:2d} asked {res[1]:2d} wrong {res[2]:2d}")
    print(f"ALL correct {tot[0]} asked {tot[1]} wrong {tot[2]}  ({time.time() - t0:.0f}s)")
    for m in miss:
        print("  miss", m)


main()
