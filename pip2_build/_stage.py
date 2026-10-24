"""Staging helper for the rulebook updater (run in a SUBPROCESS so the candidate rulebook never touches the live
process).  Environment: VEHICLE_RULEBOOK = candidate file, VEHICLE_DB = a throw-away COPY of the database.

  python _stage.py out.json
Builds the findings table with the candidate rules, then answers the standard question set without any model.
Writes {"findings": n, "answers": {question: {intent, path, answer}}, "errors": [...]}.
"""
import json
import sys
import traceback

out = {"findings": None, "by_rule": {}, "answers": {}, "errors": []}
try:
    import vehicle_rag as vr
    import snapshot

    rules = vr.load_rulebook()
    out["findings"] = vr.build_findings(rules)
    import sqlite3
    con = sqlite3.connect(vr.DB)
    out["by_rule"] = {r: n for r, n in con.execute("SELECT rule_id, COUNT(*) FROM findings GROUP BY rule_id")}
    con.close()
    a = vr.Assistant()
    for q in snapshot.questions():
        try:
            r = a.answer(q, model=None, use_cache=False)
            out["answers"][q] = {"intent": r["intent"], "path": r["path"], "answer": r["answer"]}
        except Exception as e:  # noqa: BLE001
            out["errors"].append(f"{q!r}: {type(e).__name__}: {e}")
except Exception:  # noqa: BLE001
    out["errors"].append(traceback.format_exc()[-800:])
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
sys.exit(0 if not out["errors"] else 2)
