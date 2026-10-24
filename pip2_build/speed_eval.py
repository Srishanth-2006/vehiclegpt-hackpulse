"""Before/after speed + quality comparison on the same questions.

  python speed_eval.py <model> <style> [--threads 2]      style = legacy | selective
Writes results/speed_<model>_<style>.json and prints a summary.
"""
import json
import statistics as st
import sys
from pathlib import Path

import vehicle_rag as vr
from eval_set import EVAL
from validate import classify
import validate_v3
import validate_v4


def question_set():
    items, seen = [], set()
    for it in EVAL:
        items.append((it["q"], {k: v for k, v in it.items() if k in ("must", "numbers_any", "num_range", "abstain")}))
    for _, q, exp in validate_v3.Q3:
        items.append((q, exp))
    for _, q, exp in validate_v4.Q4:
        items.append((q, exp))
    out = []
    for q, e in items:
        if q not in seen:
            seen.add(q)
            out.append((q, e))
    return out


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))] if v else None


def main():
    model, style = sys.argv[1], sys.argv[2]
    threads = 2
    if "--threads" in sys.argv:
        threads = int(sys.argv[sys.argv.index("--threads") + 1])
    a = vr.Assistant()
    # warm up so model load time is not counted
    for kind, _ in a.ollama_stream(model, "Reply OK.", "OK?", num_thread=threads, num_predict=3):
        pass
    rows = []
    for q, exp in question_set():
        r = a.answer(q, model=model, use_cache=False, num_thread=threads, style=style)
        row = dict(q=q, intent=r["intent"], path=r["path"], ai_used=r["ai_used"], final=classify(exp, r["answer"]),
                   verified_ms=r["verified_ms"], total_ms=r["total_ms"], answer=r["answer"],
                   verified_outcome=classify(exp, r["verified_answer"]))
        if r["ai_used"]:
            raw = r.get("raw_answer") or ""
            row.update(raw_outcome=classify(exp, raw) if raw else "wrong", raw=raw,
                       guard_fallback=r["guard_fallback"], violations=r["guard_violations"],
                       completeness=r.get("completeness_issues", []), repaired=r.get("ai_repaired", False),
                       ai_ttft_ms=r["gen_ttft_ms"], ai_total_ms=r["gen_total_ms"],
                       prompt_tokens=r["prompt_tokens"], gen_tokens=r["gen_tokens"])
        rows.append(row)
    ai = [r for r in rows if r["ai_used"]]
    n = len(rows)
    summ = {
        "model": model, "style": style, "threads": threads, "n": n,
        "ai_used": len(ai), "ai_used_rate": len(ai) / n,
        "final_correct": sum(r["final"] == "correct" for r in rows) / n,
        "verified_correct": sum(r["verified_outcome"] == "correct" for r in rows) / n,
        "final_wrong_or_false": sum(r["final"] in ("wrong", "false_answer") for r in rows) / n,
        "first_answer_ms_p50": st.median(r["verified_ms"] for r in rows),
        "first_answer_ms_p95": pct([r["verified_ms"] for r in rows], 95),
        "first_answer_under_2s": sum(r["verified_ms"] <= 2000 for r in rows) / n,
        "final_ms_p50_all": st.median(r["total_ms"] for r in rows),
        "final_under_2s_all": sum(r["total_ms"] <= 2000 for r in rows) / n,
    }
    if ai:
        summ.update(
            ai_raw_correct=sum(r["raw_outcome"] == "correct" for r in ai) / len(ai),
            ai_final_correct=sum(r["final"] == "correct" for r in ai) / len(ai),
            ai_guard_fallback=sum(r["guard_fallback"] for r in ai) / len(ai),
            ai_completeness_issue=sum(bool(r["completeness"]) for r in ai) / len(ai),
            ai_repaired=sum(bool(r["repaired"]) for r in ai) / len(ai),
            ai_ttft_p50_ms=st.median(r["ai_ttft_ms"] for r in ai),
            ai_total_p50_ms=st.median(r["ai_total_ms"] for r in ai),
            ai_total_p95_ms=pct([r["ai_total_ms"] for r in ai], 95),
            prompt_tokens_mean=st.mean(r["prompt_tokens"] or 0 for r in ai),
            gen_tokens_mean=st.mean(r["gen_tokens"] or 0 for r in ai))
    Path("results").mkdir(exist_ok=True)
    fn = f"results/speed_{model.replace(':', '_')}_{style}.json"
    Path(fn).write_text(json.dumps({"summary": summ, "rows": rows}, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in summ.items()}, indent=1))


if __name__ == "__main__":
    main()
