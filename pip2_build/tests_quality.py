"""Issue 4 (answer quality) tests: sized split first, unexplained share stated, and the AI-rewrite completeness check.

  python tests_quality.py
Needs no SLM: the rewrites below are deliberately damaged copies of a verified answer.
"""
import vehicle_rag as vr

fails = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{detail}]" if not ok else ""))
    if not ok:
        fails.append(name)


a = vr.Assistant()
W = (vr.NOW - vr.timedelta(days=14), vr.NOW)
P = {"intent": "range_drop", "window": W, "window_explicit": True, "signal": None, "q": "why has my range dropped"}


def ctx(rec, base):
    return a.build_context(P, {"telemetry": {"recent": rec, "base": base}, "events": {"events": [], "findings": []},
                               "rules": [], "logs": []}, "hard")


# ---- B: the sized split leads, rule labels follow
base = {"eff": 150.0, "amb": 18.0, "hvac": 0.4, "psi": 36.0}
rec = {"eff": 186.0, "amb": 10.0, "hvac": 1.3, "psi": 31.5}   # +24%: cold 8 C, heater +0.9 kW, tires low
facts, causes, trig, explain = ctx(rec, base)
check("split is the first explanation line", explain and explain[0].startswith("Rough split"), explain[:1])
check("rule labels still present after the split", {"R_RANGE_COLD", "R_RANGE_HVAC"} <= set(trig), trig)
ans = a.template_answer(facts, causes, explain, trig)
check("split comes before rule wording in the final answer", ans.index("Rough split") < ans.index("Lower ambient") if "Lower ambient" in ans else True, ans[:200])

# ---- C: unexplained share stated only when it dominates
facts, _, _, explain = ctx({"eff": 186.0, "amb": 17.0, "hvac": 0.45, "psi": None}, {"eff": 150.0, "amb": 18.0, "hvac": 0.4, "psi": None})
check("large unexplained share is stated", any("not explained by these two factors" in x for x in explain), explain[:1])
facts, _, _, explain = ctx({"eff": 176.0, "amb": 10.0, "hvac": 1.3, "psi": None}, {"eff": 150.0, "amb": 18.0, "hvac": 0.4, "psi": None})
check("small unexplained share not over-stated", not any("not explained by these two factors" in x for x in explain), explain[:1])

# ---- A: completeness check on deliberately damaged rewrites
V = ("Energy use per km changed +24% (150 -> 186 Wh/km). Rough split of the +24% change: outside temperature about +6 points, "
     "heater/A-C about +11 points. Lower ambient temperature reduces range. Tire pressure is low at 31.5 PSI. "
     "DTC P0AFA (low 14 V power module voltage) was logged 2 time(s).")
F = ["Energy use per km changed +24% (150 -> 186 Wh/km)."]
T = ["R_RANGE_COLD", "R_RANGE_HVAC", "R_RANGE_TIRE", "R_DTC_P0AFA"]


def comp(ai, trig=T, facts=F, ver=V):
    return vr.Assistant.completeness(ai, ver, trig, facts)


good = ("Your range fell 24% because it is colder, the heater is working harder and the tire pressure is low; "
        "code P0AFA points to a low 12 V system voltage.")
check("complete rewrite passes", comp(good) == [], comp(good))
check("dropped tire cause is caught", any(x == "missing:R_RANGE_TIRE" for x in comp(
    "Your range fell 24%, mainly because it got colder and the heater is working harder.")))
check("dropped headline number is caught", any(x.startswith("headline") for x in comp(
    "Range is worse because it is colder, the heater is on and the tires are low.")))
check("fault code on the wrong system is caught", any("wrong system" in x for x in comp(
    "Range fell 24% (cold, heater, tire pressure). Code P0AFA means a cell imbalance in the battery pack.")))
check("invented fault code is caught", any(x.startswith("code:P0A80") for x in comp(
    "Range fell 24% (cold, heater, tire pressure). Code P0A80 was also logged.")))
check("false 'no information' is caught", "nodata" in comp(
    "Range fell 24% (cold, heater, tire pressure) but I have no information about the cause."))
check("rephrased synonyms still pass", comp(
    "Range is down about 24%: lower outside temperature, higher A/C load and under-inflated tyres (psi 31.5).") == [])

# ---- A2: soft problems are repaired from verified text, hard ones are not
cut = "Your range fell 24% because it got colder and the heater is working harder."
iss = comp(cut)
fixed, did = vr.Assistant.repair(cut, V, iss)
check("repair appends the dropped tire sentence", did and "Tire pressure is low at 31.5 PSI" in fixed, fixed[-120:])
check("repaired text now passes the check", vr.Assistant.completeness(fixed, V, T, F) == [], vr.Assistant.completeness(fixed, V, T, F))
nohead = "Range is worse because it is colder, the heater is on and the tire pressure is low."
fixed2, did2 = vr.Assistant.repair(nohead, V, comp(nohead))
check("repair restores the headline number", did2 and "+24%" in fixed2, fixed2[-120:])
check("hard problems are never 'repaired' into passing", vr.Assistant.repair(
    "Code P0A80 was logged.", V, ["code:P0A80 not in verified answer"])[1] is False)

# ---- question-aware: a trend question does not have to list every cause
trend = "The energy use per kilometre got worse by 24%."
check("trend question: causes not demanded", vr.Assistant.completeness(trend, V, T, F, "Energy usage per km, better or worse?") == [])
check("why question: causes demanded", any(x.startswith("missing") for x in vr.Assistant.completeness(trend, V, T, F, "Why did my range drop?")))
cool = "Sustained high discharge current made the coolant flow fall below 6 L/min."
check("coolant explanation counts for battery over-temperature",
      vr.Assistant.completeness(cool, "Battery over-temperature. Coolant flow fell to 4 L/min.", ["R_BATT_OVERTEMP"], [], "What caused the coolant problem?") == [])
seqv = "Battery over-temperature warning logged at 10:20. Coolant flow fell to 3.2 L/min. Average discharge current 150 A, average speed 105 km/h (highway, heavy load)."
check("sequence answer must keep the load context, even for a 'what happened' question",
      any(x.startswith("missing:R_SEQ_BEFORE_WARNING") for x in vr.Assistant.completeness(
          "The battery temperature rose and the coolant flow fell to 3.2 L/min.", seqv, ["R_SEQ_BEFORE_WARNING"], [], "What happened before the warning?")))
check("no cause terms in verified text -> nothing to require",
      vr.Assistant.completeness("Fine.", "Everything looks normal.", ["R_RANGE_TIRE"], []) == [])

# ---- reassurance: found by the Raspberry Pi review (the 0.5B model wrote "cooling is working properly")
RB = a.rule_by_id
VER = ("Battery over-temperature warning logged at 2026-09-26 15:27:10. Coolant flow fell from 8.4 L/min to 3.2 L/min. "
       "Average discharge current 77 A, average speed 98 km/h (highway, heavy load).")
TRIG = ["R_BATT_OVERTEMP", "R_SEQ_BEFORE_WARNING"]
iss = vr.Assistant.completeness("The battery cooling system is working properly.", VER, TRIG, [], "Is the battery cooling working properly?",
                                "before_warning", RB)
check("false all-clear is caught as a hard issue", any(x.startswith("reassure:") for x in iss), iss)
iss = vr.Assistant.completeness("Everything looks normal with the battery.", VER, TRIG, [], "How is the battery?", "overview", RB)
check("'looks normal' is also caught while a high finding exists", any(x.startswith("reassure:") for x in iss), iss)
iss = vr.Assistant.completeness("No fault codes were logged.", "No fault codes or battery/12 V warnings were logged between a and b.", [],
                                [], "Any faults?", "overview", RB)
check("a genuine all-clear is not blocked when nothing is triggered", not any(x.startswith("reassure:") for x in iss), iss)
iss = vr.Assistant.completeness("Cooling flow fell to 3.2 L/min, which is not normal.", VER, TRIG, [], "Is cooling ok?", "before_warning", RB)
check("a warning sentence containing 'not normal' is not mistaken for an all-clear",
      not any(x.startswith("reassure:") for x in iss), iss)
ans = a.answer("What happened before the battery overheating warning?", use_cache=False)
check("placeholder cause text never reaches the model or the user",
      not any("anchor event" in c for c in ans.get("causes", [])) and "anchor event" not in ans["answer"], ans.get("causes"))

# ---- event order: the warning comes after what led to it (found by the Pi review, 0.5B model)
SEQ_T = ["R_BATT_OVERTEMP", "R_SEQ_BEFORE_WARNING"]
SEQ_V = ("Battery over-temperature warning logged at 2026-09-26 15:27:10. In the 30 min before, battery temperature rose "
         "from 19.5 C to 46.2 C. Coolant flow fell from 8.4 L/min to 3.2 L/min. Average discharge current 77 A.")
def _order(txt):
    return [x for x in vr.Assistant.completeness(txt, SEQ_V, SEQ_T, [], "What happened before the warning?", "before_warning", RB)
            if x.startswith("order:")]
for bad_txt in ("The battery overheating warning occurred before the cooling-system fault and chain of changes.",
                "The battery overheating warning occurred before the event 15:12: COOLANT_FLOW_LOW.",
                "The coolant flow dropped after the warning was logged.",
                "Before the cooling fault, the warning occurred."):
    check("reversed order caught: " + bad_txt[:50], bool(_order(bad_txt)), _order(bad_txt))
for good_txt in ("Before the battery overheating warning, the coolant flow dropped from 8.4 to 3.2 L/min.",
                 "The warning occurred after the coolant flow fell.",
                 "The coolant flow dropped before the warning.",
                 "The battery temperature rose after the coolant flow fell, and then the warning was logged."):
    check("correct order not blocked: " + good_txt[:50], not _order(good_txt), _order(good_txt))
check("order check is limited to sequence answers",
      not [x for x in vr.Assistant.completeness("The warning occurred before the fault.", SEQ_V, ["R_RANGE_COLD"], [],
                                                "Why is my range low?", "range_drop", RB) if x.startswith("order:")])
check("the default model is the 0.5B", vr.DEFAULT_MODEL == "qwen2.5:0.5b", vr.DEFAULT_MODEL)

print("\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
