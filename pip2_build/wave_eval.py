"""Wave check: dev20 + fresh24 + dialogues (+ fresh2 + dialogues2 when wave_questions2.json exists), deterministic path
(verified answers only), optionally with the SLM as reader.

  python wave_eval.py NAME [--mode off|fallback|first] [--model qwen2.5:1.5b] [--sets dev20,fresh,dialogues,fresh2,dialogues2]
Writes results/waves_NAME.json (raw) and results/waves_NAME.txt (readable, for grading by hand).
Each question is asked in a fresh conversation through `converse`, exactly as typed. Nothing here tunes anything.
"""
import json
import statistics as st
import sys
import time
from pathlib import Path

import vehicle_rag as vr

HERE = Path(__file__).parent
ROUTED = ("dev20", "fresh", "fresh2")
DIALOGUES = ("dialogues", "dialogues2")


def outcome(p):
    if p.get("status") == "no_data":
        return "no_data"
    if p.get("refuse"):
        return "out_of_scope"
    if p["intent"] == "unknown" or p.get("status", "ok").startswith("clarify"):
        return "unclear"
    return p["intent"]


def load_sets():
    fresh = json.loads((HERE / "wave_questions.json").read_text(encoding="utf-8"))
    dev = json.loads((HERE / "wave_dev20.json").read_text(encoding="utf-8"))
    sets = {"dev20": dev["items"], "fresh": fresh["fresh"], "dialogues": fresh["dialogues"]}
    f2 = HERE / "wave_questions2.json"
    if f2.exists():
        d2 = json.loads(f2.read_text(encoding="utf-8"))
        sets["fresh2"], sets["dialogues2"] = d2["fresh2"], d2["dialogues2"]
    return sets


def main():
    args = sys.argv[1:]
    name = args[0]
    opt = {args[i]: args[i + 1] for i in range(1, len(args) - 1, 2) if args[i].startswith("--")}
    mode, model = opt.get("--mode", "off"), opt.get("--model")
    sets = load_sets()
    wanted = [s for s in opt.get("--sets", "dev20,fresh,dialogues,fresh2,dialogues2").split(",") if s in sets]
    a = vr.Assistant()
    if hasattr(a, "nlu_mode"):
        a.nlu_mode = mode
        a._nlu_model, a._nlu_threads = (model if mode != "off" else None), 2
    if model and mode != "off":
        a._form_system = None
        for _ in a.ollama_stream(model, "Reply OK.", "OK?", num_thread=2, num_predict=3):
            pass
    use_nlu = mode != "off"
    out, lines = {}, []

    def w(s=""):
        lines.append(s)

    for sname in wanted:
        rows = []
        if sname in ROUTED:
            for it in sets[sname]:
                q = it["text"]
                t0 = time.perf_counter()
                try:
                    p = a.refine(vr.parse_query(q), q, nlu=use_nlu)
                except TypeError:             # code from before the reader existed has no `nlu` argument
                    p = a.refine(vr.parse_query(q), q)
                route_ms = (time.perf_counter() - t0) * 1000
                o = outcome(p)
                gold = set(it["gold"])
                verdict = "correct" if o in gold else ("unclear" if o == "unclear" else "WRONG")
                t = a.converse(f"{name}-{it['id']}", q, model=(model if use_nlu else None), num_thread=2, ai=False)
                rows.append({"id": it["id"], "text": q, "expect": it["expect"], "gold": sorted(gold), "route": o,
                             "route_verdict": verdict, "route_ms": round(route_ms), "status": t.get("status"),
                             "path": t.get("path"), "intent": t.get("intent"), "answer": t.get("answer"),
                             "turn_ms": round(t.get("turn_ms", 0))})
            c = sum(r["route_verdict"] == "correct" for r in rows)
            u = sum(r["route_verdict"] == "unclear" for r in rows)
            x = sum(r["route_verdict"] == "WRONG" for r in rows)
            tm = [r["turn_ms"] for r in rows]
            w(f"[{sname}] whole-message routing: correct {c}/{len(rows)}, unclear {u}, WRONG {x} | turn median {st.median(tm):.0f} ms, "
              f"p95 {sorted(tm)[int(0.95 * (len(tm) - 1))]} ms, max {max(tm)} ms, over 2 s: {sum(v > 2000 for v in tm)}")
        else:
            for it in sets[sname]:
                sid = f"{name}-{it['id']}"
                turns = []
                for tx in it["turns"]:
                    t = a.converse(sid, tx, model=(model if use_nlu else None), num_thread=2, ai=False)
                    turns.append({"user": tx, "answer": t.get("answer"), "intent": t.get("intent"), "path": t.get("path"),
                                  "status": t.get("status"), "turn_ms": round(t.get("turn_ms", 0))})
                rows.append({"id": it["id"], "expect": it["expect"], "turns": turns})
        out[sname] = rows
    Path(HERE / "results").mkdir(exist_ok=True)
    Path(HERE / "results" / f"waves_{name}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")

    def cut(s, n=520):
        s = " ".join(str(s).split())
        return s if len(s) <= n else s[:n] + " ..."

    for sname in ROUTED:
        for r in out.get(sname, []):
            w("=" * 100)
            w(f"[{r['id']}] {r['text']}")
            w(f"   EXPECT: {r['expect']}   | gold: {r['gold']}")
            w(f"   route={r['route']} ({r['route_verdict']}) | intent={r['intent']} path={r['path']} status={r['status']} | {r['turn_ms']} ms")
            w(f"   ANSWER: {cut(r['answer'])}")
    for dname in DIALOGUES:
        for r in out.get(dname, []):
            w("=" * 100)
            w(f"[{r['id']}]  expect: {r['expect']}")
            for tn in r["turns"]:
                w(f"   USER: {tn['user']}")
                w(f"   ASSIST: {cut(tn['answer'], 420)}   [{tn['intent']}/{tn['path']}/{tn['status']}]")
    Path(HERE / "results" / f"waves_{name}.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(l for l in lines if l.startswith("[")))
    print("written results/waves_%s.json and .txt" % name)


if __name__ == "__main__":
    main()
