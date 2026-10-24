"""Wave 1, point 3: keep the model (and its prompt cache) loaded, and a warm_up() that pays the cold-start cost at start-up.

Measured before the change (2026-10-16): the first question-reader call after a model load took 15-30 s because the model
had to read its whole instruction text once; the model server also unloaded the model after 15 minutes of silence.
"""
from pathlib import Path

HERE = Path(__file__).parent


def edit(path, pairs):
    raw = Path(path).read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert a in s, (str(path), a[:80])
        s = s.replace(a, b, 1)
    if crlf:
        s = s.replace("\n", "\r\n")
    Path(path).write_bytes(s.encode("utf-8"))


edit(HERE / "vehicle_rag.py", [
    ('''NLU_SOFT = 0.68   # only a weak classifier guess (below this similarity) gets a second opinion from the SLM''',
     '''NLU_SOFT = 0.68   # only a weak classifier guess (below this similarity) gets a second opinion from the SLM
KEEP_ALIVE = os.environ.get("VEHICLE_KEEP_ALIVE", "60m")   # how long the model server keeps the model and its prompt cache
try:
    KEEP_ALIVE = int(KEEP_ALIVE)      # "-1" keeps the model loaded for good (the model server wants a number then)
except ValueError:
    pass'''),
    ('''body = {"model": model, "stream": True, "keep_alive": "15m",''',
     '''body = {"model": model, "stream": True, "keep_alive": KEEP_ALIVE,'''),
    ('''    @classmethod
    def ollama_chat(cls, model, system, user, num_thread=None, num_predict=110, host="http://localhost:11434"):''',
     '''    def warm_up(self, model, num_thread=None, reader=None):
        """Load the model and prime the prompt prefixes that the first user question would otherwise pay for: a cold
        model must read its whole instruction text once (15-30 s for the question reader on a small board). Call it
        once at start-up. Returns the time spent in ms."""
        t0 = time.perf_counter()
        self._nlu_model, self._nlu_threads = model, num_thread
        for _ in self.ollama_stream(model, "Reply OK.", "OK?", num_thread=num_thread, num_predict=1):
            pass
        sys_p, user_p = self.make_prompt_compact("Why did my range drop?", "Energy use per km changed +5%.", [])
        for _ in self.ollama_stream(model, sys_p, user_p, num_thread=num_thread, num_predict=1):
            pass                                                         # the explanation prompt's fixed prefix
        mode = getattr(self, "nlu_mode", None) or NLU_MODE
        if (reader if reader is not None else mode in ("fallback", "first", "verify")) and slm_parser.reader_allowed(model):
            slm_parser.parse(self, "How is my car doing this week?")     # the question reader's fixed instruction text
        return (time.perf_counter() - t0) * 1000

    @classmethod
    def ollama_chat(cls, model, system, user, num_thread=None, num_predict=110, host="http://localhost:11434"):'''),
])

edit(HERE / "pi_benchmark.py", [
    ('''    if model:
        for _ in a.ollama_stream(model, "Reply OK.", "OK?", num_thread=args.threads, num_predict=3):
            pass
    me_ready, srv_ready = total_rss()''',
     '''    if model:
        result["warm_up_ms"] = round(a.warm_up(model, num_thread=args.threads))   # model load + prompt prefixes
    me_ready, srv_ready = total_rss()'''),
])
print("patched W1a")
