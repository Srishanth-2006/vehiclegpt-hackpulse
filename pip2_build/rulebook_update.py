"""Safe rulebook updates: signed, validated, staged, atomic, reversible.

  python rulebook_update.py keygen  <dir>                         new Ed25519 key pair (private key stays OFF the car)
  python rulebook_update.py sign    <rulebook.yaml> <private.b64>  writes <rulebook.yaml>.sig
  python rulebook_update.py apply   <rulebook.yaml>               verify -> validate -> stage -> swap
  python rulebook_update.py rollback                              restore the previous rulebook and database

Gates, in order (the first failure stops the update and leaves the car untouched):
  1 signature   Ed25519; the car holds only the public key
  2 validation  schema, ranges, unique ids, allowed metrics, no instruction-like text, version strictly newer,
                no safety rule dropped
  3 staging     on a COPY of the database, in a subprocess: findings build, the standard question set answers
                without errors, the abstain rate does not rise by more than 5 points
  4 commit      back up the database, swap it atomically, flip the pointer; any failure restores the old state

The running assistant keeps the rulebook it loaded; the new one is used at the next start.
"""
import base64
import hashlib
import json
import math
import os
import re
import shutil
import string
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

import datatrust

HERE = Path(__file__).parent

ALLOWED_TYPES = {"sustained", "event", "factor", "sequence"}
SEVERITIES = {"info", "low", "medium", "high"}
SUSTAINED_METRICS = {"batt_temp_c": (-40, 150), "v12": (0, 20), "cell_delta_mv": (0, 2000), "tire_psi": (0, 100)}
FACTOR_METRICS = {"ambient_c", "hvac_kw", "tire_psi", "speed_kmh", "soh_pct"}
EVENT_CATEGORIES = {"DTC", "ADAS", "OTA", "WARNING"}
SLOTS = {"delta", "base", "recent", "rel", "count", "duration_min", "peak", "minv", "lookback"}
ABSTAIN_RISE_LIMIT = 0.05
FINDINGS_RATIO = (0.5, 2.0)     # a threshold typo that loses or floods detections is held for human review
# ids the answering engine refers to by name: removing one would crash or silently disable an answer path
REQUIRED_IDS = {"R_RANGE_COLD", "R_RANGE_HVAC", "R_RANGE_TIRE", "R_BATT_OVERTEMP", "R_LV_12V_LOW", "R_SEQ_BEFORE_WARNING",
                "R_SOH_TREND", "R_DTC_P0A80", "R_DTC_P0AFA", "R_ADAS_CAMERA_OBSCURED", "R_ADAS_LANE_MARKINGS",
                "R_ADAS_DRIVER_OVERRIDE", "R_ADAS_SYSTEM_FAULT"}
ID_RE = re.compile(r"^R_[A-Z0-9_]{2,60}$")
TEXT_FIELDS = ("title", "explanation", "search_text")


class UpdateRejected(Exception):
    def __init__(self, stage, reasons):
        super().__init__(f"{stage}: " + "; ".join(reasons))
        self.stage, self.reasons = stage, reasons


# ----------------------------------------------------------------- keys / signatures
def keygen(directory):
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    sk = Ed25519PrivateKey.generate()
    raw_sk = sk.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    raw_pk = sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    (d / "rulebook_signing.b64").write_text(base64.b64encode(raw_sk).decode())
    (d / "rulebook_pub.b64").write_text(base64.b64encode(raw_pk).decode())
    return d / "rulebook_signing.b64", d / "rulebook_pub.b64"


def sign(path, private_key_file):
    sk = Ed25519PrivateKey.from_private_bytes(base64.b64decode(Path(private_key_file).read_text().strip()))
    sig = sk.sign(Path(path).read_bytes())
    out = Path(str(path) + ".sig")
    out.write_text(base64.b64encode(sig).decode())
    return out


def verify(path, sig_path, pub_file):
    try:
        pk = Ed25519PublicKey.from_public_bytes(base64.b64decode(Path(pub_file).read_text().strip()))
        pk.verify(base64.b64decode(Path(sig_path).read_text().strip()), Path(path).read_bytes())
        return True
    except (InvalidSignature, ValueError, FileNotFoundError, TypeError):
        return False


# ----------------------------------------------------------------- validation
def _num(x, lo, hi):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and lo <= x <= hi


def validate(doc, current_version=0, current_rules=None):
    """Return a list of problems (empty = acceptable)."""
    errs = []
    if not isinstance(doc, dict):
        return ["rulebook is not a mapping"]
    ver = doc.get("version")
    if not isinstance(ver, int) or isinstance(ver, bool):
        errs.append("version missing or not an integer")
    elif ver <= current_version:
        errs.append(f"version {ver} is not newer than the installed version {current_version}")
    rules = doc.get("rules")
    if not isinstance(rules, list) or not rules:
        return errs + ["rules missing or empty"]
    seen = set()
    for i, r in enumerate(rules):
        where = f"rule[{i}]"
        if not isinstance(r, dict):
            errs.append(f"{where}: not a mapping")
            continue
        rid = r.get("id")
        if not isinstance(rid, str) or not ID_RE.match(rid):
            errs.append(f"{where}: bad id {rid!r}")
            continue
        where = rid
        if rid in seen:
            errs.append(f"{where}: duplicate id")
        seen.add(rid)
        for f in ("title", "category", "explanation", "search_text"):
            if not isinstance(r.get(f), str) or not r[f].strip():
                errs.append(f"{where}: missing text field {f}")
        if r.get("severity") not in SEVERITIES:
            errs.append(f"{where}: severity must be one of {sorted(SEVERITIES)}")
        if not isinstance(r.get("causes"), list) or not all(isinstance(c, str) for c in r.get("causes", [])):
            errs.append(f"{where}: causes must be a list of strings")
        for f in TEXT_FIELDS:                       # rule text reaches prompts: it must read as data
            if isinstance(r.get(f), str) and datatrust.clean_text(r[f])[1]:
                errs.append(f"{where}: {f} contains instruction-like text")
        for c in r.get("causes") or []:
            if isinstance(c, str) and datatrust.clean_text(c)[1]:
                errs.append(f"{where}: a cause contains instruction-like text")
        if isinstance(r.get("explanation"), str):
            try:
                names = {n for _, n, _, _ in string.Formatter().parse(r["explanation"]) if n}
                if names - SLOTS:
                    errs.append(f"{where}: unknown placeholder(s) {sorted(names - SLOTS)}")
            except ValueError:
                errs.append(f"{where}: explanation is not a valid template")
        d = r.get("detect")
        if not isinstance(d, dict) or d.get("type") not in ALLOWED_TYPES:
            errs.append(f"{where}: detect.type must be one of {sorted(ALLOWED_TYPES)}")
            continue
        t = d["type"]
        if t == "sustained":
            m = d.get("metric")
            if m not in SUSTAINED_METRICS:
                errs.append(f"{where}: unknown sustained metric {m!r}")
            elif not _num(d.get("value"), *SUSTAINED_METRICS[m]):
                errs.append(f"{where}: value {d.get('value')!r} outside {SUSTAINED_METRICS[m]} for {m}")
            if d.get("op") not in (">", "<"):
                errs.append(f"{where}: op must be > or <")
            if not _num(d.get("min_duration_s"), 0, 86400):
                errs.append(f"{where}: min_duration_s must be 0..86400")
        elif t == "factor":
            if d.get("metric") not in FACTOR_METRICS:
                errs.append(f"{where}: unknown factor metric {d.get('metric')!r}")
            if d.get("direction") not in ("up", "down"):
                errs.append(f"{where}: direction must be up or down")
            if "min_abs_delta" in d and not _num(d["min_abs_delta"], 0, 100):
                errs.append(f"{where}: min_abs_delta must be 0..100")
        elif t == "sequence":
            if d.get("anchor") not in {x.get("id") for x in rules if isinstance(x, dict)}:
                errs.append(f"{where}: sequence anchor {d.get('anchor')!r} is not a rule in this rulebook")
            if not _num(d.get("lookback_min"), 1, 240):
                errs.append(f"{where}: lookback_min must be 1..240")
        elif t == "event":
            if d.get("category") not in EVENT_CATEGORIES:
                errs.append(f"{where}: event category must be one of {sorted(EVENT_CATEGORIES)}")
            if "min_count" in d and not _num(d["min_count"], 1, 1000):
                errs.append(f"{where}: min_count must be 1..1000")
    ack = doc.get("acknowledged_detection_changes")
    if ack is not None and (not isinstance(ack, list) or any(a not in seen for a in ack)):
        errs.append("acknowledged_detection_changes must list rule ids that exist in this rulebook")
    cal = doc.get("calibration")
    if cal is not None:
        if not isinstance(cal, dict) or not (_num(cal.get("intercept"), -50, 50) and _num(cal.get("b_temp"), 0, 10)
                                              and _num(cal.get("b_hvac"), 0, 100)):
            errs.append("calibration: intercept/b_temp/b_hvac missing or outside plausible ranges")
    for rid in sorted(REQUIRED_IDS - seen):
        errs.append(f"required rule {rid} is missing")
    for r in current_rules or []:               # a safety rule may be changed but never silently removed
        if r.get("severity") == "high" and r.get("id") not in seen:
            errs.append(f"safety rule {r.get('id')} was removed")
    return errs


# ----------------------------------------------------------------- the updater
class Updater:
    def __init__(self, root=HERE, db=None, pub=None, key=None):
        self.root = Path(root)
        self.db = Path(db) if db else (self.root / "data" / "vehicle.db")
        self.pub = Path(pub or os.environ.get("VEHICLE_RULEBOOK_PUBKEY") or (self.root / "keys" / "rulebook_pub.b64"))
        self.key = key
        self.versions = self.root / "rulebook_versions"
        self.pointer = self.root / "rulebook_current.txt"
        self.backups = self.root / "db_backups"
        self.log_file = self.root / "rulebook_update_log.jsonl"
        self.fail_at = None            # test hook: raise after this step

    # -- state
    def current_path(self):
        if self.pointer.exists():
            p = self.root / self.pointer.read_text(encoding="utf-8").strip()
            if p.exists():
                return p
        return self.root / "rulebook.yaml"

    def current(self):
        doc = yaml.safe_load(self.current_path().read_text(encoding="utf-8"))
        return int(doc.get("version", 0) or 0), doc.get("rules", [])

    def _log(self, rec):
        rec["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    def _step(self, name):
        if self.fail_at == name:
            raise RuntimeError(f"simulated failure at {name}")

    # -- staging
    def _plain_db(self, workdir):
        dst = workdir / "vehicle.db"
        if self.db.suffix == ".enc":
            import secure_store
            dst.write_bytes(secure_store.decrypt_bytes(self.db, self.key))
        else:
            shutil.copy2(self.db, dst)
        return dst

    def _stage(self, rulebook, workdir):
        out = workdir / "stage.json"
        tmp_db = self._plain_db(workdir)
        env = dict(os.environ, VEHICLE_RULEBOOK=str(rulebook), VEHICLE_DB=str(tmp_db), PYTHONWARNINGS="ignore",
                   PYTHONIOENCODING="utf-8")
        env.pop("VEHICLE_DB_KEY", None)
        subprocess.run([sys.executable, str(HERE / "_stage.py"), str(out)], cwd=HERE, env=env, capture_output=True,
                       text=True, encoding="utf-8")
        if not out.exists():
            return None, tmp_db
        return json.loads(out.read_text(encoding="utf-8")), tmp_db

    # -- the update
    def apply(self, candidate, sig=None):
        candidate = Path(candidate)
        sig = Path(sig) if sig else Path(str(candidate) + ".sig")
        rec = {"action": "apply", "candidate": str(candidate), "sha256": hashlib.sha256(candidate.read_bytes()).hexdigest()}
        try:
            if not sig.exists():
                raise UpdateRejected("signature", ["no signature file"])
            if not verify(candidate, sig, self.pub):
                raise UpdateRejected("signature", ["signature does not match the file or the car's public key"])
            try:
                doc = yaml.safe_load(candidate.read_text(encoding="utf-8"))
            except yaml.YAMLError as e:
                raise UpdateRejected("validation", [f"not valid YAML: {e}"])
            cur_ver, cur_rules = self.current()
            errs = validate(doc, cur_ver, cur_rules)
            if errs:
                raise UpdateRejected("validation", errs)
            with tempfile.TemporaryDirectory() as td:
                wd_new, wd_old = Path(td) / "new", Path(td) / "old"
                wd_new.mkdir()
                wd_old.mkdir()
                new, new_db = self._stage(candidate, wd_new)
                old, _ = self._stage(self.current_path(), wd_old)
                if new is None or new["errors"] or not new["answers"]:
                    raise UpdateRejected("staging", (new or {"errors": ["staging produced no output"]})["errors"][:5] or ["no answers"])
                if old is None or not old["answers"]:
                    raise UpdateRejected("staging", ["could not stage the installed rulebook for comparison"])

                def abstain(x):
                    a = x["answers"]
                    return sum(v["path"] == "abstain" for v in a.values()) / max(len(a), 1)
                rise = abstain(new) - abstain(old)
                changed = sum(1 for q, v in new["answers"].items() if old["answers"].get(q, {}).get("answer") != v["answer"])
                rec.update(staged={"findings_old": old["findings"], "findings_new": new["findings"],
                                   "abstain_rise": round(rise, 4), "answers_changed": changed, "questions": len(new["answers"])})
                fo, fn = old["findings"] or 0, new["findings"] or 0
                if fo >= 5 and not (FINDINGS_RATIO[0] <= fn / fo <= FINDINGS_RATIO[1]):
                    raise UpdateRejected("staging", [f"detections changed from {fo} to {fn} findings on the same data "
                                                     f"(outside {FINDINGS_RATIO[0]}x-{FINDINGS_RATIO[1]}x): needs human review"])
                # per rule: a rule that detected something on this vehicle's data must keep detecting, unless the signed
                # file lists it under `acknowledged_detection_changes` (an intentional, reviewed change)
                ack = set(doc.get("acknowledged_detection_changes") or [])
                lost = []
                for rid, n_old in sorted((old.get("by_rule") or {}).items()):
                    n_new = (new.get("by_rule") or {}).get(rid, 0)
                    if rid in ack:
                        continue
                    if n_new == 0 or (n_old >= 3 and not (FINDINGS_RATIO[0] <= n_new / n_old <= FINDINGS_RATIO[1])):
                        lost.append(f"{rid}: {n_old} -> {n_new}")
                if lost:
                    raise UpdateRejected("staging", ["detections changed on the same data, needs human review (list the rule "
                                                     "under acknowledged_detection_changes if intended): " + ", ".join(lost)])
                if rise > ABSTAIN_RISE_LIMIT:
                    raise UpdateRejected("staging", [f"abstain rate rose by {rise:.1%} (limit {ABSTAIN_RISE_LIMIT:.0%})"])
                if not new["answers"] or any(not v["answer"].strip() for v in new["answers"].values()):
                    raise UpdateRejected("staging", ["some questions produced empty answers"])
                # ---- commit (everything before this line left the car untouched)
                self.versions.mkdir(exist_ok=True)
                self.backups.mkdir(exist_ok=True)
                ver = int(doc["version"])
                vfile = self.versions / f"rulebook_v{ver}_{rec['sha256'][:8]}.yaml"   # never overwrites an older record
                created = not vfile.exists()
                backup = self.backups / f"vehicle_before_v{ver}_{int(time.time())}{self.db.suffix}"
                prev_pointer = self.pointer.read_text(encoding="utf-8") if self.pointer.exists() else None
                shutil.copy2(self.db, backup)
                self._step("after_backup")
                try:
                    shutil.copy2(candidate, vfile)
                    shutil.copy2(sig, str(vfile) + ".sig")
                    if self.db.suffix == ".enc":
                        import secure_store
                        staged_enc = Path(td) / "new.enc"
                        secure_store.encrypt_file(new_db, staged_enc, self.key)
                        os.replace(staged_enc, self.db)
                    else:
                        os.replace(new_db, self.db)
                    self._step("after_db_swap")
                    tmp_ptr = self.pointer.with_suffix(".tmp")
                    tmp_ptr.write_text(vfile.relative_to(self.root).as_posix(), encoding="utf-8")
                    os.replace(tmp_ptr, self.pointer)
                    self._step("after_pointer")
                except BaseException:
                    if created:                                 # drop only what this attempt wrote
                        vfile.unlink(missing_ok=True)
                        Path(str(vfile) + ".sig").unlink(missing_ok=True)
                    shutil.copy2(backup, self.db)               # restore the database ...
                    if prev_pointer is None:                    # ... and the pointer
                        self.pointer.unlink(missing_ok=True)
                    else:
                        self.pointer.write_text(prev_pointer, encoding="utf-8")
                    raise
            rec.update(accepted=True, version=ver, backup=str(backup), prev_pointer=prev_pointer)
            self._log(rec)
            return {"accepted": True, "version": ver, **rec["staged"]}
        except UpdateRejected as e:
            rec.update(accepted=False, stage=e.stage, reasons=e.reasons)
            self._log(rec)
            return {"accepted": False, "stage": e.stage, "reasons": e.reasons, **rec.get("staged", {})}
        except Exception as e:  # noqa: BLE001  (commit-stage failure: state already restored above)
            rec.update(accepted=False, stage="commit", reasons=[f"{type(e).__name__}: {e}"])
            self._log(rec)
            return {"accepted": False, "stage": "commit", "reasons": rec["reasons"]}

    def rollback(self):
        if not self.log_file.exists():
            return {"rolled_back": False, "reason": "no update history"}
        entries = [json.loads(x) for x in self.log_file.read_text(encoding="utf-8").splitlines() if x.strip()]
        applied = [i for i, e in enumerate(entries) if e.get("action") == "apply" and e.get("accepted")]
        done = {e.get("undoes") for e in entries if e.get("action") == "rollback"}
        todo = [i for i in applied if i not in done]
        if not todo:
            return {"rolled_back": False, "reason": "nothing to roll back"}
        i = todo[-1]
        e = entries[i]
        shutil.copy2(e["backup"], self.db)
        if e.get("prev_pointer") is None:
            self.pointer.unlink(missing_ok=True)
        else:
            self.pointer.write_text(e["prev_pointer"], encoding="utf-8")
        self._log({"action": "rollback", "undoes": i, "version": e.get("version")})
        return {"rolled_back": True, "from_version": e.get("version"), "now": str(self.current_path().name)}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "keygen":
        print(*keygen(sys.argv[2]))
    elif cmd == "sign":
        print(sign(sys.argv[2], sys.argv[3]))
    elif cmd == "apply":
        res = Updater().apply(sys.argv[2])
        print(json.dumps(res, indent=1))
        sys.exit(0 if res["accepted"] else 1)
    elif cmd == "rollback":
        print(json.dumps(Updater().rollback(), indent=1))
    else:
        print(__doc__)
