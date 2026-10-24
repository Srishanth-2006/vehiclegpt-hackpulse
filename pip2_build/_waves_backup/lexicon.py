"""Concept lexicon: maps everyday phrases to concepts (signals, topics) and spots aggregate words.

Matching order (cheapest first): exact phrase -> fuzzy string match (typos) -> embedding similarity over short
word windows. The SLM is never involved; vectors only drive this matching step.
"""
import difflib
import re
from pathlib import Path

import numpy as np
import yaml

FUZZY_MIN = 0.84      # difflib ratio for typo matches
EMBED_MIN = 0.80      # cosine similarity for embedding matches (short phrases)
TOKEN_MIN = 0.80      # per-word similarity for fuzzy matches
FUNCTION_WORDS = {"how", "is", "the", "a", "an", "of", "in", "my", "i", "was", "it", "did", "do", "to", "at"}
ALLOWED_COLUMNS = {"speed_kmh", "soc_pct", "batt_temp_c", "batt_current_a", "hvac_kw", "ambient_c", "tire_psi",
                   "v12", "cell_delta_mv", "coolant_flow_lpm", "regen_kw", "soh_pct", "odometer_km", "est_range_km"}


def _rx(phrase):
    return re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)")


class Lexicon:
    def __init__(self, path, embedder=None):
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        self._validate(d)
        self.signals = d["signals"]
        self.topics = d.get("topics", {})
        self.aggregates = d["aggregates"]
        self.domain_words = set(d.get("domain_words", []))
        self.no_data = {k: v for k, v in d.get("no_data", {}).items()}
        self._nd_rx = [(k, v["label"], _rx(ph.lower())) for k, v in self.no_data.items() for ph in v["phrases"]]
        for name, s in self.signals.items():
            if s["column"] not in ALLOWED_COLUMNS:
                raise ValueError(f"lexicon signal {name!r} uses non-whitelisted column {s['column']!r}")
        self.entries = []  # (concept, kind, phrase, regex)
        for name, s in self.signals.items():
            for ph in s["phrases"]:
                self.entries.append((name, "signal", ph.lower(), _rx(ph.lower())))
        for name, t in self.topics.items():
            for ph in t["phrases"]:
                self.entries.append((name, "topic", ph.lower(), _rx(ph.lower())))
        self._agg_rx = [(agg, ph, _rx(ph)) for agg, phs in self.aggregates.items() for ph in phs]
        self.embedder = embedder
        self.vecs = None
        if embedder is not None and self.entries:
            self.vecs = embedder.encode([e[2] for e in self.entries], normalize_embeddings=True,
                                        show_progress_bar=False).astype("float32")

    @staticmethod
    def _validate(d):
        """Fail loudly if the file is incomplete (an edit once silently deleted a whole section)."""
        required = {"aggregates": 4, "signals": 10, "topics": 6, "no_data": 3, "domain_words": 10}
        for key, minimum in required.items():
            if key not in d or not d[key] or len(d[key]) < minimum:
                raise ValueError(f"lexicon: section {key!r} missing or too small (need >= {minimum})")
        for name, sig in d["signals"].items():
            for field in ("column", "unit", "label", "aggregates", "phrases"):
                if field not in sig or not sig[field]:
                    raise ValueError(f"lexicon: signal {name!r} lacks {field!r}")
        for name, nd in d["no_data"].items():
            if not nd.get("phrases"):
                raise ValueError(f"lexicon: no_data {name!r} has no phrases")

    # -------------------------------------------------------------- aggregates
    def aggregate(self, ql):
        """Longest matching aggregate phrase wins; None if there is none."""
        best = None
        verb_mean = bool(re.search(r"(?<!\w)means?\W*$", ql) or re.search(r"(?<!\w)(does|do|did|what)\b.*(?<!\w)mean", ql))
        for agg, ph, rx in self._agg_rx:
            if ph == "mean" and verb_mean:
                continue
            if rx.search(ql) and (best is None or len(ph) > best[1]):
                best = (agg, len(ph))
        return best[0] if best else None

    def no_data_match(self, ql):
        """Label of a known-but-unavailable data type mentioned in the question, or None."""
        for _, label, rx in self._nd_rx:
            if rx.search(ql):
                return label
        return None

    # ----------------------------------------------------------------- domain
    def in_domain(self, ql):
        toks = set(re.findall(r"[a-z0-9]+", ql))
        return bool(toks & self.domain_words)

    # ----------------------------------------------------------------- match
    def match(self, ql, use_embeddings=True):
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

        def put(concept, kind, score, method, phrase):
            cur = found.get((concept, kind))
            if cur is None or score > cur["score"]:
                found[(concept, kind)] = dict(concept=concept, kind=kind, score=float(score), method=method, phrase=phrase)

        for concept, kind, ph, rx in self.entries:
            if rx.search(ql):
                put(concept, kind, 1.0, "exact", ph)
        toks = re.findall(r"[a-z0-9]+", ql)
        # typos: compare windows of the same token length as the phrase
        for concept, kind, ph, _ in self.entries:
            if (concept, kind) in found:
                continue
            ptoks = ph.split()
            n = len(ptoks)
            if len(ph) < 6 or n > len(toks):
                continue
            for i in range(len(toks) - n + 1):
                wt = toks[i:i + n]
                # every content word must match its counterpart on its own (so "how healthy is the battery"
                # cannot fuzzy-match "how warm is the battery" just because the function words agree)
                ok = True
                for a_, b_ in zip(wt, ptoks):
                    if b_ in FUNCTION_WORDS:
                        continue
                    if a_ != b_ and difflib.SequenceMatcher(None, a_, b_).ratio() < TOKEN_MIN:
                        ok = False
                        break
                if not ok:
                    continue
                r = difflib.SequenceMatcher(None, " ".join(wt), ph).ratio()
                if r >= FUZZY_MIN:
                    put(concept, kind, r, "fuzzy", ph)
                    break
        if use_embeddings and self.vecs is not None and not any(v["kind"] == "signal" for v in found.values()):
            wins = set()
            for n in (2, 3, 4):
                for i in range(len(toks) - n + 1):
                    wins.add(" ".join(toks[i:i + n]))
            wins = sorted(wins)[:28]
            if wins:
                wv = self.embedder.encode(wins, normalize_embeddings=True, show_progress_bar=False).astype("float32")
                sims = wv @ self.vecs.T
                for j, (concept, kind, ph, _) in enumerate(self.entries):
                    s = float(sims[:, j].max())
                    if s >= EMBED_MIN:
                        put(concept, kind, s, "embed", ph)
        return sorted(found.values(), key=lambda m: -m["score"])
