"""Checks for the presentation layer (issues 5, 6). python tests_pip3.py"""
import json
import re
import sys
from pathlib import Path

import pip3
import pip3_answer as pa
import vehicle_rag as vr

HERE = Path(__file__).resolve().parent
a = vr.Assistant()
ans = pa.Answerer(a)
fails = []


def check(name, cond, got=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"   got: {got[:160]}"))
    if not cond:
        fails.append(name)


t, _ = ans.ask("Are my tires okay?")
check("tire ok? -> No. first, below recommended", t.startswith("No. Tire pressure is below"), t)
t, _ = ans.ask("Is my tire pressure low?")
check("tire low? -> Yes. first", t.startswith("Yes. Tire pressure is below"), t)
t, _ = ans.ask("Is the battery cooling working properly?")
check("cooling ok? -> No. with coolant numbers", t.startswith("No. Coolant flow fell from"), t)
t, _ = ans.ask("Did the car get less efficient lately?")
check("less efficient? -> Yes. with percent", re.match(r"Yes\. Energy use per km is up \d+%", t) is not None, t)
t, _ = ans.ask("What is my tire pressure?")
check("a plain 'what' question gets no Yes/No", not t.startswith(("Yes.", "No.")), t)
t, _ = ans.ask("Is the air pressure dropping or could there be a puncture?")
check("'A or B' question gets no Yes/No", not t.startswith(("Yes.", "No.")), t)
t, r = ans.ask("Why did my range drop recently?")
check("jargon 'window ending' is gone", "window ending" not in t and "compared with the previous period" in t, t)
t, _ = ans.ask("What is my battery charge level right now?")
check("'now' answer says it is stored data and the note appears once", t.count("not live") == 1, t)
t, _ = ans.ask("What is the maximum battery temperature this month?")
check("non-'now' answer unchanged by the time note", "Newest stored reading" not in t, t)

# every transformation may only add a headline, add the time note or reword the two jargon phrases
qs = [x["text"] for x in json.loads((HERE / "set4_100.json").read_text(encoding="utf-8"))["items"]]
changed = other = 0
for q in qs:
    t, r = ans.ask(q)
    base = r["answer"]
    if t != base:
        changed += 1
        core = pa.plain(base)
        okay = t == core or t.endswith(core) or t.startswith(core) or core in t
        other += 0 if okay else 1
check(f"on 100 questions the layer changed {changed} answers, none by removing or altering verified text", other == 0, f"{other} altered")
print(f"\n{len(fails)} failed" if fails else "\nALL PASSED")
sys.exit(1 if fails else 0)
