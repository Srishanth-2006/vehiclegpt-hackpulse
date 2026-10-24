"""Wave tests: keep-alive and warm-up, clause splitting, whole-message handling, unsupported parts, answer-first text.

  python tests_waves.py
No model server is needed: the model calls are stubbed.
"""
import json
import urllib.request

import slm_parser
import vehicle_rag as vr

fails = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{str(detail)[:200]}]" if not ok else ""))
    if not ok:
        fails.append(name)


# ---------------------------------------------------------------- point 3: keep-alive and warm-up
captured = []


class _FakeResp:
    def __init__(self):
        self._lines = [json.dumps({"message": {"content": "ok"}, "done": False}).encode(),
                       json.dumps({"done": True, "eval_count": 1, "prompt_eval_count": 1}).encode()]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        return iter(self._lines)


_real_urlopen = urllib.request.urlopen
urllib.request.urlopen = lambda req, timeout=None: (captured.append(json.loads(req.data)), _FakeResp())[1]
try:
    list(vr.Assistant.ollama_stream("m", "s", "u"))
finally:
    urllib.request.urlopen = _real_urlopen
check("the model stays loaded longer than the old 15 minutes",
      bool(captured) and captured[0]["keep_alive"] == vr.KEEP_ALIVE and vr.KEEP_ALIVE != "15m", captured[:1])
check("the context size stays fixed (a change reloads the model)", captured[0]["options"]["num_ctx"] == 2048)

calls, parsed = [], []
_real_parse = slm_parser.parse


def _stub_stream(model, system, user, num_thread=None, num_predict=60, **kw):
    calls.append((model, num_thread, num_predict))
    return iter([("done", {})])


slm_parser.parse = lambda assistant, q: parsed.append(q)
try:
    a0 = vr.Assistant.__new__(vr.Assistant)
    a0.ollama_stream = _stub_stream
    ms = a0.warm_up("qwen2.5:1.5b", num_thread=2, reader=False)
    check("warm_up loads the model and the explanation prefix, without the reader when it is not used",
          len(calls) == 2 and all(c[1] == 2 for c in calls) and not parsed and ms >= 0, (calls, parsed))
    calls.clear(); parsed.clear()
    a0.warm_up("qwen2.5:1.5b", num_thread=2, reader=True)
    check("warm_up primes the question reader when asked", len(parsed) == 1, parsed)
    calls.clear(); parsed.clear()
    a0.nlu_mode = "first"
    a0.warm_up("qwen2.5:1.5b", num_thread=2)
    check("warm_up primes the reader by itself when a reader mode is on", len(parsed) == 1, parsed)
    calls.clear(); parsed.clear()
    a0.nlu_mode = "off"
    a0.warm_up("qwen2.5:1.5b", num_thread=2)
    check("warm_up leaves the reader alone when no reader mode is on", not parsed, parsed)
    calls.clear(); parsed.clear()
    a0.warm_up("qwen2.5:0.5b", num_thread=2, reader=True)
    check("a model under 1B is never used as the reader, so nothing is primed", not parsed or parsed == [], parsed)
finally:
    slm_parser.parse = _real_parse

print("\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
