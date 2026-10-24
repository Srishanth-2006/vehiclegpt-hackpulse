"""Latency of the deterministic path (no SLM, no memory sampler): the 96-question set, two passes.

  python wave_speed.py NAME      -> results/waves_speed_NAME.json
Used for the wave pass mark 'median first answer at most 30 ms above the baseline' (same machine, same method, before and after).
"""
import json
import statistics as st
import sys
import time
from pathlib import Path

import speed_eval
import vehicle_rag as vr

HERE = Path(__file__).parent


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))]


def main():
    name = sys.argv[1]
    a = vr.Assistant()
    qs = [q for q, _ in speed_eval.question_set()]
    out = {}
    for n in (1, 2, 3):
        ms = []
        for q in qs:
            t = time.perf_counter()
            r = a.answer(q, model=None, use_cache=False)
            ms.append((time.perf_counter() - t) * 1000)
        out[f"pass{n}"] = {"n": len(ms), "p50": round(st.median(ms), 1), "p95": round(pct(ms, 95), 1), "max": round(max(ms), 1),
                           "over_2s": sum(v > 2000 for v in ms)}
        print(f"pass {n}: median {st.median(ms):.1f} ms, p95 {pct(ms, 95):.1f} ms, max {max(ms):.1f} ms, over 2 s: {sum(v > 2000 for v in ms)}")
    (HERE / "results" / f"waves_speed_{name}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
