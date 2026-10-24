"""Snapshot every deterministic answer + routing decision across all question sets (for before/after diffs)."""
import json, sys
import vehicle_rag as vr
from eval_set import EVAL
import validate, validate_v3, validate_v4

def questions():
    qs = [it["q"] for it in EVAL]
    qs += [q for _, q, _ in validate.Q]
    qs += [q for _, q, _ in validate_v3.Q3]
    qs += [q for _, q, _ in validate_v4.Q4]
    seen, out = set(), []
    for q in qs:
        if q not in seen:
            seen.add(q); out.append(q)
    return out

if __name__ == "__main__":
    a = vr.Assistant()
    snap = {}
    for q in questions():
        r = a.answer(q, model=None, use_cache=False)
        snap[q] = {"intent": r["intent"], "path": r["path"], "answer": r["answer"]}
    json.dump(snap, open(sys.argv[1], "w"), indent=1, ensure_ascii=False)
    print(len(snap), "questions snapshotted ->", sys.argv[1])
