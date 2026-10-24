
import json, os, sys, time, statistics as st
os.chdir(sys.argv[3]); sys.path.insert(0, sys.argv[3])
import vehicle_rag as vr
a = vr.Assistant()
qs = json.load(open(sys.argv[1], encoding="utf-8"))
ms = []
for q in qs:
    t = time.perf_counter(); a.answer(q, model=None, ai=False, use_cache=False); ms.append((time.perf_counter() - t) * 1000)
print(json.dumps({"median": st.median(ms), "p95": sorted(ms)[int(0.95 * (len(ms) - 1))], "max": max(ms)}))
