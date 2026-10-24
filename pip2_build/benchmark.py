"""Benchmark harness.

  python benchmark.py setup                     # build findings table
  python benchmark.py template                  # accuracy of the deterministic (no-SLM) path
  python benchmark.py retrieval                 # parallel vs sequential retrieval timing
  python benchmark.py models m1 m2 ... [--threads 2]   # SLM comparison via Ollama
"""
import json
import re
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

import vehicle_rag as vr
from eval_set import EVAL

NUM = re.compile(r"-?\d+(?:\.\d+)?")
OUT = Path(__file__).parent / "results"
OUT.mkdir(exist_ok=True)


def score_answer(item, text):
    """Returns dict(score 0..1, parts)."""
    low = text.lower()
    if item.get("abstain"):
        ok = ("don't have enough data" in low or "do not have enough data" in low or "not enough data" in low
              or "can't control" in low)
        return {"score": 1.0 if ok else 0.0, "parts": {"abstain": ok}}
    parts = {}
    if item.get("must"):
        hits = [any(t.lower() in low for t in grp) for grp in item["must"]]
        parts["coverage"] = sum(hits) / len(hits)
    nums = [float(x) for x in NUM.findall(text)]
    if item.get("numbers_any"):
        parts["numbers"] = float(any(any(abs(n - v) <= max(0.6, 0.03 * abs(v)) for n in nums) for v in item["numbers_any"]))
    if item.get("num_range"):
        lo, hi = item["num_range"]
        parts["numbers"] = float(any(lo <= n <= hi for n in nums))
    # an abstention is never a correct answer to an answerable question
    if "not enough data" in low:
        parts = {k: 0.0 for k in parts}
    s = sum(parts.values()) / len(parts) if parts else 0.0
    return {"score": s, "parts": parts}


def fmt_ok(text):
    sents = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    return len(sents) <= 4 and len(text.split()) <= 110


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))]


def run_questions(a, model, threads, use_cache=False):
    rows = []
    for it in EVAL:
        r = a.answer(it["q"], model=model, parallel=True, use_cache=use_cache, num_thread=threads)
        final = score_answer(it, r["answer"])
        raw = score_answer(it, r.get("raw_answer", r["answer"]))
        rows.append(dict(id=it["id"], tier=it["tier"], q=it["q"], path=r["path"], intent=r["intent"],
                         final=final["score"], raw=raw["score"], answer=r["answer"], raw_answer=r.get("raw_answer"),
                         guard_fallback=r.get("guard_fallback", False), violations=r.get("guard_violations"),
                         ttft_ms=r.get("gen_ttft_ms"), gen_total_ms=r.get("gen_total_ms"), total_ms=r["total_ms"],
                         prompt_tokens=r.get("prompt_tokens"), gen_tokens=r.get("gen_tokens"),
                         ret_wall_ms=r.get("ret_wall_ms"), fmt_ok=fmt_ok(r["answer"]),
                         triggered=r.get("triggered"), expected_rules=it.get("rules")))
    return rows


def summarize(rows):
    slm = [r for r in rows if r["path"] == "slm"]
    answerable = [r for r in rows if r["tier"] != "abstain"]
    out = {
        "n": len(rows),
        "final_score": st.mean(r["final"] for r in rows),
        "raw_score": st.mean(r["raw"] for r in rows),
        "final_answerable": st.mean(r["final"] for r in answerable),
        "raw_answerable": st.mean(r["raw"] for r in answerable),
        "abstain_correct": st.mean(r["final"] for r in rows if r["tier"] == "abstain"),
        "guard_fallback_rate": (sum(r["guard_fallback"] for r in slm) / len(slm)) if slm else None,
        "format_ok": st.mean(r["fmt_ok"] for r in rows),
    }
    if slm:
        t = [r["ttft_ms"] for r in slm]
        tt = [r["gen_total_ms"] for r in slm]
        out.update(ttft_p50=pct(t, 50), ttft_p95=pct(t, 95), gen_total_p50=pct(tt, 50), gen_total_p95=pct(tt, 95),
                   prompt_tokens_mean=st.mean(r["prompt_tokens"] or 0 for r in slm),
                   gen_tokens_mean=st.mean(r["gen_tokens"] or 0 for r in slm))
        by = {}
        for r in slm:
            by.setdefault(r["tier"], []).append(r["total_ms"])
        out["end_to_end_p50_by_tier"] = {k: pct(v, 50) for k, v in by.items()}
        out["under_2s_rate_all_paths"] = st.mean(r["total_ms"] <= 2000 for r in rows)
    return out


def ollama_ps():
    try:
        with urllib.request.urlopen("http://localhost:11434/api/ps", timeout=5) as r:
            return json.loads(r.read()).get("models", [])
    except Exception:
        return []


def cmd_setup():
    n = vr.build_findings(vr.load_rulebook())
    print("findings rows:", n)


def cmd_template():
    a = vr.Assistant()
    rows = run_questions(a, None, None)
    s = summarize(rows)
    print(json.dumps(s, indent=2))
    for r in rows:
        trig_ok = ""
        if r["expected_rules"]:
            got = set(r["triggered"] or [])
            trig_ok = f" rules {len(got & set(r['expected_rules']))}/{len(r['expected_rules'])}"
        print(f"{r['id']} {r['path']:8s} {r['intent']:17s} score={r['final']:.2f}{trig_ok} | {r['answer'][:150]}")
    (OUT / "template.json").write_text(json.dumps({"summary": s, "rows": rows}, indent=2, default=str), encoding="utf-8")


def cmd_retrieval(n=15):
    a = vr.Assistant()
    qs = [it["q"] for it in EVAL if not it.get("abstain")]
    a.answer(qs[0], use_cache=False)  # warm up
    res = {"parallel": [], "sequential": []}
    per_branch = {}
    for mode in ("sequential", "parallel"):
        for _ in range(n):
            for q in qs:
                r = a.answer(q, parallel=(mode == "parallel"), use_cache=False)
                if "ret_wall_ms" in r:
                    res[mode].append(r["ret_wall_ms"])
                    if mode == "sequential":
                        for k in ("telemetry", "events", "rules", "logs"):
                            per_branch.setdefault(k, []).append(r[f"ret_{k}"])
    out = {m: {"p50": pct(v, 50), "p95": pct(v, 95), "mean": st.mean(v), "n": len(v)} for m, v in res.items()}
    out["per_branch_ms_mean"] = {k: st.mean(v) for k, v in per_branch.items()}
    out["speedup_mean"] = out["sequential"]["mean"] / out["parallel"]["mean"]
    print(json.dumps(out, indent=2))
    (OUT / "retrieval.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


def cmd_models(models, threads):
    a = vr.Assistant()
    report = {}
    for m in models:
        print(f"== {m} (threads={threads})", flush=True)
        # warm up so load time is not counted
        a.ollama_chat(m, "Reply with OK.", "OK?", num_thread=threads, num_predict=4)
        rows = run_questions(a, m, threads)
        s = summarize(rows)
        ps = [x for x in ollama_ps() if x["name"].startswith(m.split(":")[0])]
        s["model_mem_mb"] = round(ps[0]["size"] / 1e6) if ps else None
        report[m] = {"summary": s, "rows": rows}
        print(json.dumps({k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.items()}, indent=1), flush=True)
        (OUT / f"model_{m.replace(':', '_').replace('/', '_')}_t{threads}.json").write_text(
            json.dumps(report[m], indent=2, default=str), encoding="utf-8")
    return report


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "setup":
        cmd_setup()
    elif cmd == "template":
        cmd_template()
    elif cmd == "retrieval":
        cmd_retrieval()
    elif cmd == "models":
        th = 2
        args = sys.argv[2:]
        if "--threads" in args:
            i = args.index("--threads")
            th = int(args[i + 1])
            args = args[:i] + args[i + 2:]
        cmd_models(args, th)
