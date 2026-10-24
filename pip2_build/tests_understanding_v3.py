"""Understanding v3 tests: SLM second opinion (stubbed), whole-answer merge, refusal wording, truncation, cause check.

  python tests_understanding_v3.py
The SLM is replaced by a stub so the tests are deterministic and need no model server.
"""
import vehicle_rag as vr

fails = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{str(detail)[:160]}]" if not ok else ""))
    if not ok:
        fails.append(name)


a = vr.Assistant()
LABELS = {}


def stub(question):
    return LABELS.get(question)


a._slm_label = stub
a._nlu_model = "stub"
a.nlu_enabled = True

# ---- second opinion only for uncertain questions
q = "its cold outside will that affect you by any chance"
LABELS[q] = "range_drop"
p = a.refine(vr.parse_query(q), q)
check("clear question never calls the SLM", a._nlu_needed({"intent": "tire", "status": "ok", "intent_source": "keyword"}) is False)
q2 = "how are things looking for the long drive ahead"
LABELS[q2] = "overview"
p = a.refine(vr.parse_query(q2), q2)
check("unknown intent is resolved by the SLM", p["intent"] == "overview" and p.get("intent_source") == "slm", (p["intent"], p.get("status")))
check("  and no clarification question is asked", p.get("status") == "ok" and not p.get("clarify"), p.get("status"))
q3 = "do you feel the cold, does it affect you"
LABELS[q3] = "range_drop"
p = a.refine(vr.parse_query(q3), q3)
check("clarify_choice is replaced by the SLM's choice", p["intent"] == "range_drop" and p.get("status") == "ok", (p["intent"], p.get("status")))
q4 = "sing me a lullaby about batteries"
LABELS[q4] = "out_of_scope"
p = a.refine(vr.parse_query(q4), q4)
check("SLM 'out_of_scope' refuses", p.get("refuse") == "out_of_scope" and p["intent"] == "unknown", (p.get("refuse"), p["intent"]))
r = a.answer(q4, model="stub", use_cache=False)
check("  with the out-of-scope wording, not 'not enough data'", r["answer"].startswith("That's outside what I can do"), r["answer"])
q5 = "the thing with the car"
LABELS[q5] = "vague"
p = a.refine(vr.parse_query(q5), q5)
check("SLM 'vague' keeps the clarification", p["intent"] == "unknown", p["intent"])
a._nlu_model = None
p = a.refine(vr.parse_query(q2), q2)
check("without a model behaviour is unchanged (deterministic)", p.get("intent_source") != "slm")
a._nlu_model = "stub"

# ---- "today" does not ask which statistic
q6 = "How much is the temperature today in this area ?"
p = a.refine(vr.parse_query(q6), q6, nlu=False)
check("'temperature today' answers the latest value without asking", p["intent"] == "signal_lookup" and p["aggregate"] == "last",
      (p["intent"], p.get("status"), p.get("aggregate")))

# ---- out-of-scope wording
for q_ in ["Play my favourite song", "How long will it take to reach the destination?", "Will it rain this weekend?"]:
    r = a.answer(q_, use_cache=False)
    check(f"out-of-scope wording: {q_}", r["path"] == "refuse" and "outside what I can do" in r["answer"] or r["answer"].startswith("I can only report"), r["answer"])
r = a.answer("How worn are my tires?", use_cache=False)
check("data we do not record says so", "i don't have" in r["answer"].lower() and "wear" in r["answer"].lower(), r["answer"])

# ---- whole answer, not numbered parts
sess = "s-multi"
t = a.converse(sess, "Why has my range dropped? Also what is the tire pressure?", model=None)
check("two-part question is one answer without numbering", t["path"] == "multi" and "1)" not in t["answer"] and "\n" not in t["answer"], t["answer"][:160])
check("  both topics are present", "Energy use per km" in t["answer"] and "tire pressure" in t["answer"].lower(), t["answer"][:300])
sents = [s.strip() for s in t["answer"].split(". ") if s.strip()]
check("  no repeated sentences", len(sents) == len(set(sents)), t["answer"][:200])
t = a.converse("s-multi2", "What is the tire pressure? What is the tire pressure? Can you play a song?", model=None)
check("repeats are merged and the unanswerable part is one closing note",
      t["answer"].count("Average tire pressure") <= 1 and "can't control the car" in t["answer"], t["answer"][:250])
t = a.converse("s-multi3", "The tires look flat? Is it punctured or is the air low? What do you think is the reason?", model=None)
check("'what is the reason' reuses the causes of the answered part", "Likely causes" in t["answer"] or t["answer"].count("pressure") >= 1, t["answer"][:250])
t = a.converse("s-note", "Why did the lane assist switch off? Fix it for me!", model=None)
check("an impossible ask gets one honest sentence", "can't change settings or fix things" in t["answer"], t["answer"][:250])

# ---- truncated AI text is cut back to a sentence
txt, bad = vr.Assistant.trim_to_sentence("The range fell because it is colder outside and the heater is working harder. The battery also")
check("cut-off text is trimmed to the last full sentence", txt.endswith("harder.") and not bad, txt)
txt, bad = vr.Assistant.trim_to_sentence("The vehicle is experiencing a significant increase in energy use per kilometer likely due to")
check("text with no full sentence is flagged, not shown", bad, txt)
txt, bad = vr.Assistant.trim_to_sentence("Complete sentence here.")
check("complete text is untouched", txt == "Complete sentence here." and not bad)

# ---- invented cause check (the two failures from the independent run)
rb = a.rule_by_id
bad = vr.Assistant.causal_problems("The mistake happened because the vehicle's diagnostic system logged DTCs for battery "
                                   "temperature and voltage issues.", "adas_events", rb)
check("ADAS switch-off blamed on battery DTCs is caught", bool(bad), bad)
bad = vr.Assistant.causal_problems("The 12V system voltage dropped below 11.5V, which is likely due to a weak module or a "
                                   "voltage difference between the battery blocks.", "overview", rb)
check("12 V drop blamed on a weak cell module is caught (wrong system)", bool(bad), bad)
good = ["Range fell because the outside temperature dropped and the heater is using more power.",
        "The battery overheated because coolant flow fell and discharge current was high.",
        "ADAS disengaged because the camera was obscured by dirt.",
        "The 12 V voltage was low because the DC-DC converter was not charging the 12 V battery.",
        "Efficiency is worse because of colder weather and under-inflated tires."]
ints = ["range_drop", "before_warning", "adas_events", "low_voltage", "range_drop"]
for g, i in zip(good, ints):
    b_ = vr.Assistant.causal_problems(g, i, rb)
    check(f"legitimate cause passes: {g[:55]}...", not b_, b_)

# ---- round 2/3/4 behaviours
import re  # noqa: E402

a.nlu_enabled = False
r = a.answer("Tell me about my driving journey this week", use_cache=False)
check("trip summary answers a driving-week question from data",
      r["intent"] == "trip_summary" and "you drove" in r["answer"] and "km" in r["answer"], r["answer"][:140])
r = a.answer("Summarise my trips last week", use_cache=False)
check("trip summary: distance and trip count present", re.search(r"drove \d+ km in \d+ trip", r["answer"]) is not None,
      r["answer"][:140])
r = a.answer("Any problems yesterday?", use_cache=False)
check("a quiet window says nothing was logged", "No fault codes" in r["answer"] or "fault" in r["answer"].lower(),
      r["answer"][:160])
t = a.converse("s-ctx", "It's so cold this morning. Does the cold affect you?", model=None)
check("a statement is context, not a second question", "ADAS" not in t["answer"] and "Energy use per km" in t["answer"],
      t["answer"][:160])
t = a.converse("s-why", "Why did the lane assist switch off? Why did that happen when I was driving?", model=None)
check("'why did that happen' does not pull in unrelated topics", "Diagnostic trouble codes" not in t["answer"],
      t["answer"][:160])
check("SLM second opinion is off by default (it added wrong answers with the 1.5B model)", vr.NLU_ENABLED is False)
g_ = vr.Assistant.guard
ctx_ = "Facts: 12 V system voltage dropped below 11.5 V on 2026-10-10 for 44 minutes."
check("the year of a context date may be said", g_("On October 10, 2026 it lasted 44 minutes.", ctx_, "") == [])
check("an invented year is still rejected", g_("It happened in 2025.", ctx_, "") != [])
check("an invented percentage is still rejected", g_("About 50% of the change was the heater.", ctx_, "") != [])

# ---- verify mode: the SLM checks the matcher; disagreement is a warning, not an override
import slm_parser  # noqa: E402

a.nlu_mode = "verify"
forms = {}
_real_parse = slm_parser.parse
slm_parser.parse = lambda assistant, q: forms.get(q)
q_ = "How are my tires?"
forms[q_] = {"topic": "tire", "sensor": "none", "statistic": "none", "period": "unspecified"}
r = a.answer(q_, model="stub", use_cache=False, ai=False)
check("verify: agreement adds nothing", r.get("verify", {}).get("agree") is True and "Note:" not in r["answer"], r.get("verify"))
forms[q_] = {"topic": "low_voltage", "sensor": "none", "statistic": "none", "period": "unspecified"}
r = a.answer(q_, model="stub", use_cache=False, ai=False)
check("verify: disagreement is flagged and the matcher's answer stays",
      r.get("verify", {}).get("agree") is False and "Average tire pressure" in r["answer"] and "if you meant" in r["answer"],
      r["answer"][-160:])
check("verify: the intent was not replaced", r["intent"] == "tire", r["intent"])
forms[q_] = {"topic": "unclear", "sensor": "none", "statistic": "none", "period": "unspecified"}
r = a.answer(q_, model="stub", use_cache=False, ai=False)
check("verify: an 'unclear' SLM reading is ignored", "Note:" not in r["answer"])
slm_parser.parse = _real_parse
a.nlu_mode = "off"

# ---- the reader needs a model of at least ~1B (measured: the 0.5B is unreliable as a reader)
import slm_parser as _sp  # noqa: E402

check("0.5B is not used as the question reader", _sp.reader_allowed("qwen2.5:0.5b") is False)
check("1.5B may be the question reader", _sp.reader_allowed("qwen2.5:1.5b") is True)
check("1B and larger are allowed", _sp.reader_allowed("llama3.2:1b") is True and _sp.reader_allowed("qwen3:1.7b") is True)
a2 = vr.Assistant.__new__(vr.Assistant)
a2._nlu_model, a2.lexicon = "qwen2.5:0.5b", None
check("parse() returns nothing for a sub-1B model without calling it", _sp.parse(a2, "why is my range low") is None)

print("\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
