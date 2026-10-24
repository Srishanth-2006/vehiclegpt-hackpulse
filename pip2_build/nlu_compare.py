"""Deterministic classifier vs SLM label vs agreement-gated combination, on the 36-question development set.

  python nlu_compare.py [slm_model ...]
Reports accuracy, coverage (answered rather than clarified/refused) and wrong-answer rate for each strategy.
"""
import json
import sys
from pathlib import Path

import nlu_eval
import vehicle_rag as vr

HERE = Path(__file__).parent
MODELS = sys.argv[1:] or ["qwen2.5:1.5b"]


def deterministic(a, q):
    p = a.refine(vr.parse_query(q), q, nlu=False)
    if p.get("refuse") or p.get("status") == "no_data":
        return "out_of_scope", p
    if p["intent"] == "unknown":
        return ("vague" if p.get("vague") or p.get("status", "ok").startswith("clarify") else None), p
    return p["intent"], p


def main():
    a = vr.Assistant()
    det = {}
    for q, gold in nlu_eval.SET:
        lab, p = deterministic(a, q)
        top = [t[0] for t in a.last_top[:3]]
        det[q] = (lab, p, top, a.last_margin)
    n = len(nlu_eval.SET)
    acc = sum(det[q][0] == g for q, g in nlu_eval.SET)
    ans = sum(det[q][0] not in (None, "vague") for q, g in nlu_eval.SET)
    wrong = sum(det[q][0] not in (None, "vague", g) for q, g in nlu_eval.SET)
    print(f"deterministic only      correct {acc}/{n}   answered {ans}   WRONG answers {wrong}")
    for m in MODELS:
        a._nlu_model, a._nlu_threads = m, 2
        for _ in a.ollama_stream(m, "Reply OK.", "OK?", num_thread=2, num_predict=3):
            pass
        slm = {q: a._slm_label(q) for q, _ in nlu_eval.SET}
        for name, rule in (("SLM replaces unknown (current)", lambda q: slm[q]),
                           ("SLM only if embedding top-3 agrees", lambda q: slm[q] if slm[q] in det[q][2] or slm[q] in ("out_of_scope", "vague") else None)):
            c = w = a_ = 0
            for q, gold in nlu_eval.SET:
                lab = det[q][0]
                if lab in (None, "vague"):
                    s = rule(q)
                    lab = s if s else lab
                a_ += lab not in (None, "vague")
                c += lab == gold
                w += lab not in (None, "vague", gold)
            print(f"{m:14s} {name:38s} correct {c}/{n}   answered {a_}   WRONG answers {w}")
        json.dump({q: slm[q] for q, _ in nlu_eval.SET}, open(HERE / "results" / f"nlu_labels_{m.replace(':','_')}.json", "w"))


if __name__ == "__main__":
    main()
