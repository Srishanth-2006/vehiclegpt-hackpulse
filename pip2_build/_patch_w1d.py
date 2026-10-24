"""Wave 1: the whole-message reading reads each piece of a message several times (kind of piece, topic, answer). Keep the
result of the embedding steps that only depend on the text, so a piece is embedded once: classify_intent, the lexicon's
embedding match and the retrieval query vector. Same answers, less repeated work."""
from pathlib import Path

HERE = Path(__file__).parent


def edit(path, pairs):
    raw = Path(path).read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert a in s, (str(path), a[:90])
        s = s.replace(a, b, 1)
    if crlf:
        s = s.replace("\n", "\r\n")
    Path(path).write_bytes(s.encode("utf-8"))


edit(HERE / "vehicle_rag.py", [
    ('''    def classify_intent(self, ql):
        if self.embedder is None:
            return "unknown", 0.0
        if self._proto is None:''',
     '''    def classify_intent(self, ql):
        if self.embedder is None:
            return "unknown", 0.0
        cache = self.__dict__.setdefault("_cls_cache", {})
        hit = cache.get(ql)
        if hit is not None:          # the same piece of text is read several times while one message is analysed
            self.last_top, self.last_margin = hit[2], hit[3]
            return hit[0], hit[1]
        if self._proto is None:'''),
    ('''        margin = float(best_s - (max(out_scope) if out_scope else 0.0))
        self.last_margin = margin
        return best_n, float(best_s)''',
     '''        margin = float(best_s - (max(out_scope) if out_scope else 0.0))
        self.last_margin = margin
        if len(cache) >= 1024:
            cache.pop(next(iter(cache)))
        cache[ql] = (best_n, float(best_s), self.last_top, margin)
        return best_n, float(best_s)'''),
    ('''        qvec = None
        if self.embedder is not None:
            qvec = self.embedder.encode(["Represent this sentence for searching relevant passages: " + normalize_q(question)],
                                        normalize_embeddings=True, show_progress_bar=False)[0].astype("float32")''',
     '''        qvec = None
        if self.embedder is not None:
            qcache = self.__dict__.setdefault("_qvec_cache", {})
            nq = normalize_q(question)
            qvec = qcache.get(nq)
            if qvec is None:
                qvec = self.embedder.encode(["Represent this sentence for searching relevant passages: " + nq],
                                            normalize_embeddings=True, show_progress_bar=False)[0].astype("float32")
                if len(qcache) >= 512:
                    qcache.pop(next(iter(qcache)))
                qcache[nq] = qvec'''),
])

edit(HERE / "lexicon.py", [
    ('''    def match(self, ql, use_embeddings=True):
        """Return concept matches sorted by score: [{concept, kind, score, method, phrase}, ...]."""
        found = {}
''',
     '''    def match(self, ql, use_embeddings=True):
        """Return concept matches sorted by score: [{concept, kind, score, method, phrase}, ...]."""
        cache = self.__dict__.setdefault("_match_cache", {})
        key = (ql, bool(use_embeddings), self.vecs is not None)
        hit = cache.get(key)
        if hit is not None:
            return [dict(m) for m in hit]
        res = self._match(ql, use_embeddings)
        if len(cache) >= 1024:
            cache.pop(next(iter(cache)))
        cache[key] = [dict(m) for m in res]
        return res

    def _match(self, ql, use_embeddings=True):
        found = {}
'''),
])
print("patched W1d")
