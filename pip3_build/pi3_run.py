"""PIP3 on the target board: memory, speed and accuracy in one run (same command on the PC and on the Raspberry Pi).

  python pi3_run.py --reader vehicle-reader-v2b --threads 2 [--questions 60] --out result.json
  python pi3_run.py --reader none --out result.json         # rules and views only, no reader model

Asks the whole PIP3 (front end -> verified answer -> wording layer) a fixed mix of questions and records, per question, the time to the
complete answer and whether the small reader model was needed. Also records peak RAM (this process + the model server),
start-up time, CPU temperature / throttling, and how many answers were right, asked back or wrong against accepted answers fixed in advance.
Run pinned and capped like the earlier Pi tests, for example:   taskset -c 0,1 python pi3_run.py ..."""
import argparse
import json
import os
import random
import statistics as st
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("PYTHONWARNINGS", "ignore")
import pi_benchmark as pb  # noqa: E402  (platform, memory and temperature helpers shared with the earlier Pi tests)

NEUTRAL = ("unclear", "no_data", "out_of_scope")


def load_questions():
    items = []
    for f in ("set4_100.json", "set5_40.json", "set6_standalone.json"):
        items += [(x["id"], x["text"], x["gold"]) for x in json.loads((HERE / f).read_text(encoding="utf-8"))["items"]]
    real = json.loads((HERE / "real_test.json").read_text(encoding="utf-8"))["items"]
    items += [(x["id"], x["text"], x["gold"]) for x in real if x["cat"] == "massive_not_car"][:40]
    items += [(x["id"], x["text"], x["gold"]) for x in real if x["cat"].startswith("nhtsa")][:30]
    random.Random(1).shuffle(items)                          # fixed order: a quick run still covers every kind of question
    return items


def verdict(routes, gold):
    conf = [r for r in routes if r != "unclear"]
    if any(r in gold for r in conf) and not [r for r in conf if r not in gold and r not in NEUTRAL]:
        return "correct"
    return "asked" if not conf else "WRONG"



def loaded_model_mb(reader):
    """What the model server says it holds for this reader (name matched with or without ':latest')."""
    try:
        import urllib.request
        d = json.loads(urllib.request.urlopen("http://localhost:11434/api/ps", timeout=3).read())
        want = reader.split(":")[0]
        tot = sum(m.get("size", 0) for m in d.get("models", []) if (m.get("name") or m.get("model") or "").split(":")[0] == want)
        vram = sum(m.get("size_vram", 0) for m in d.get("models", []) if (m.get("name") or m.get("model") or "").split(":")[0] == want)
        return max(0.0, (tot - vram) / 2 ** 20)
    except Exception:  # noqa: BLE001
        return 0.0


def system_used_mb():
    """Whole-machine memory in use (MemTotal - MemAvailable), covers every process including the model server."""
    try:
        kv = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}
        return (kv["MemTotal"] - kv["MemAvailable"]) / 1024
    except Exception:  # noqa: BLE001
        return 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reader", default="vehicle-reader-v2b", help="Ollama model name of the question reader, or 'none'")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--questions", type=int, default=0, help="limit the number of questions (0 = all)")
    ap.add_argument("--out", default="pi3_result.json")
    args = ap.parse_args()
    reader = None if args.reader.lower() == "none" else args.reader

    result = {"args": vars(args), "platform": pb.platform_info(), "pi_before": pb.pi_state()}
    t0 = time.perf_counter()
    import pip3
    import pip3_app
    import vehicle_rag as vr
    from pip3 import Router3

    a = vr.Assistant()
    router = Router3(a, mentor=reader)
    if reader:
        pip3.use_v2(a, router)
    router.use_gate = router.use_cues = router.use_rules = True
    app = pip3_app.PIP3(a, router)
    result["startup_s"] = round(time.perf_counter() - t0, 1)

    warm = None
    if reader:
        t1 = time.perf_counter()
        for _ in a.ollama_stream(reader, "Reply OK.", "OK?", num_thread=args.threads, num_predict=3):
            pass
        warm = round((time.perf_counter() - t1) * 1000)       # first call after loading the model: the cold-start cost
        a._nlu_threads = args.threads
    result["reader_load_ms"] = warm
    me_ready, srv_ready = pb.total_rss()
    in_ram = round(loaded_model_mb(reader)) if reader else 0
    sys_base = system_used_mb()
    base_model = max(srv_ready, in_ram)
    result["ram_ready_mb"] = {"assistant": round(me_ready), "model_server_process": round(srv_ready), "model_in_ram_per_server": in_ram,
                              "total": round(me_ready + base_model)}
    peak = {"v": me_ready + base_model, "sys": system_used_mb(), "model": in_ram}
    stop = threading.Event()

    def sampler():
        while not stop.is_set():
            m, s = pb.total_rss()
            cur_model = loaded_model_mb(reader) if reader else 0
            peak["model"] = max(peak["model"], cur_model)
            peak["v"] = max(peak["v"], m + max(s, base_model, cur_model))
            peak["sys"] = max(peak["sys"], system_used_mb())
            time.sleep(0.5)
    th = threading.Thread(target=sampler, daemon=True)
    th.start()

    qs = load_questions()
    if args.questions:
        qs = qs[:args.questions]
    rows = []
    for qid, text, gold in qs:
        t = time.perf_counter()
        out = app.ask(text)
        ms = (time.perf_counter() - t) * 1000
        rows.append({"id": qid, "q": text, "ms": round(ms), "reader_used": out["slm_ms"] > 0, "reader_ms": round(out["slm_ms"]),
                     "routes": out["routes"], "verdict": verdict(out["routes"], set(gold)), "answer": out["answer"][:300]})
    stop.set()
    th.join(timeout=1)

    allms = [r["ms"] for r in rows]
    fast = [r["ms"] for r in rows if not r["reader_used"]]
    slow = [r["ms"] for r in rows if r["reader_used"]]
    cnt = {k: sum(r["verdict"] == k for r in rows) for k in ("correct", "asked", "WRONG")}
    result["questions"] = len(rows)
    result["accuracy"] = cnt
    result["all_ms"] = {"p50": round(st.median(allms)), "p95": round(pb.pct(allms, 95)), "max": max(allms),
                        "under_2s": round(sum(v <= 2000 for v in allms) / len(allms), 3)}
    result["without_reader_ms"] = {"n": len(fast), "p50": round(st.median(fast)) if fast else None,
                                   "p95": round(pb.pct(fast, 95)) if fast else None,
                                   "under_2s": round(sum(v <= 2000 for v in fast) / len(fast), 3) if fast else None}
    result["with_reader_ms"] = {"n": len(slow), "p50": round(st.median(slow)) if slow else None,
                                "p95": round(pb.pct(slow, 95)) if slow else None,
                                "under_2s": round(sum(v <= 2000 for v in slow) / len(slow), 3) if slow else None}
    result["ram_peak_mb"] = round(peak["v"])
    result["model_server_ram_mb"] = round(peak["model"])
    result["system_used_peak_mb"] = round(peak["sys"])
    result["system_used_baseline_mb"] = round(sys_base)
    result["within_2gb"] = peak["v"] <= 2048
    result["pi_after"] = pb.pi_state()
    Path(args.out).write_text(json.dumps({**result, "rows": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
