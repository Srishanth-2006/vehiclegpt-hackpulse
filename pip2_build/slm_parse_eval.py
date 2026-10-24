"""Matcher vs SLM-as-reader (form output): accuracy, wrong answers and time, on two labelled sets.

  python slm_parse_eval.py [model ...]
Sets: DEV = the 36 colloquial questions of nlu_eval.py; IND = your friends' 20 questions (whole text, accepted topic
sets written before the run in independent_questions.json 'expect' text; tuned-on, so indicative).
Modes: off (matcher only) | fallback (SLM only when matcher unsure) | first (SLM reads every question).
"""
import json
import statistics as st
import sys
import time
from pathlib import Path

import nlu_eval
import vehicle_rag as vr

HERE = Path(__file__).parent
IND_GOLD = {  # accepted topics per independent question (primary topic; alternatives where the question mixes asks)
    "P1-1": {"range_drop"}, "P1-2": {"overview"}, "P1-3": {"range_drop"}, "P1-4": {"trip_summary", "overview"},
    "P1-5": {"overview", "battery_temp", "before_warning"}, "P1-6": {"tire"}, "P1-7": {"adas_events"},
    "P1-8": {"overview"}, "P1-9": {"out_of_scope"}, "P1-10": {"out_of_scope"}, "P2-1": {"range_drop"},
    "P2-2": {"overview"}, "P2-3": {"range_drop"}, "P2-4": {"trip_summary"}, "P2-5": {"battery_temp"},
    "P2-6": {"tire"}, "P2-7": {"adas_events"}, "P2-8": {"overview"}, "P2-9": {"signal_lookup"}, "P2-10": {"out_of_scope"},
}


def outcome(p):
    if p.get("refuse"):
        return "out_of_scope"
    if p["intent"] == "unknown" or p.get("status", "ok").startswith("clarify"):
        return "unclear"
    return p["intent"]


def run(a, qs, golds):
    ok = wrong = unclear = 0
    ms, miss = [], []
    for q, gold in zip(qs, golds):
        t = time.perf_counter()
        p = a.refine(vr.parse_query(q), q, nlu=True)
        ms.append((time.perf_counter() - t) * 1000)
        o = outcome(p)
        g = gold if isinstance(gold, set) else {gold}
        if "vague" in g:
            g = g | {"unclear"}
        if o in g:
            ok += 1
        elif o == "unclear":
            unclear += 1
            miss.append((q[:60], sorted(g), "unclear"))
        else:
            wrong += 1
            miss.append((q[:60], sorted(g), o))
    return {"correct": ok, "unclear": unclear, "wrong": wrong, "n": len(qs), "ms_p50": round(st.median(ms)),
            "ms_p95": round(sorted(ms)[int(0.95 * (len(ms) - 1))]), "miss": miss}


def main():
    models = sys.argv[1:] or ["qwen2.5:1.5b"]
    items = json.loads((HERE / "independent_questions.json").read_text(encoding="utf-8"))["items"]
    dev_q, dev_g = [q for q, _ in nlu_eval.SET], [g for _, g in nlu_eval.SET]
    ind_q, ind_g = [it["text"] for it in items], [IND_GOLD[it["id"]] for it in items]
    a = vr.Assistant()
    res = {}
    for m in models:
        a._nlu_model, a._nlu_threads = m, 2
        for _ in a.ollama_stream(m, "Reply OK.", "OK?", num_thread=2, num_predict=3):
            pass
        for mode in ("off", "fallback", "first"):
            a.nlu_mode = mode
            a._form_system = None
            for name, qs, gs in (("DEV36", dev_q, dev_g), ("IND20", ind_q, ind_g)):
                r = run(a, qs, gs)
                res[f"{m}|{mode}|{name}"] = r
                print(f"{m:14s} {mode:9s} {name:6s} correct {r['correct']:>2}/{r['n']}  unclear {r['unclear']:>2}  "
                      f"WRONG {r['wrong']:>2}   p50 {r['ms_p50']:>5} ms  p95 {r['ms_p95']:>5} ms", flush=True)
            if mode == "off":
                continue
        a.nlu_mode = "off"
    (HERE / "results" / "slm_parse_eval.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
