"""Issue D (slow part): staging, atomic commit, failure recovery and rollback of rulebook updates.

  python tests_update.py        (about 5 minutes: every accepted or staged candidate runs the question set twice)
Works on a throw-away copy of the project state; the live database and rulebook are never touched.
"""
import copy
import hashlib
import shutil
import sqlite3
import tempfile
from pathlib import Path

import yaml

import rulebook_update as ru

HERE = Path(__file__).parent
ROOT = Path(tempfile.mkdtemp())
(ROOT / "data").mkdir()
shutil.copy2(HERE / "rulebook.yaml", ROOT / "rulebook.yaml")
shutil.copy2(HERE / "data" / "vehicle.db", ROOT / "data" / "vehicle.db")
sk, pk = ru.keygen(ROOT / "keys")
up = ru.Updater(root=ROOT, db=ROOT / "data" / "vehicle.db", pub=pk)
fails = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{str(detail)[:200]}]" if not ok else ""))
    if not ok:
        fails.append(name)


def state():
    h = hashlib.sha256((ROOT / "data" / "vehicle.db").read_bytes()).hexdigest()
    ptr = (ROOT / "rulebook_current.txt").read_text() if (ROOT / "rulebook_current.txt").exists() else None
    return h, ptr, up.current()[0]


base = yaml.safe_load((ROOT / "rulebook.yaml").read_text(encoding="utf-8"))


def candidate(name, version=2, edit=None, sign=True):
    d = copy.deepcopy(base)
    d["version"] = version
    if edit:
        edit(d)
    p = ROOT / name
    p.write_text(yaml.safe_dump(d, sort_keys=False), encoding="utf-8")
    if sign:
        ru.sign(p, sk)
    return p


def rule(d, rid):
    return next(r for r in d["rules"] if r["id"] == rid)


s0 = state()
n_find = sqlite3.connect(ROOT / "data" / "vehicle.db").execute("SELECT COUNT(*) FROM findings").fetchone()[0]
print(f"installed: version {s0[2]}, {n_find} findings in the database")

# ---- gates that stop the update before anything is touched
r = up.apply(candidate("unsigned.yaml", sign=False))
check("unsigned update refused at the signature gate", not r["accepted"] and r["stage"] == "signature", r)
p = candidate("tampered.yaml")
p.write_text(p.read_text(encoding="utf-8").replace("min_abs_delta: 6.0", "min_abs_delta: 0.1"), encoding="utf-8")
r = up.apply(p)
check("tampered update refused at the signature gate", not r["accepted"] and r["stage"] == "signature", r)
r = up.apply(candidate("dropped.yaml", edit=lambda d: d.__setitem__("rules", [x for x in d["rules"] if x["id"] != "R_LV_12V_LOW"])))
check("update that drops a safety rule refused at validation", not r["accepted"] and r["stage"] == "validation", r)
r = up.apply(candidate("replay.yaml", version=1))
check("replayed (same-version) update refused", not r["accepted"] and r["stage"] == "validation", r)
check("nothing changed after the refusals", state() == s0)

# ---- staging gate: a well-formed typo that silently disables battery over-temperature detection
r = up.apply(candidate("typo.yaml", edit=lambda d: rule(d, "R_BATT_OVERTEMP")["detect"].__setitem__("value", 149)))
check("threshold typo that loses detections is held at staging", not r["accepted"] and r["stage"] == "staging"
      and "R_BATT_OVERTEMP" in " ".join(r["reasons"]), r)
check("nothing changed after the staging refusal", state() == s0)
r = up.apply(candidate("typo_ack.yaml", version=2, edit=lambda d: (rule(d, "R_BATT_OVERTEMP")["detect"].__setitem__("value", 149),
                                                                  d.__setitem__("acknowledged_detection_changes", ["R_BATT_OVERTEMP"]))))
check("the same change is accepted when the signed file acknowledges it", r["accepted"], r)
up.rollback()
check("state back to the original after rolling that back", state() == s0, state())

# ---- failure injection: each commit step fails, the old state must come back
good = candidate("good.yaml", edit=lambda d: rule(d, "R_RANGE_COLD")["detect"].__setitem__("min_abs_delta", 5.0))
def listing():
    d = ROOT / "rulebook_versions"
    return sorted(x.name for x in d.iterdir()) if d.exists() else []


for step in ("after_backup", "after_db_swap", "after_pointer"):
    files_before = listing()
    up.fail_at = step
    r = up.apply(good)
    check(f"simulated failure {step}: update fails and old state is restored",
          not r["accepted"] and r["stage"] == "commit" and state() == s0, (r, state()[1:], s0[1:]))
    check(f"  no half-installed files left after {step}", listing() == files_before, (files_before, listing()))
up.fail_at = None

# ---- the good update goes through, then rolls back
r = up.apply(good)
check("good signed update accepted", r["accepted"] and r["version"] == 2, r)
check("installed version is now 2", state()[2] == 2 and (state()[1] or "").startswith("rulebook_versions/rulebook_v2_"), state())
check("answer changes were counted for review", r.get("answers_changed") is not None, r)
rb = up.rollback()
check("rollback restores version 1", rb["rolled_back"] and state()[2] == 1, (rb, state()))
check("rollback restores the original database bytes", state()[0] == s0[0])
check("a second rollback has nothing to do", not up.rollback()["rolled_back"])

shutil.rmtree(ROOT, ignore_errors=True)
print("\n" + ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
