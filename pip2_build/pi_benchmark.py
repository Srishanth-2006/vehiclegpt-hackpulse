"""Hardware benchmark: run on the target board (Raspberry Pi) and on this PC with the same command.

  python pi_benchmark.py --model qwen2.5:1.5b --threads 2 [--no-ai] [--questions 40] [--out pi_results.json]

Measures, in one run, the numbers the case study asks about:
  * RAM: resident memory of this process and of the model server (Ollama) at idle and at peak, and the sum
  * latency: time to the FIRST (verified) answer, and to the final AI-rewritten answer, p50 / p95, share under 2 s
  * start-up: time from launch to the first answer being possible
  * CPU temperature and throttling flags before and after (Raspberry Pi: vcgencmd), because a throttled board
    produces numbers that look slow for the wrong reason
  * the platform (CPU model, core count, total RAM, OS) so the result states what it was measured on
Pin the run to the cores you want to claim, e.g. on the Pi:   taskset -c 0,1 python pi_benchmark.py --threads 2
Cap the memory you want to claim, e.g.:   systemd-run --scope -p MemoryMax=2G python pi_benchmark.py ...
"""
import argparse
import json
import os
import platform
import re
import shutil
import statistics as st
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
os.environ.setdefault("PYTHONWARNINGS", "ignore")


def rss_mb(pid):
    try:
        import psutil
        return psutil.Process(pid).memory_info().rss / 2 ** 20
    except Exception:  # noqa: BLE001
        try:
            for line in open(f"/proc/{pid}/status"):
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
        except Exception:  # noqa: BLE001
            return None
    return None


def ollama_pids():
    pids = []
    try:
        import psutil
        for p in psutil.process_iter(["pid", "name"]):
            if "ollama" in (p.info["name"] or "").lower():
                pids.append(p.info["pid"])
    except Exception:  # noqa: BLE001
        out = subprocess.run(["pgrep", "-f", "ollama"], capture_output=True, text=True).stdout.split()
        pids = [int(x) for x in out]
    return pids


def total_rss(include_model_server=True):
    me = rss_mb(os.getpid()) or 0.0
    srv = sum((rss_mb(p) or 0.0) for p in ollama_pids()) if include_model_server else 0.0
    return me, srv


def model_loaded_mb(host="http://localhost:11434", only=None):
    """What the model server itself says it holds (weights + KV cache), split into system RAM and GPU memory.
    Needed because memory-mapped weights may not show up in a process RSS.
    With `only`, just that model is counted; any other resident model (the server keeps one for 15 minutes after
    use) is reported separately, so one case's model can no longer inflate the next case's memory figure."""
    try:
        import urllib.request
        d = json.loads(urllib.request.urlopen(host + "/api/ps", timeout=3).read())
        models = d.get("models", [])
        mine = [m for m in models if only is None or only in (m.get("name"), m.get("model"))]
        others = [m for m in models if m not in mine]
        tot = sum(m.get("size", 0) for m in mine) / 2 ** 20
        vram = sum(m.get("size_vram", 0) for m in mine) / 2 ** 20
        other = sum(m.get("size", 0) for m in others) / 2 ** 20
        return round(tot), round(vram), round(other)
    except Exception:  # noqa: BLE001
        return None, None, None


def pi_state():
    out = {}
    for key, cmd in (("temp", ["vcgencmd", "measure_temp"]), ("throttled", ["vcgencmd", "get_throttled"])):
        try:
            out[key] = subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout.strip()
        except Exception:  # noqa: BLE001
            out[key] = None
    try:
        out["cpu_mhz"] = subprocess.run(["vcgencmd", "measure_clock", "arm"], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:  # noqa: BLE001
        out["cpu_mhz"] = None
    return out


def platform_info():
    info = {"machine": platform.machine(), "system": platform.platform(), "python": platform.python_version(),
            "cores_visible": os.cpu_count()}
    try:
        info["cores_allowed"] = len(os.sched_getaffinity(0))
    except Exception:  # noqa: BLE001
        info["cores_allowed"] = None
    try:
        txt = Path("/proc/cpuinfo").read_text()
        m = re.search(r"(Model|model name|Hardware)\s*:\s*(.+)", txt)
        info["cpu"] = m.group(2).strip() if m else None
        info["cpu_part"] = sorted(set(re.findall(r"CPU part\s*:\s*(\S+)", txt)))
        mem = re.search(r"MemTotal:\s+(\d+) kB", Path("/proc/meminfo").read_text())
        info["ram_total_mb"] = int(mem.group(1)) // 1024 if mem else None
    except Exception:  # noqa: BLE001
        try:
            import psutil
            info["ram_total_mb"] = psutil.virtual_memory().total // 2 ** 20
        except Exception:  # noqa: BLE001
            info["ram_total_mb"] = None
        info["cpu"] = platform.processor()
    return info


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))] if v else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.environ.get("VEHICLE_MODEL", "qwen2.5:0.5b"))
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--no-ai", action="store_true", help="measure the deterministic path only")
    ap.add_argument("--questions", type=int, default=0, help="limit the number of questions (0 = all)")
    ap.add_argument("--out", default="pi_results.json")
    args = ap.parse_args()

    result = {"args": vars(args), "platform": platform_info(), "pi_before": pi_state(),
              "nlu_mode": os.environ.get("VEHICLE_NLU_MODE", "off")}
    t0 = time.perf_counter()
    import vehicle_rag as vr
    import speed_eval

    a = vr.Assistant()
    startup_s = time.perf_counter() - t0
    me_idle, srv_idle = total_rss(include_model_server=False)
    result["startup_s"] = round(startup_s, 1)
    result["ram_idle_mb"] = {"assistant": round(me_idle), "model_server": None}

    model = None if args.no_ai else args.model
    if model:
        for _ in a.ollama_stream(model, "Reply OK.", "OK?", num_thread=args.threads, num_predict=3):
            pass
    me_ready, srv_ready = total_rss()
    loaded, vram, other = model_loaded_mb(only=model) if model else (None, None, None)
    in_ram = max(0, (loaded or 0) - (vram or 0))     # memory of the model under test that sits in system RAM
    result["model_loaded_mb"] = {"reported_by_server": loaded, "in_gpu_memory": vram, "in_system_ram": in_ram,
                                 "other_models_resident": other}
    if other:
        result["note"] = (f"another model ({other} MB) was still loaded on the server; it is NOT included in the totals. "
                          "Run `ollama stop <name>` between cases for the cleanest measurement.")
    result["ram_ready_mb"] = {"assistant": round(me_ready), "model_server_process": round(srv_ready),
                              "model_in_ram_per_server": in_ram,
                              "total": round(me_ready + max(srv_ready, in_ram))}
    base_model = max(srv_ready, in_ram)

    peak = {"v": me_ready + base_model}
    stop = threading.Event()

    def sampler():
        while not stop.is_set():
            m, s = total_rss()
            peak["v"] = max(peak["v"], m + max(s, base_model))
            time.sleep(0.2)
    th = threading.Thread(target=sampler, daemon=True)
    th.start()

    qs = [q for q, _ in speed_eval.question_set()]
    if args.questions:
        qs = qs[:args.questions]
    rows = []
    for q in qs:
        r = a.answer(q, model=model, use_cache=False, num_thread=args.threads)
        rows.append({"q": q, "path": r["path"], "ai": r["ai_used"], "first_ms": r["verified_ms"], "final_ms": r["total_ms"],
                     "verify": r.get("verify")})
    stop.set()
    th.join(timeout=1)

    first = [x["first_ms"] for x in rows]
    final = [x["final_ms"] for x in rows]
    ai = [x for x in rows if x["ai"]]
    result["questions"] = len(rows)
    result["first_answer_ms"] = {"p50": round(st.median(first), 1), "p95": round(pct(first, 95), 1),
                                 "under_2s": round(sum(v <= 2000 for v in first) / len(first), 3)}
    result["final_answer_ms"] = {"p50": round(st.median(final), 1), "p95": round(pct(final, 95), 1),
                                 "under_2s": round(sum(v <= 2000 for v in final) / len(final), 3)}
    result["ai_answers"] = {"n": len(ai), "p50_ms": round(st.median(x["final_ms"] for x in ai), 1) if ai else None,
                            "p95_ms": round(pct([x["final_ms"] for x in ai], 95), 1) if ai else None}
    result["ram_peak_mb"] = round(peak["v"])
    result["within_2gb"] = peak["v"] <= 2048
    result["pi_after"] = pi_state()
    Path(args.out).write_text(json.dumps({**result, "rows": rows}, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
