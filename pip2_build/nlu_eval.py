"""Which small model should give the 'second opinion' on uncertain questions: accuracy and latency.

  python nlu_eval.py model1 model2 ...
A separate, hand-labelled set of 36 colloquial questions NOT used when writing the prompt or the rules (written by me, so
it is a development set, not an independent one). Output: results/nlu_eval.json
"""
import json
import statistics as st
import sys
import time
from pathlib import Path

import vehicle_rag as vr

HERE = Path(__file__).parent
SET = [
    ("my range is way lower than it used to be", "range_drop"), ("how come i dont get as many miles per charge anymore", "range_drop"),
    ("is the winter making my car worse", "range_drop"), ("why's it guzzling so much juice lately", "range_drop"),
    ("the heater is killing my distance isnt it", "range_drop"),
    ("anything odd with the car this week", "overview"), ("is the car good to go for a road trip", "overview"),
    ("a light flashed on the dash earlier what was that", "overview"), ("give me a quick health check", "overview"),
    ("how did my commute go this week", "trip_summary"), ("how many miles did i do last week", "trip_summary"),
    ("sum up my drives for me", "trip_summary"),
    ("is the battery running hot", "battery_temp"), ("you feel like you are cooking inside", "battery_temp"),
    ("how warm did the pack get yesterday", "battery_temp"),
    ("why did the warning come on at the highway", "before_warning"), ("what led to the overheating alert", "before_warning"),
    ("did cruise assist quit on me", "adas_events"), ("lane keeping keeps switching off whats up", "adas_events"),
    ("are my tyres okay", "tire"), ("one of the wheels looks soft", "tire"),
    ("any error codes stored", "dtc_list"), ("what codes has it thrown", "dtc_list"),
    ("is the little battery fine", "low_voltage"), ("is the auxiliary battery weak", "low_voltage"),
    ("how worn out is the main battery", "soh"), ("has the battery lost capacity", "soh"),
    ("is it worse in town or on the motorway", "compare_city_hwy"),
    ("which day did the efficiency fall off", "drop_date"),
    ("what is the top speed i reached", "signal_lookup"), ("what's the odometer say", "signal_lookup"),
    ("play something upbeat", "out_of_scope"), ("find me a pizza place nearby", "out_of_scope"),
    ("whats the weather going to be like", "out_of_scope"), ("who won the game last night", "out_of_scope"),
    ("the thing with the stuff", "vague"),
]


def main():
    models = sys.argv[1:] or ["qwen2.5:0.5b", "qwen2.5:1.5b"]
    a = vr.Assistant()
    out = {}
    for m in models:
        a._nlu_model, a._nlu_threads = m, 2
        for _ in a.ollama_stream(m, "Reply OK.", "OK?", num_thread=2, num_predict=3):
            pass
        ok, ms, miss = 0, [], []
        for q, gold in SET:
            t = time.perf_counter()
            lab = a._slm_label(q)
            ms.append((time.perf_counter() - t) * 1000)
            if lab == gold:
                ok += 1
            else:
                miss.append((q, gold, lab))
        out[m] = {"accuracy": ok / len(SET), "n": len(SET), "ms_p50": st.median(ms), "ms_p95": sorted(ms)[int(0.95 * (len(ms) - 1))],
                  "misses": miss}
        print(f"{m:16s} accuracy {ok}/{len(SET)} = {ok/len(SET):.0%}   p50 {st.median(ms):.0f} ms   p95 {sorted(ms)[int(0.95*(len(ms)-1))]:.0f} ms")
        for q, g, l in miss:
            print(f"      miss: {q!r}: gold={g} got={l}")
    (HERE / "results" / "nlu_eval.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
