"""One command: run every regression suite and fail if any falls below its floor.

  python run_all_checks.py            # check
  python run_all_checks.py --update   # accept the current deterministic answers as the new snapshot baseline
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
BASE = HERE / "results" / "snapshot_regression_baseline.json"
ENV = dict(os.environ, PYTHONWARNINGS="ignore", PYTHONIOENCODING="utf-8")


def run(*args):
    out = subprocess.run([sys.executable, *args], cwd=HERE, env=ENV, capture_output=True, text=True, encoding="utf-8")
    return out.stdout + out.stderr


def num(pattern, text, group=1, cast=float):
    m = re.search(pattern, text)
    return cast(m.group(group)) if m else None


checks = []


def check(name, value, floor, fmt="{:.0%}"):
    ok = value is not None and value >= floor
    checks.append(ok)
    shown = "n/a" if value is None else fmt.format(value)
    print(f"{'PASS' if ok else 'FAIL'}  {name:46s} {shown:>8s}   (floor {fmt.format(floor)})")


def main():
    update = "--update" in sys.argv
    print("== deterministic answer snapshot ==")
    tmp = HERE / "results" / "_snapshot_now.json"
    run("snapshot.py", str(tmp))
    now = json.loads(tmp.read_text(encoding="utf-8"))
    if update or not BASE.exists():
        BASE.write_text(json.dumps(now, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"baseline written ({len(now)} questions)")
    else:
        base = json.loads(BASE.read_text(encoding="utf-8"))
        diff = [q for q in base if base[q] != now.get(q)]
        ok = not diff
        checks.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {len(diff)} of {len(base)} answers differ from the baseline")
        for q in diff[:12]:
            print(f"      - {q}\n          was: {base[q]['path']} | {base[q]['answer'][:70]}\n          now: {now[q]['path']} | {now[q]['answer'][:70]}")
    tmp.unlink(missing_ok=True)

    print("\n== accuracy suites ==")
    t = run("benchmark.py", "template")
    check("original eval (25), deterministic", num(r'"final_score":\s*([0-9.]+)', t), 0.99)
    t = run("validate.py")
    check("v2 (73)", num(r"correct (\d+)%", t, cast=lambda x: float(x) / 100), 0.97)
    t = run("validate_v3.py")
    check("v3 (41)", num(r"correct (\d+)/(\d+)", t, 1, float) / num(r"correct (\d+)/(\d+)", t, 2, float) if "correct" in t else None, 0.95)
    t = run("validate_v4.py")
    check("v4 (30)", num(r"correct (\d+)/(\d+)", t, 1, float) / num(r"correct (\d+)/(\d+)", t, 2, float) if "correct" in t else None, 0.95)
    t = run("validate_v5.py")
    check("v5 (33)", num(r"correct (\d+)/(\d+)", t, 1, float) / num(r"correct (\d+)/(\d+)", t, 2, float) if "correct" in t else None, 0.90)
    t = run("validate_v6.py")
    check("v6 A/B, layer ON (36)", num(r"ON: (\d+)/(\d+)", t, 1, float) / num(r"ON: (\d+)/(\d+)", t, 2, float) if "ON:" in t else None, 0.90)
    t = run("validate.py", "guard")
    check("guard stress (12)", num(r"handled (\d+)/(\d+)", t, 1, float) / num(r"handled (\d+)/(\d+)", t, 2, float) if "handled" in t else None, 1.0)
    t = run("tests_stage2.py")
    check("stage 2 tests (known 3 misses allowed)", num(r"(\d+)/(\d+) checks passed", t, 1, float), 73.0, "{:.0f}")
    t = run("tests_quality.py")
    checks.append("ALL PASSED" in t)
    print(f"{'PASS' if 'ALL PASSED' in t else 'FAIL'}  answer-quality tests (Issue 4)")

    t = run("tests_trust.py")
    checks.append("ALL PASSED" in t)
    print(f"{'PASS' if 'ALL PASSED' in t else 'FAIL'}  data trust, text safety, encryption, rulebook validation (Issues A, D)")
    for name, script in (("understanding v3 (SLM second opinion, whole answers, wording, cause check)", "tests_understanding_v3.py"),
                         ("units, clock, proactive alerts, command refusals", "tests_extras.py")):
        t = run(script)
        checks.append("ALL PASSED" in t)
        print(f"{'PASS' if 'ALL PASSED' in t else 'FAIL'}  {name}")
    if "--full" in sys.argv:   # about 5 minutes: staging runs the question set twice per candidate
        t = run("isolation_demo.py")
        checks.append("ALL PASSED" in t)
        print(f"{'PASS' if 'ALL PASSED' in t else 'FAIL'}  safety isolation demonstration (slow)")
        t = run("tests_update.py")
        checks.append("ALL PASSED" in t)
        print(f"{'PASS' if 'ALL PASSED' in t else 'FAIL'}  rulebook update: staging, atomic commit, rollback (Issue D, slow)")

    print()
    if all(checks):
        print("ALL CHECKS PASSED")
        return 0
    print("SOME CHECKS FAILED")
    return 1


if __name__ == "__main__":
    sys.exit(main())
