"""Build the training set: seeds + programmatic variants + model paraphrases, minus anything too close to an evaluation question.
  python build_train.py   -> data/train.json, data/eval_texts.json, data/train_stats.txt
Evaluation texts (never trained on): dev20, fresh24, fresh2, set3, the independent question set (IND20), follow-up dialogue turns.
A training line is dropped if its embedding cosine to any evaluation text or evaluation piece is >= DEDUP."""
import json
import random
import re
from pathlib import Path

import numpy as np

import pip3
import vehicle_rag as vr
from train_seeds import SEEDS

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
P2 = pip3.P2
DEDUP = 0.88
RNG = random.Random(20261016)

PREFIX = ["hey, ", "ok so ", "quick question: ", "um, ", "bro ", "please, ", "listen, ", "hi there. ", "", "", ""]
CONTEXT = ["It's freezing today. ", "I'm about to head out. ", "I just got in the car. ", "We're on the highway. ", "Long day. ",
           "Rainy morning. ", "My kid is in the back. ", "I'm running late. "]
SUFFIX = [" thanks", " please", " asap", " if you can", "", "", ""]


def period_of(t):
    t = t.lower()
    if re.search(r"\btoday\b|this morning|tonight", t):
        return "today"
    if "yesterday" in t:
        return "yesterday"
    if re.search(r"last 24 hours|past day|last night", t):
        return "last_24_hours"
    if re.search(r"two weeks|14 days|fortnight|few weeks|last two weeks", t):
        return "last_14_days"
    if re.search(r"this month|last month|past month|30 days|this past month", t):
        return "last_30_days"
    if re.search(r"this week|last week|past week|seven days|7 days|few days|weekend", t):
        return "last_7_days"
    return "unspecified"


def typo(t):
    ws = t.split()
    idx = [i for i, w in enumerate(ws) if len(w) > 4 and w.isalpha()]
    if not idx:
        return t
    i = RNG.choice(idx)
    w = ws[i]
    j = RNG.randrange(1, len(w) - 2)
    ws[i] = w[:j] + w[j + 1] + w[j] + w[j + 2:] if RNG.random() < 0.5 else w[:j] + w[j + 1:]
    return " ".join(ws)


def variants(text, topic, n):
    out = set()
    for _ in range(n * 3):
        t = text
        r = RNG.random()
        if r < 0.45:
            t = RNG.choice(PREFIX) + t
        elif r < 0.7 and topic != "unclear":
            t = RNG.choice(CONTEXT) + t
        if RNG.random() < 0.4:
            t = t + RNG.choice(SUFFIX)
        if RNG.random() < 0.3:
            t = typo(t)
        if RNG.random() < 0.3:
            t = re.sub(r"[?.!,]", "", t).lower()
        elif RNG.random() < 0.3:
            t = t[0].upper() + t[1:] + ("?" if not t.endswith("?") else "")
        t = t.strip()
        if t != text:
            out.add(t)
        if len(out) >= n:
            break
    return list(out)


def eval_texts():
    d = json.loads((P2 / "wave_dev20.json").read_text(encoding="utf-8"))["items"]
    f = json.loads((P2 / "wave_questions.json").read_text(encoding="utf-8"))
    g = json.loads((P2 / "wave_questions2.json").read_text(encoding="utf-8"))
    s3 = json.loads((HERE / "set3.json").read_text(encoding="utf-8"))
    ind = json.loads((P2 / "independent_questions.json").read_text(encoding="utf-8"))["items"]
    texts = [x["text"] for x in d + f["fresh"] + g["fresh2"] + s3["items"] + ind]
    for dl in f["dialogues"] + g["dialogues2"]:
        texts += dl["turns"]
    texts += [t[0] for dl in s3["dialogues"] for t in dl["turns"]]
    pieces = set(texts)
    for t in texts:
        for s in re.split(r"(?<=[.!?])\s+|,\s*(?:and |or )?", t):
            if len(s) > 12:
                pieces.add(s)
    return texts, sorted(pieces)


def main():
    a = vr.Assistant()
    emb = lambda xs: a.embedder.encode(list(xs), normalize_embeddings=True, show_progress_bar=False, batch_size=64)  # noqa: E731
    rows = []
    sid = 0
    for topic, lines in SEEDS.items():
        for ln in lines:
            sensor, stat = "none", "none"
            if "#" in ln:
                ln, meta = ln.split("#")
                sensor, stat = meta.split("|")
            sid += 1
            base = dict(topic=topic, sensor=sensor, stat=stat, seed=sid)
            rows.append(dict(base, text=ln, origin="seed", period=period_of(ln)))
            for v in variants(ln, topic, 3):
                rows.append(dict(base, text=v, origin="aug", period=period_of(v)))
    seed_id = {}
    for r in rows:
        seed_id.setdefault(r["text"], r["seed"])
    para = []
    pf = DATA / "para.json"
    if pf.exists():
        src_of = {}
        for topic, lines in SEEDS.items():
            for ln in lines:
                src_of[ln.split("#")[0]] = (topic, seed_id.get(ln.split("#")[0]))
        BAD = re.compile(r"^(of course|sure|certainly|ah,|i'll|i will|let's|okay,? (sure|let)|absolutely|alright,? (sure|let))", re.I)
        for p in json.loads(pf.read_text(encoding="utf-8")):
            if BAD.match(p["text"]) or len(p["text"]) > 2.2 * len(p["src"]) + 40:
                continue                                    # the model answered or rambled instead of rewriting
            if p["src"] in src_of:
                topic, s = src_of[p["src"]]
                para.append(dict(topic=topic, sensor="none", stat="none", seed=s, text=p["text"], origin="para", period=period_of(p["text"])))
                for v in variants(p["text"], topic, 1):
                    para.append(dict(topic=topic, sensor="none", stat="none", seed=s, text=v, origin="para_aug", period=period_of(v)))
    rows += para
    etexts, epieces = eval_texts()
    E = emb(epieces)
    T = emb([r["text"] for r in rows])
    sims = (T @ E.T).max(axis=1)
    keep = [r for r, s in zip(rows, sims) if s < DEDUP]
    dropped = [(r["text"], round(float(s), 2)) for r, s in zip(rows, sims) if s >= DEDUP]
    seen, final = set(), []
    for r in keep:
        k = re.sub(r"\W+", " ", r["text"].lower()).strip()
        if k not in seen:
            seen.add(k)
            final.append(r)
    DATA.mkdir(exist_ok=True)
    (DATA / "train.json").write_text(json.dumps(final, ensure_ascii=False, indent=0), encoding="utf-8")
    (DATA / "eval_texts.json").write_text(json.dumps(etexts, ensure_ascii=False), encoding="utf-8")
    cnt = {}
    for r in final:
        cnt.setdefault(r["topic"], {}).setdefault(r["origin"], 0)
        cnt[r["topic"]][r["origin"]] += 1
    lines = [f"training rows {len(final)} (before dedup {len(rows)}, dropped as too close to an evaluation question {len(dropped)}, exact duplicates {len(keep) - len(final)})",
             f"dedup threshold cosine >= {DEDUP} against {len(epieces)} evaluation texts/pieces"]
    lines += [f"{t:18s} {c}" for t, c in cnt.items()]
    lines += ["", "dropped examples (text, max cosine):"] + [str(x) for x in dropped[:40]]
    (DATA / "train_stats.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:22]))


main()
