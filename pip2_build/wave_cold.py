"""Cold-start check for the question reader (wave pass mark W1-F).

  python wave_cold.py [model]
Unloads the model, then times the first reader call (cold) and a second one (warm). If Assistant.warm_up exists, it unloads
again, runs warm_up(reader=True) and times the first reader call after it.
"""
import json
import sys
import time
import urllib.request

import slm_parser
import vehicle_rag as vr

MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5:1.5b"
HOST = "http://localhost:11434"


def unload(model):
    req = urllib.request.Request(HOST + "/api/generate", data=json.dumps({"model": model, "keep_alive": 0}).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=60).read()
    time.sleep(2)


def loaded():
    with urllib.request.urlopen(HOST + "/api/ps", timeout=10) as r:
        return [m["name"] for m in json.loads(r.read())["models"]]


def timed_parse(a, q):
    t = time.perf_counter()
    form = slm_parser.parse(a, q)
    return (time.perf_counter() - t), form


def main():
    a = vr.Assistant()
    a.nlu_mode, a._nlu_model, a._nlu_threads, a._form_system = "first", MODEL, 2, None
    unload(MODEL)
    print("loaded before cold test:", loaded())
    c, f = timed_parse(a, "why is my car going less distance than before")
    print(f"cold first reader call : {c:6.1f} s   form={f}")
    w, f = timed_parse(a, "is the battery getting too hot")
    print(f"second reader call     : {w:6.1f} s   form={f}")
    if hasattr(a, "warm_up"):
        unload(MODEL)
        a._form_system = None
        t = time.perf_counter()
        ms = a.warm_up(MODEL, num_thread=2, reader=True)
        print(f"warm_up(reader=True)   : {ms / 1000:6.1f} s (loaded: {loaded()})")
        c2, f = timed_parse(a, "why is my car going less distance than before")
        print(f"first reader call after warm_up: {c2:6.1f} s   form={f}")


if __name__ == "__main__":
    main()
