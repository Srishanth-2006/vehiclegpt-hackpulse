"""Held-out test built from REAL public data (never used for training): same item format as set4_100.json.
  python -I build_real_test.py -> real_test.json
  - MASSIVE English, 'test' partition only: everyday voice-assistant requests that are not about this car (expected: out_of_scope).
  - NHTSA owner complaints (real owners' words) for tires and driver-assist, taken from complaints whose text hash % 5 == 0
    (a later training round may use the other four fifths). Third-person narratives are turned into first person by simple rules
    and followed by 'Can you check what is going on?', so they are statements plus an ask, not natural questions.
Expected routes: tire complaints -> tire; lane departure / forward collision / cruise (speed control) -> adas_events."""
import hashlib
import json
import random
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUB = HERE / "public_data"
RNG = random.Random(17)
OOS_SCEN = {"calendar", "play", "qa", "email", "iot", "general", "weather", "transport", "lists", "news", "recommendation",
            "datetime", "social", "alarm", "music", "audio", "takeaway", "cooking"}
CARWORDS = re.compile(r"\b(battery|tire|tyre|charge|charging|range|fault|engine|speed|odometer|coolant|voltage|lane|cruise|"
                      r"brake|vehicle|car|drive|driving|mileage|fuel|petrol|gas)\b", re.I)


def massive():
    rows = [json.loads(line) for line in open(PUB / "massive" / "en-US.jsonl", encoding="utf-8")]
    pool = [r["utt"] for r in rows if r["partition"] == "test" and r["scenario"] in OOS_SCEN and not CARWORDS.search(r["utt"])]
    return RNG.sample(pool, 150)


def first_person(s):
    s = re.sub(r"^The contact (?:owns|owned) an? [^.]*\.\s*", "", s.strip())
    s = re.sub(r"The contact(?:'s| stated that| stated| mentioned that| indicated that)\s*", "", s, flags=re.I)
    s = re.sub(r"\bThe contact\b", "I", s)
    s = re.sub(r"\bthe contact\b", "I", s)
    s = re.sub(r"\bthe vehicle\b", "my car", s, flags=re.I)
    s = re.sub(r"\*[A-Z]{2}\b", "", s)
    sents = re.split(r"(?<=[.!?])\s+", s.strip())
    return " ".join(sents[:2])[:230].strip()


def nhtsa():
    rows = json.loads((PUB / "nhtsa" / "ev_complaints.json").read_text(encoding="utf-8"))
    out = {"tire": [], "adas_events": []}
    for r in rows:
        comp, text = (r.get("components") or "").upper(), r.get("summary") or ""
        if len(text) < 80 or int(hashlib.md5(text.encode("utf-8")).hexdigest(), 16) % 5 != 0:
            continue
        topic = "tire" if "TIRES" in comp else "adas_events" if re.search(r"LANE DEPARTURE|FORWARD COLLISION|SPEED CONTROL", comp) else None
        if topic:
            fp = first_person(text)
            if len(fp) > 40:
                out[topic].append(fp)
    return {k: RNG.sample(v, min(60, len(v))) for k, v in out.items()}


def main():
    items = []
    for i, u in enumerate(massive(), 1):
        items.append({"id": f"M-{i:03d}", "cat": "massive_not_car", "text": u, "gold": ["out_of_scope"]})
    for topic, texts in nhtsa().items():
        for i, t in enumerate(texts, 1):
            items.append({"id": f"N-{topic[:4]}-{i:02d}", "cat": f"nhtsa_{topic}", "text": t + " Can you check what's going on?",
                          "gold": ["tire"] if topic == "tire" else ["adas_events", "overview", "dtc_list", "before_warning"]})
    note = ("Real public data, held out from training. massive_not_car: 150 MASSIVE test-partition requests (not about a car), "
            "expected out_of_scope. nhtsa_*: owners' complaint text rewritten to first person + 'Can you check what's going on?'; "
            "tire complaints expect tire; driver-assist complaints expect adas_events (overview/dtc_list/before_warning also accepted).")
    (HERE / "real_test.json").write_text(json.dumps({"_note": note, "items": items}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(items), {c: sum(1 for x in items if x["cat"] == c) for c in {x["cat"] for x in items}})
    for x in items[150:153] + items[-2:]:
        print("  ", x["id"], x["text"][:160])


main()
