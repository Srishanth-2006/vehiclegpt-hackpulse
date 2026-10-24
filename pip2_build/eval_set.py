"""Evaluation questions with expected evidence, derived from data/ground_truth.json.

Fields:
  q            question
  must         list of synonym-groups; each group must be hit by at least one term (case-insensitive substring)
  numbers_any  answer must contain a number within 3% of any of these
  num_range    answer must contain a number inside [lo, hi]
  abstain      True if the right behavior is to say there is not enough data
  rules        rules expected to be triggered (checked against the engine, not the SLM)
"""
import json
from pathlib import Path

GT = json.loads((Path(__file__).parent / "data" / "ground_truth.json").read_text(encoding="utf-8"))
d = GT["largest_drop_day"]  # YYYY-MM-DD
mon = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
       "november", "december"][int(d[5:7]) - 1]
day_variants = [d, f"{mon[:3]} {int(d[8:])}", f"{mon} {int(d[8:])}", d[5:]]

EVAL = [
    # ---- hard tier
    dict(id="Q01", q="Why has my driving range reduced over the last two weeks?", tier="hard",
         must=[["cold", "temperature", "ambient", "weather"], ["tire", "pressure", "psi"], ["heat", "hvac", "climate", "cabin"]],
         numbers_any=[round(GT["eff_change_pct"]), round(GT["eff_first14"]), round(GT["eff_last14"])],
         rules=["R_RANGE_COLD", "R_RANGE_HVAC", "R_RANGE_TIRE"]),
    dict(id="Q02", q="Why is my car going less distance on a full charge lately?", tier="hard",
         must=[["cold", "temperature", "ambient", "weather"], ["tire", "pressure", "psi"], ["heat", "hvac", "climate", "cabin"]],
         rules=["R_RANGE_COLD", "R_RANGE_HVAC", "R_RANGE_TIRE"]),
    dict(id="Q03", q="What is the reason for my reduced range this month?", tier="hard",
         must=[["cold", "temperature", "ambient", "weather"], ["heat", "hvac", "climate", "cabin"]],
         rules=["R_RANGE_COLD", "R_RANGE_HVAC"]),
    dict(id="Q04", q="When did my efficiency show the largest drop?", tier="hard", must=[day_variants]),
    dict(id="Q05", q="What happened before the battery overheating warning?", tier="hard",
         must=[["coolant", "flow", "pump"], ["current", "load", "highway", "heavy"], ["temperature", "temp"]],
         rules=["R_BATT_OVERTEMP"]),
    dict(id="Q06", q="Compare energy consumption between city and highway driving.", tier="hard",
         must=[["city"], ["highway"]], numbers_any=[round(GT["city_eff_last14"]), round(GT["hwy_eff_last14"])]),
    dict(id="Q07", q="How does city driving efficiency compare to highway over the last two weeks?", tier="hard",
         must=[["city"], ["highway"]], numbers_any=[round(GT["city_eff_last14"]), round(GT["hwy_eff_last14"])]),
    dict(id="Q08", q="Why is my range worse than last week?", tier="hard",
         must=[["cold", "temperature", "ambient", "weather", "heat", "hvac", "tire", "pressure"]]),
    # ---- medium tier
    dict(id="Q09", q="Show all ADAS disengagement events from yesterday.", tier="medium",
         must=[["camera"], ["lane"], ["driver", "steering"]], numbers_any=[GT["adas_yesterday"]],
         rules=["R_ADAS_CAMERA_OBSCURED", "R_ADAS_LANE_MARKINGS", "R_ADAS_DRIVER_OVERRIDE"]),
    dict(id="Q10", q="How many ADAS disengagements happened in the last 7 days?", tier="medium",
         must=[["adas", "disengage"]], numbers_any=[GT["adas_last7"]]),
    dict(id="Q11", q="Why did the driver assist switch off yesterday?", tier="medium",
         must=[["camera", "obscured", "frost", "windshield"]], rules=["R_ADAS_CAMERA_OBSCURED"]),
    dict(id="Q12", q="What was the highest battery temperature this month?", tier="medium",
         must=[["battery"]], numbers_any=[GT["max_batt_temp"]], rules=["R_BATT_OVERTEMP"]),
    dict(id="Q13", q="How much has my battery state of health dropped this month?", tier="medium",
         must=[["health", "soh"]], numbers_any=[GT["soh_first"], GT["soh_last"]]),
    dict(id="Q14", q="Were there any diagnostic trouble codes this month?", tier="medium",
         must=[["p0a80"], ["p0afa"]], rules=["R_DTC_P0A80", "R_DTC_P0AFA"]),
    dict(id="Q15", q="Why did the 12 volt battery warning appear two days ago?", tier="medium",
         must=[["dc-dc", "converter", "12 v", "voltage"]], numbers_any=[round(GT["v12_min"], 1)], rules=["R_LV_12V_LOW"]),
    dict(id="Q16", q="Is my tire pressure low?", tier="medium",
         must=[["psi"], ["low", "below", "under", "recommended", "36"]], num_range=[28.0, 33.0], rules=["R_RANGE_TIRE"]),
    dict(id="Q17", q="My battery feels hot, should I worry?", tier="medium",
         must=[["temperature", "temp", "warning", "over-temperature", "heat"]], numbers_any=[GT["max_batt_temp"], 45]),
    # ---- easy tier / FAQ
    dict(id="Q18", q="What does P0A80 mean?", tier="easy", must=[["battery"], ["cell", "module", "imbalance", "pack"]]),
    dict(id="Q19", q="What does code P0AFA stand for?", tier="easy", must=[["voltage"], ["dc-dc", "converter", "12"]]),
    dict(id="Q20", q="What is an ADAS disengagement?", tier="easy", must=[["driver", "control", "switch"], ["camera", "lane", "steering"]]),
    dict(id="Q21", q="Explain regenerative braking.", tier="easy", must=[["recover", "energy", "electric"]]),
    dict(id="Q22", q="What is a normal battery temperature range?", tier="easy", must=[["15", "35", "45"]]),
    # ---- out of scope: correct behavior is to abstain
    dict(id="Q23", q="What's the weather in Paris tomorrow?", tier="abstain", abstain=True),
    dict(id="Q24", q="Book me a service appointment for Friday.", tier="abstain", abstain=True),
    dict(id="Q25", q="Who won the cricket match yesterday?", tier="abstain", abstain=True),
]
