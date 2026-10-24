"""Tests of the add-only lexicon updater, run on a COPY of the lexicon (the real file is never touched).  python tests_lexicon_update.py"""
import copy
import shutil
import sys
import tempfile
from pathlib import Path

import yaml

import lexicon_update as lu

tmp = Path(tempfile.mkdtemp())
lex = tmp / "lexicon.yaml"
shutil.copy2(lu.LEX, lex)
lu.VERS, lu.LOG = tmp / "versions", tmp / "log.jsonl"
orig_text = lex.read_text(encoding="utf-8")
orig_doc = yaml.safe_load(orig_text)
fails = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"   {info}"))
    if not cond:
        fails.append(name)


# static checks (no model run)
acc, skip, rej = lu.check_proposals(orig_doc, [
    {"kind": "topic", "key": "range_drop", "phrase": "mileage per charge"},
    {"kind": "topic", "key": "range_drop", "phrase": "driving range"},
    {"kind": "topic", "key": "soh", "phrase": "battery temperature"},
    {"kind": "topic", "key": "soh", "phrase": "battery temperature health check"},
    {"kind": "topic", "key": "range_drop", "phrase": "energy"},
    {"kind": "domain", "key": "domain_words", "phrase": "you"},
    {"kind": "topic", "key": "nonexistent", "phrase": "some new phrase"}])
check("a new specific phrase is accepted", [p["phrase"] for p in acc] == ["mileage per charge"], acc)
check("a phrase that is already there is skipped, not duplicated", len(skip) == 1 and "already" in skip[0][1], skip)
reasons = [w for _, w in rej]
check("a phrase owned by another concept is rejected as a conflict", any(w.startswith("conflict") for w in reasons), reasons)
check("a phrase containing another concept's phrase is rejected as ambiguous", any(w.startswith("ambiguous") for w in reasons), reasons)
check("a one-word phrase is rejected as too generic", any("generic" in w for w in reasons), reasons)
check("a common English word cannot become a domain word", any("domain word" in w for w in reasons), reasons)
check("an unknown concept is rejected", any("unknown" in w for w in reasons), reasons)

# the add-only comparison catches removals and edits
bad = copy.deepcopy(orig_doc)
bad["topics"]["range_drop"]["phrases"] = bad["topics"]["range_drop"]["phrases"][1:]
check("removing a phrase is detected", bool(lu.only_additions(orig_doc, bad)))
bad = copy.deepcopy(orig_doc)
bad["signals"]["speed"]["unit"] = "mph"
check("changing a setting is detected", bool(lu.only_additions(orig_doc, bad)))
bad = copy.deepcopy(orig_doc)
bad["topics"]["range_drop"]["phrases"] = ["new first"] + bad["topics"]["range_drop"]["phrases"]
check("reordering or inserting before old phrases is detected", bool(lu.only_additions(orig_doc, bad)))

# the text edit keeps the file byte for byte except at the insertion point
new_text = lu.insert_text(orig_text, acc)
check("the edited file parses and is exactly the old file plus the phrase",
      not lu.only_additions(orig_doc, yaml.safe_load(new_text)) and "mileage per charge" in yaml.safe_load(new_text)["topics"]["range_drop"]["phrases"])
check("only a few characters changed in the text", len(new_text) - len(orig_text) == len(', "mileage per charge"'), (len(new_text) - len(orig_text)))

# harmful but statically valid proposal: the regression gate must refuse it
res = lu.update([{"kind": "no_data", "key": "brakes", "phrase": "last week"}], apply=True, lex_path=lex)
check("a harmful phrase ('last week' as no-data) is refused by the regression gate", not res.get("applied") and "refused by the regression gate" in res["result"], res.get("result"))
check("and the lexicon file is unchanged after the refusal", lex.read_text(encoding="utf-8") == orig_text)

# a good proposal passes every check, is applied and versioned
res = lu.update([{"kind": "topic", "key": "range_drop", "phrase": "mileage per charge"}], apply=True, lex_path=lex)
check("a good phrase passes the regression gate and is applied", res.get("applied") is True, res.get("result"))
check("the new lexicon contains the phrase and every old phrase", "mileage per charge" in lex.read_text(encoding="utf-8")
      and not lu.only_additions(orig_doc, yaml.safe_load(lex.read_text(encoding="utf-8"))))
check("the previous version was saved before the replace", any(lu.VERS.glob("lexicon_v1_*.yaml")))

# rollback restores the exact old bytes
rb = lu.rollback(lex_path=lex)
check("rollback restores the previous file exactly", lex.read_text(encoding="utf-8") == orig_text, rb)
print(f"\n{len(fails)} failed" if fails else "\nALL PASSED")
sys.exit(1 if fails else 0)
