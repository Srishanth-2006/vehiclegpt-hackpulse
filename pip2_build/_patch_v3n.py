"""Approved after the Pi review: (1) event-order check for sequence answers, (2) qwen2.5 0.5B as the default model,
(3) the runner measures verify / SLM-reader modes with both models."""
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
    ('''NLU_SOFT = 0.68''',
     '''DEFAULT_MODEL = os.environ.get("VEHICLE_MODEL", "qwen2.5:0.5b")   # model used by the shipped scripts (fits a 2 GB class board)
NLU_SOFT = 0.68'''),
    # ---- the order patterns, next to the other answer-level patterns
    ('''# an all-clear phrase; an AI rewrite may not use one while the verified facts hold a medium/high finding''',
     '''# sequence answers: the warning comes AFTER what led to it. A rewrite that says the opposite is rejected.
_WARN = r"(?:warning|alert)"
_CAUSE = r"(?:coolant|cooling|flow|fault|current|temperature|pump|event)"
ORDER_REVERSED_RES = [
    # "the (battery overheating) warning occurred / was logged ... before <the fault>"
    re.compile(_WARN + r"\\b[^.;\\n]{0,50}?\\b(?:occurred|occurs|happened|came(?: on)?|was (?:logged|raised|triggered|issued)|"
               r"appeared|started|began)\\b[^.;\\n]{0,25}?\\bbefore\\b", re.I),
    # "<the fault> ... after the warning"
    re.compile(r"\\b" + _CAUSE + r"\\b[^.;\\n]{0,70}?\\bafter\\b[^.;\\n]{0,15}?\\b(?:the\\s+)?(?:\\w+\\s+){0,2}" + _WARN + r"\\b", re.I),
    # "Before <the fault>, the warning occurred"
    re.compile(r"\\bbefore\\b[^.;\\n]{0,40}\\b" + _CAUSE + r"\\b[^.;\\n]{0,40},?\\s*(?:the\\s+)?(?:\\w+\\s+){0,2}" + _WARN +
               r"\\s+(?:occurred|happened|came|was|appeared)\\b", re.I),
]
# an all-clear phrase; an AI rewrite may not use one while the verified facts hold a medium/high finding'''),
    ('''                if any(x in ("medium", "high") for x in sev):
                    bad.append("reassure:" + m_.group(0))     # "working properly" while the data shows a problem
        return bad''',
     '''                if any(x in ("medium", "high") for x in sev):
                    bad.append("reassure:" + m_.group(0))     # "working properly" while the data shows a problem
            if intent == "before_warning" or "R_SEQ_BEFORE_WARNING" in (triggered or []):
                for rx_ in ORDER_REVERSED_RES:
                    mo_ = rx_.search(ai_text)
                    if mo_:
                        bad.append("order:" + " ".join(mo_.group(0).split())[:60])   # the warning placed before its cause
                        break
        return bad'''),
    ('''x.startswith(("code:", "nodata", "cause:", "truncated", "reassure:"))''',
     '''x.startswith(("code:", "nodata", "cause:", "truncated", "reassure:", "order:"))'''),
])

edit(HERE / "tests_quality.py", [
    ('''print("\\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))''',
     '''# ---- event order: the warning comes after what led to it (found by the Pi review, 0.5B model)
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

print("\\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))'''),
])

edit(HERE / "pi_benchmark.py", [
    ('''ap.add_argument("--model", default="qwen2.5:1.5b")''',
     '''ap.add_argument("--model", default=os.environ.get("VEHICLE_MODEL", "qwen2.5:0.5b"))'''),
])

edit(HERE / "eval_independent.py", [
    ('''import json
import sys
from pathlib import Path''', '''import json
import os
import sys
from pathlib import Path'''),
    ('''else "qwen2.5:1.5b"''', '''else os.environ.get("VEHICLE_MODEL", "qwen2.5:0.5b")'''),
])

# the runner: default model first, the larger one marked optional, verify / SLM-reader measured with both
edit(HERE / "run_pi_tests.sh", [
    ('''run_case 1_noai         -                              --no-ai --questions "$NQ"
run_case 2_qwen15       -                              --model qwen2.5:1.5b --threads 2 --questions "$NQ"
run_case 3_qwen05       -                              --model qwen2.5:0.5b --threads 2 --questions "$NQ"
run_case 4_verify_15    VEHICLE_NLU_MODE=verify        --model qwen2.5:1.5b --threads 2 --questions 20
run_case 5_slm_reads_15 VEHICLE_NLU_MODE=first         --model qwen2.5:1.5b --threads 2 --questions 20''',
     '''run_case 1_noai          -                         --no-ai --questions "$NQ"
run_case 2_qwen05_default -                        --model qwen2.5:0.5b --threads 2 --questions "$NQ"
run_case 3_qwen15_option  -                        --model qwen2.5:1.5b --threads 2 --questions "$NQ"   # needs about 3 GB with the OS
run_case 4_verify_05      VEHICLE_NLU_MODE=verify  --model qwen2.5:0.5b --threads 2 --questions 20
run_case 5_verify_15      VEHICLE_NLU_MODE=verify  --model qwen2.5:1.5b --threads 2 --questions 20
run_case 6_slm_reads_15   VEHICLE_NLU_MODE=first   --model qwen2.5:1.5b --threads 2 --questions 20'''),
])
print("patched; 0x08 in vehicle_rag.py:", (HERE / "vehicle_rag.py").read_bytes().count(b"\x08"))
