"""Measured: the 0.5B is not a usable question reader (first-reader 26/36 and 13/20 correct, 10 and 7 wrong; the 1.5B
scored 33/36 and 18/20 with 3 and 2 wrong). Sub-1B models are therefore not used as the reader unless explicitly
allowed, and the Pi runner no longer measures a 0.5B verify case."""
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


edit(HERE / "slm_parser.py", [
    ('''import json
import re
from datetime import timedelta''', '''import json
import os
import re
from datetime import timedelta'''),
    ('''def _examples(sensors):''', '''SMALL_MODEL_RE = re.compile(r"(?<![\\d.])0\\.\\d+b\\b", re.I)      # e.g. qwen2.5:0.5b


def reader_allowed(model):
    """Measured on 36 colloquial and 20 independent questions: as the question reader the 0.5B scored 26/36 and 13/20
    (10 and 7 wrong answers) against 33/36 and 18/20 (3 and 2 wrong) for the 1.5B, and it defaults to 'driver assist'
    for unfamiliar wording. Models under 1B are therefore not used as the reader unless explicitly allowed."""
    if os.environ.get("VEHICLE_ALLOW_SMALL_READER") == "1":
        return True
    return not SMALL_MODEL_RE.search(model or "")


def _examples(sensors):'''),
    ('''    model = getattr(assistant, "_nlu_model", None)
    if not model:
        return None
    sensors = list(assistant.lexicon.signals.keys()) if assistant.lexicon else []''',
     '''    model = getattr(assistant, "_nlu_model", None)
    if not model or not reader_allowed(model):
        return None
    sensors = list(assistant.lexicon.signals.keys()) if assistant.lexicon else []'''),
])

edit(HERE / "tests_understanding_v3.py", [
    ('''print("\\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))''',
     '''# ---- the reader needs a model of at least ~1B (measured: the 0.5B is unreliable as a reader)
import slm_parser as _sp  # noqa: E402

check("0.5B is not used as the question reader", _sp.reader_allowed("qwen2.5:0.5b") is False)
check("1.5B may be the question reader", _sp.reader_allowed("qwen2.5:1.5b") is True)
check("1B and larger are allowed", _sp.reader_allowed("llama3.2:1b") is True and _sp.reader_allowed("qwen3:1.7b") is True)
a2 = vr.Assistant.__new__(vr.Assistant)
a2._nlu_model, a2.lexicon = "qwen2.5:0.5b", None
check("parse() returns nothing for a sub-1B model without calling it", _sp.parse(a2, "why is my range low") is None)

print("\\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))'''),
])

edit(HERE / "run_pi_tests.sh", [
    ('''run_case 4_verify_05      VEHICLE_NLU_MODE=verify  --model qwen2.5:0.5b --threads 2 --questions 20
run_case 5_verify_15      VEHICLE_NLU_MODE=verify  --model qwen2.5:1.5b --threads 2 --questions 20
run_case 6_slm_reads_15   VEHICLE_NLU_MODE=first   --model qwen2.5:1.5b --threads 2 --questions 20''',
     '''# the 0.5B is not used as a question reader (measured), so the reader modes are measured with the 1.5B only
run_case 4_verify_15      VEHICLE_NLU_MODE=verify  --model qwen2.5:1.5b --threads 2 --questions 20
run_case 5_slm_reads_15   VEHICLE_NLU_MODE=first   --model qwen2.5:1.5b --threads 2 --questions 20'''),
])

# documents: five cases again, with the reader note
PKG = HERE.parent / "Raspberry Pi"
edit(PKG / "README_START_HERE.md", [
    ('''| 4 verify mode, 0.5B | the model double-checks the matcher in the background |
| 5 verify mode, 1.5B | the same with the larger model |
| 6 model reads every question, 1.5B | cost if the model were the reader (does not meet the 2 s target) |''',
     '''| 4 verify mode, 1.5B | the model double-checks the matcher in the background |
| 5 model reads every question, 1.5B | cost if the model were the reader (does not meet the 2 s target) |

(The 0.5B is not used as a question reader: measured, it is clearly less accurate than the 1.5B at that job, so
cases 4 and 5 use the 1.5B.)'''),
])
edit(PKG / "PI_GUIDE.md", [
    ('''| 4 verify mode, 0.5b | cost of the model double-checking the matcher in the background |
| 5 verify mode, 1.5b | the same with the larger model |
| 6 model reads every question, 1.5b | cost if the model were the reader (the design you proposed) |''',
     '''| 4 verify mode, 1.5b | cost of the model double-checking the matcher in the background |
| 5 model reads every question, 1.5b | cost if the model were the reader (the design you proposed) |

The 0.5b is not used as a question reader (measured: 26/36 and 13/20 correct against 33/36 and 18/20 for the 1.5b),
so cases 4 and 5 use the 1.5b.'''),
])
print("patched")
