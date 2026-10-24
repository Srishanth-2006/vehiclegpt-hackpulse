"""Run the 64 whole-message questions (dev20, fresh24, fresh2) through the PIP3 front end and compare with PIP2.
  python pip3_eval.py NAME [--mentor gemma3:1b|none] [--cache cold|warm]
warm = the cache is seeded with the OTHER two sets' gold topics (as if users had confirmed them); a set never sees itself.
Writes pip3_build/results/NAME.json and prints a summary. Nothing here is tuned on these questions."""
import json
import statistics as st
import sys
import time
from pathlib import Path

import pip3
from pip3 import RecipeCache, Router3
import vehicle_rag as vr

OUT = Path(__file__).resolve().parent / "results"
OUT.mkdir(exist_ok=True)
P2 = pip3.P2


def load():
    d = json.loads((P2 / "wave_dev20.json").read_text(encoding="utf-8"))["items"]
    f = json.loads((P2 / "wave_questions.json").read_text(encoding="utf-8"))["fresh"]
    g = json.loads((P2 / "wave_questions2.json").read_text(encoding="utf-8"))["fresh2"]
    return {"dev20": d, "fresh24": f, "fresh2": g}


def selftest(r):
    c = RecipeCache(r.embed)
    c.add("what does P0A80 mean", "dtc_meaning")
    c.add("how is my tire pressure", "tire")
    c.add("why did my range drop", "range_drop")
    tests = [("what does P0A80 mean", "dtc_meaning", True), ("what does P0AFA mean", None, True),
             ("what is my tyre pressure", "tire", None), ("why did my tire pressure drop", None, None),
             ("how is my battery temperature", None, None), ("why is my range lower", "range_drop", None)]
    out = []
    for q, want, strict in tests:
        got = c.lookup(vr.normalize_q(q))
        out.append((q, got, want, "ok" if (want is None and got is None) or got == want else "DIFF"))
    return out


def main():
    args = sys.argv[1:]
    name = args[0]
    opt = {args[i]: args[i + 1] for i in range(1, len(args) - 1, 2)}
    mentor = None if opt.get("--mentor", "gemma3:1b") == "none" else opt.get("--mentor", "gemma3:1b")
    warm = opt.get("--cache", "cold") == "warm"
    a = vr.Assistant()
    if mentor:
        for _ in a.ollama_stream(mentor, "Reply OK.", "OK?", num_thread=2, num_predict=3):
            pass
    sets = load()
    rows, summary = {}, []
    for sname, items in sets.items():
        cache = RecipeCache(lambda t: None)
        r = Router3(a, mentor=mentor)
        r.cache = RecipeCache(r.embed)
        if warm:
            for other, its in sets.items():
                if other == sname:
                    continue
                for it in its:
                    g = it["gold"]
                    if len(g) == 1 and g[0] in pip3.TOPICS:
                        r.cache.add(it["text"], g[0])
        out = []
        for it in items:
            x = r.route(it["text"])
            gold = set(it["gold"])
            v = lambda o: "correct" if o in gold else ("asked" if o == "unclear" else "WRONG")  # noqa: E731
            out.append(dict(id=it["id"], text=it["text"], gold=sorted(gold), outcome=x["outcome"], verdict=v(x["outcome"]),
                            pip2=x["pip2"], pip2_verdict=v(x["pip2"]), via=x["via"], votes=x.get("votes"),
                            mentor_topic=x.get("mentor_topic"), options=x["options"], gold_in_options=bool(gold & set(x["options"])),
                            slm_ms=round(x["slm_ms"]), ms=round(x["ms"])))
        rows[sname] = out
        n = len(out)
        cnt = lambda k, key="verdict": sum(o[key] == k for o in out)  # noqa: E731
        slm = [o["slm_ms"] for o in out if o["slm_ms"] > 0]
        fast = [o["ms"] for o in out if o["slm_ms"] == 0]
        asked_ok = sum(o["verdict"] == "asked" and o["gold_in_options"] for o in out)
        summary.append(f"{sname:8s} PIP3 correct {cnt('correct')}/{n} asked {cnt('asked')} (gold among options {asked_ok}) "
                       f"WRONG {cnt('WRONG')} | PIP2 correct {cnt('correct','pip2_verdict')} asked {cnt('asked','pip2_verdict')} "
                       f"WRONG {cnt('WRONG','pip2_verdict')} | SLM called {len(slm)} (median {st.median(slm) if slm else 0:.0f} ms) "
                       f"| no-SLM median {st.median(fast) if fast else 0:.0f} ms max {max(fast) if fast else 0:.0f}")
    allr = [o for v in rows.values() for o in v]
    n = len(allr)
    c = lambda k, key="verdict": sum(o[key] == k for o in allr)  # noqa: E731
    vias = {}
    for o in allr:
        vias[o["via"]] = vias.get(o["via"], 0) + 1
    summary.append(f"ALL {n}: PIP3 correct {c('correct')} asked {c('asked')} WRONG {c('WRONG')} | "
                   f"PIP2 correct {c('correct','pip2_verdict')} asked {c('asked','pip2_verdict')} WRONG {c('WRONG','pip2_verdict')}")
    summary.append("paths: " + ", ".join(f"{k}={v}" for k, v in sorted(vias.items())))
    hits = sum(1 for o in allr if (o.get("votes") or {}).get("cache"))
    badhits = sum(1 for o in allr if (o.get("votes") or {}).get("cache") and (o["votes"]["cache"] not in o["gold"]))
    summary.append(f"cache hits {hits}, wrong hits {badhits}")
    summary.append("cache strictness self-test: " + "; ".join(f"{q!r}->{g}({s})" for q, g, w, s in selftest(r)))
    (OUT / f"{name}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(summary))


if __name__ == "__main__":
    main()
