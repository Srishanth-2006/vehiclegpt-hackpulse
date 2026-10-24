"""Training set v2 = v1 rows + 'no_data' seeds + public data (MASSIVE train partition, CLINC150, NHTSA complaints), minus anything
too close (embedding cosine >= 0.88) to ANY evaluation text: the earlier test sets, the 100 pasted questions (set4_100.json) and the
real-data test (real_test.json). The MASSIVE test partition and the NHTSA complaints with hash % 5 == 0 are never used here.
  python build_train2.py -> data/train2.json, data/train2_stats.txt"""
import hashlib
import json
import random
import re
from pathlib import Path

import numpy as np

import pip3
import vehicle_rag as vr
from gen_para import ask as para_ask
from train_seeds_nodata import NODATA

HERE = Path(__file__).resolve().parent
DATA, PUB, P2 = HERE / "data", HERE / "public_data", pip3.P2
DEDUP = 0.88
RNG = random.Random(20261017)
OOS_SCEN = {"calendar", "play", "qa", "email", "iot", "general", "weather", "transport", "lists", "news", "recommendation",
            "datetime", "social", "alarm", "music", "audio", "takeaway", "cooking"}
CARWORDS = re.compile(r"\b(battery|tire|tyre|charge|charging|range|fault|engine|speed|odometer|coolant|voltage|lane|cruise|"
                      r"brake|vehicle|car|drive|driving|mileage|fuel|petrol|gas)\b", re.I)
PREFIX = ["hey, ", "ok so ", "quick question: ", "um, ", "bro ", "please, ", "listen, ", "hi there. ", "", "", ""]
CONTEXT = ["It's freezing today. ", "I'm about to head out. ", "I just got in the car. ", "We're on the highway. ", "Long day. "]
SUFFIX = [" thanks", " please", " asap", " if you can", "", "", ""]
STYLES = ["casual and slangy, the way a tired person talks, maybe one small typo",
          "longer and chatty: first a short remark about the situation, then the same request"]


def period_of(t):
    t = t.lower()
    if re.search(r"\btoday\b|this morning|tonight", t):
        return "today"
    if "yesterday" in t:
        return "yesterday"
    if re.search(r"last 24 hours|past day|last night", t):
        return "last_24_hours"
    if re.search(r"two weeks|14 days|fortnight|few weeks", t):
        return "last_14_days"
    if re.search(r"this month|last month|past month|30 days", t):
        return "last_30_days"
    if re.search(r"this week|last week|past week|seven days|7 days|few days|weekend", t):
        return "last_7_days"
    return "unspecified"


def variants(text, n):
    out = set()
    for _ in range(n * 3):
        t = text
        r = RNG.random()
        if r < 0.45:
            t = RNG.choice(PREFIX) + t
        elif r < 0.7:
            t = RNG.choice(CONTEXT) + t
        if RNG.random() < 0.4:
            t += RNG.choice(SUFFIX)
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


def first_person(s):
    s = re.sub(r"^The contact (?:owns|owned) an? [^.]*\.\s*", "", s.strip())
    s = re.sub(r"The contact(?:'s| stated that| stated| mentioned that| indicated that)\s*", "", s, flags=re.I)
    s = re.sub(r"\b[Tt]he contact\b", "I", s)
    s = re.sub(r"\bthe vehicle\b", "my car", s, flags=re.I)
    s = re.sub(r"\*[A-Z]{2}\b", "", s)
    return " ".join(re.split(r"(?<=[.!?])\s+", s.strip())[:2])[:230].strip()


def main():
    rows = [dict(r, seed=r["seed"]) for r in json.loads((DATA / "train.json").read_text(encoding="utf-8"))]
    sid = 10000

    def add(text, topic, origin, sensor="none", stat="none", seed=None):
        rows.append(dict(text=text, topic=topic, sensor=sensor, stat=stat, period=period_of(text), origin=origin,
                         seed=sid if seed is None else seed))

    # 1. no_data seeds, variants and model paraphrases
    for lines in NODATA.values():
        for ln in lines:
            sid += 1
            add(ln, "no_data", "nd_seed")
            for v in variants(ln, 3):
                add(v, "no_data", "nd_aug")
            for st in STYLES:
                p = para_ask(ln, st)
                if p and not re.match(r"(?i)(of course|sure|certainly|i'll|i will|let's)", p) and len(p) <= 2.2 * len(ln) + 40:
                    add(p, "no_data", "nd_para")
    # 2. MASSIVE train partition: everyday requests that are not about the car
    ms = [json.loads(line) for line in open(PUB / "massive" / "en-US.jsonl", encoding="utf-8")]
    pool = [r["utt"] for r in ms if r["partition"] == "train" and r["scenario"] in OOS_SCEN and not CARWORDS.search(r["utt"])]
    for u in RNG.sample(pool, 600):
        sid += 1
        add(u, "out_of_scope", "massive")
    # 3. CLINC150: out-of-scope questions, and its tire-pressure questions
    cl = json.loads((PUB / "clinc" / "data_full.json").read_text(encoding="utf-8"))
    for t, _ in cl["oos_train"] + cl["oos_val"]:
        sid += 1
        add(t, "out_of_scope", "clinc")
    for t, intent in cl["train"]:
        if intent == "tire_pressure":
            sid += 1
            add(t, "tire", "clinc")
    # 4. NHTSA owner complaints (the 4/5 not used by the test), first person + a varied closing question
    nh = json.loads((PUB / "nhtsa" / "ev_complaints.json").read_text(encoding="utf-8"))
    tail = ["Why is this happening?", "Is something wrong with my car?", "What does this mean?", ""]
    got = {"tire": [], "adas_events": []}
    for r in nh:
        comp, text = (r.get("components") or "").upper(), r.get("summary") or ""
        if len(text) < 80 or int(hashlib.md5(text.encode("utf-8")).hexdigest(), 16) % 5 == 0:
            continue
        topic = "tire" if "TIRES" in comp else "adas_events" if re.search(r"LANE DEPARTURE|FORWARD COLLISION|SPEED CONTROL", comp) else None
        fp = first_person(text) if topic else ""
        if len(fp) > 40:
            got[topic].append(fp)
    for topic, texts in got.items():
        for t in RNG.sample(texts, min(len(texts), 36 if topic == "tire" else 150)):
            sid += 1
            add((t + " " + RNG.choice(tail)).strip(), topic, "nhtsa")
    # 5. remove anything too close to an evaluation text, and exact duplicates
    f = json.loads((P2 / "wave_questions.json").read_text(encoding="utf-8"))
    g = json.loads((P2 / "wave_questions2.json").read_text(encoding="utf-8"))
    s3 = json.loads((HERE / "set3.json").read_text(encoding="utf-8"))
    texts = [x["text"] for x in json.loads((P2 / "wave_dev20.json").read_text(encoding="utf-8"))["items"] + f["fresh"] + g["fresh2"]
             + s3["items"] + json.loads((P2 / "independent_questions.json").read_text(encoding="utf-8"))["items"]
             + json.loads((HERE / "set4_100.json").read_text(encoding="utf-8"))["items"]
             + json.loads((HERE / "real_test.json").read_text(encoding="utf-8"))["items"]]
    for dl in f["dialogues"] + g["dialogues2"]:
        texts += dl["turns"]
    texts += [t[0] for dl in s3["dialogues"] for t in dl["turns"]]
    pieces = set(texts)
    for t in texts:
        for sn in re.split(r"(?<=[.!?])\s+|,\s*(?:and |or )?", t):
            if len(sn) > 12:
                pieces.add(sn)
    a = vr.Assistant()
    emb = lambda xs: a.embedder.encode(list(xs), normalize_embeddings=True, show_progress_bar=False, batch_size=64)  # noqa: E731
    E = emb(sorted(pieces))
    T = emb([r["text"] for r in rows])
    sims = (T @ E.T).max(axis=1)
    keep = [r for r, sm in zip(rows, sims) if sm < DEDUP]
    dropped = [(r["text"][:70], r["origin"], round(float(sm), 2)) for r, sm in zip(rows, sims) if sm >= DEDUP]
    seen, final = set(), []
    for r in keep:
        k = re.sub(r"\W+", " ", r["text"].lower()).strip()
        if k not in seen:
            seen.add(k)
            final.append(r)
    (DATA / "train2.json").write_text(json.dumps(final, ensure_ascii=False, indent=0), encoding="utf-8")
    cnt = {}
    for r in final:
        cnt.setdefault(r["topic"], {}).setdefault(r["origin"], 0)
        cnt[r["topic"]][r["origin"]] += 1
    drop_by = {}
    for d in dropped:
        drop_by[d[1]] = drop_by.get(d[1], 0) + 1
    out = [f"v2 rows {len(final)} (candidates {len(rows)}; dropped as too close to a test text {len(dropped)} by origin {drop_by}; exact duplicates {len(keep) - len(final)})",
           f"dedup: cosine >= {DEDUP} against {len(pieces)} evaluation texts and pieces"]
    out += [f"{t:18s} {c}" for t, c in cnt.items()]
    out += ["", "dropped examples (text, origin, cosine):"] + [str(d) for d in dropped[:30]]
    (DATA / "train2_stats.txt").write_text(chr(10).join(out), encoding="utf-8")
    print(chr(10).join(out[:20]))


main()
