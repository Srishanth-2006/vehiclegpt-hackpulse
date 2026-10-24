"""Pi-review fixes: (1) a rewrite may not reassure when the verified facts contain a medium/high finding;
(2) the placeholder cause of the sequence rule never reaches a prompt or an answer."""
from pathlib import Path

HERE = Path(__file__).parent


def edit(path, pairs):
    raw = Path(path).read_text(encoding="utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert a in s, (str(path), a[:80])
        s = s.replace(a, b, 1)
    if crlf:
        s = s.replace("\n", "\r\n")
    Path(path).write_text(s, encoding="utf-8", newline="")


edit(HERE / "vehicle_rag.py", [
    # ---- constants
    ('''ALWAYS_REQUIRED = {"R_SEQ_BEFORE_WARNING"}''',
     '''ALWAYS_REQUIRED = {"R_SEQ_BEFORE_WARNING"}
# a rule whose "cause" is internal placeholder wording must never be shown to a user or given to a model
INTERNAL_CAUSE_RULES = {"R_SEQ_BEFORE_WARNING"}
# an all-clear phrase; an AI rewrite may not use one while the verified facts hold a medium/high finding
REASSURE_RE = re.compile(
    r"(?:working (?:properly|fine|normally|correctly|as (?:expected|intended))|"
    r"(?:is|are|seems?|looks?|appears?) (?:to be )?(?:fine|ok|okay|normal|healthy|good|in good (?:shape|condition))|"
    r"no (?:issues?|problems?|faults?|errors?|concerns?|abnormalit\\w+)|nothing (?:is )?(?:wrong|unusual|abnormal)|"
    r"all (?:good|clear|normal)|operating (?:normally|properly|correctly)|"
    r"within (?:the )?(?:normal|safe|expected) (?:range|limits?))", re.I)'''),
    # ---- internal causes are skipped when the cause list is assembled
    ('''        for rid in triggered:
            for c in self.rule_by_id[rid].get("causes", [])[:2]:''',
     '''        for rid in triggered:
            if rid in INTERNAL_CAUSE_RULES:
                continue
            for c in self.rule_by_id[rid].get("causes", [])[:2]:'''),
    # ---- the reassurance check
    ('''        if rule_by_id:
            bad += Assistant.causal_problems(ai_text, intent, rule_by_id)
        return bad''',
     '''        if rule_by_id:
            bad += Assistant.causal_problems(ai_text, intent, rule_by_id)
            m_ = REASSURE_RE.search(ai_text)
            if m_ and not REASSURE_RE.search(verified):
                sev = [(rule_by_id.get(r) or {}).get("severity") for r in (triggered or [])]
                if any(x in ("medium", "high") for x in sev):
                    bad.append("reassure:" + m_.group(0))     # "working properly" while the data shows a problem
        return bad'''),
    ('''            hard = [x for x in incomplete if x.startswith(("code:", "nodata", "cause:", "truncated"))]''',
     '''            hard = [x for x in incomplete if x.startswith(("code:", "nodata", "cause:", "truncated", "reassure:"))]'''),
])

edit(HERE / "tests_quality.py", [
    ('''print("\\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))''',
     '''# ---- reassurance: found by the Raspberry Pi review (the 0.5B model wrote "cooling is working properly")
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

print("\\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))'''),
])
print("patched; 0x08 in vehicle_rag.py:", (HERE / "vehicle_rag.py").read_bytes().count(b"\x08"))
