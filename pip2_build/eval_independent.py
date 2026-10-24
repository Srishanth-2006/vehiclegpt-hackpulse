"""First-run evaluation of the independent question set (no tuning between loading and printing).

  python eval_independent.py [model] [out.json]
Each question is asked in a FRESH conversation, exactly as the driver typed it, through the user-facing entry point
(`converse`, which handles clarification and follow-up), with the shipping configuration (selective AI).
Grading is done by hand against the `expect` text in independent_questions.json and recorded in the report document.
"""
import json
import os
import sys
from pathlib import Path

import vehicle_rag as vr

HERE = Path(__file__).parent
MODEL = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].endswith(".json") else os.environ.get("VEHICLE_MODEL", "qwen2.5:0.5b")
if MODEL == "none":
    MODEL = None
OUT = HERE / "results" / (sys.argv[2] if len(sys.argv) > 2 else "independent_first_run.json")


def main():
    items = json.loads((HERE / "independent_questions.json").read_text(encoding="utf-8"))["items"]
    a = vr.Assistant()
    if MODEL:
        for _ in a.ollama_stream(MODEL, "Reply OK.", "OK?", num_thread=2, num_predict=3):
            pass
    rows = []
    for it in items:
        t = a.converse(f"s-{it['id']}", it["text"], model=MODEL, num_thread=2)
        r = t.get("result") or {}
        rows.append({"id": it["id"], "writer": it["writer"], "text": it["text"], "expect": it["expect"],
                     "status": t.get("status"), "path": t.get("path"), "intent": t.get("intent"),
                     "answer": t.get("answer"), "options": t.get("options"), "ai_used": r.get("ai_used"),
                     "turn_ms": round(t.get("turn_ms", 0)), "first_answer_ms": round(t.get("first_answer_ms") or 0), "triggered": r.get("triggered"),
                     "parts": t.get("parts") if isinstance(t.get("parts"), list) else None})
    OUT.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    for x in rows:
        print(f"\n[{x['id']}] ({x['status']}/{x['path']}/{x['intent']}, {x['turn_ms']} ms)\nQ: {x['text']}\nA: {x['answer']}")


if __name__ == "__main__":
    main()
