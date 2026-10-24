"""Safe, add-only updates of lexicon.yaml (owner's rule, 2026-10-18: an update must never replace or damage what already works).

  python lexicon_update.py proposals.json          # dry run: shows what would be accepted and the regression result
  python lexicon_update.py proposals.json --apply  # apply only if every check passes
  python lexicon_update.py --rollback              # put the previous version back

A proposal is {"kind": "topic"|"signal"|"no_data"|"domain", "key": "range_drop", "phrase": "mileage per charge"}.
Rules enforced in code:
  1. ADD ONLY. The file is edited as text (comments and layout stay); afterwards the parsed old and new files are compared and the update is
     refused unless every old phrase, signal, topic and setting is still there, unchanged, and nothing was removed.
  2. NO CONFLICTS. A phrase already used for another concept, or one that contains another concept's phrase, is rejected as ambiguous.
  3. NO GENERIC PHRASES. Phrases need two or more words (domain words: one word, but not a common English word).
  4. REGRESSION GATE. The old and the new lexicon are both run on the golden question sets (set4, set5, set6 and 150 everyday requests):
     no question that was right before may change, and the deterministic answers of the earlier 144 questions may not change.
  5. VERSIONED. The previous file is copied to lexicon_versions/ before the atomic replace; every attempt is logged; rollback is one command."""
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

HERE = Path("C:/Users/Srishanth S/Desktop/Sri folder/Tata Elxi/pip3_build")
P2 = HERE.parent / "pip2_build"
LEX = P2 / "lexicon.yaml"
VERS = P2 / "lexicon_versions"
LOG = P2 / "lexicon_update_log.jsonl"
SECTION = {"topic": "topics", "signal": "signals", "no_data": "no_data"}
COMMON = {"the", "a", "an", "and", "or", "you", "me", "my", "it", "is", "are", "what", "how", "why", "now", "today", "time", "new", "play",
          "call", "tell", "show", "give", "please", "hello", "yes", "no", "ok", "this", "that", "with", "for", "from", "can", "will"}


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def norm(p):
    return " ".join(p.lower().strip().split())


def phrases_of(doc):
    """{(kind, key): [phrases]} for every phrase list in the lexicon."""
    out = {}
    for kind, sec in SECTION.items():
        for key, v in (doc.get(sec) or {}).items():
            out[(kind, key)] = [norm(x) for x in v.get("phrases", [])]
    out[("domain", "domain_words")] = [norm(x) for x in doc.get("domain_words", [])]
    return out


def check_proposals(doc, proposals):
    """-> (accepted, skipped, rejected); each item has a reason. Pure function of the parsed file."""
    allp = phrases_of(doc)
    accepted, skipped, rejected = [], [], []
    seen = set()
    for p in proposals:
        kind, key, phrase = p.get("kind"), p.get("key"), norm(p.get("phrase", ""))
        where = ("domain", "domain_words") if kind == "domain" else (kind, key)
        if where not in allp:
            rejected.append((p, "unknown kind or key")); continue
        words = phrase.split()
        if kind == "domain":
            if len(words) != 1 or len(phrase) < 3 or phrase in COMMON:
                rejected.append((p, "a domain word must be one specific word, not a common English word")); continue
        elif len(words) < 2 or len(phrase) < 5:
            rejected.append((p, "too generic: a phrase needs two or more words")); continue
        if phrase in allp[where] or (where, phrase) in seen:
            skipped.append((p, "already present")); continue
        clash = [w for w, lst in allp.items() if w != where and phrase in lst]
        if clash:
            rejected.append((p, f"conflict: the phrase already belongs to {clash[0][1]}")); continue
        inside = [w for w, lst in allp.items() if w != where and w[0] != "domain" and any(re.search(r"(?<!\w)" + re.escape(x) + r"(?!\w)", phrase) for x in lst if len(x.split()) >= 2)]
        if inside:
            rejected.append((p, f"ambiguous: contains a phrase of {inside[0][1]}")); continue
        seen.add((where, phrase))
        accepted.append(p)
    return accepted, skipped, rejected


def insert_text(text, accepted):
    """Edit the YAML text: append each phrase at the end of the right flow list, leaving everything else byte for byte."""
    for p in accepted:
        phrase = norm(p["phrase"])
        if p["kind"] == "domain":
            m = re.search(r"^domain_words:\s*\[", text, re.M)
        else:
            sec = SECTION[p["kind"]]
            s = re.search(rf"^{sec}:\s*$", text, re.M)
            e = re.search(rf"^  {re.escape(p['key'])}:", text[s.end():], re.M)
            start = s.end() + e.start()
            m = re.compile(r"phrases:\s*\[").search(text, start)
        if not m:
            raise ValueError("could not find the phrase list for " + str(p))
        depth, i = 1, m.end()
        while depth:
            c = text[i]
            depth += (c == "[") - (c == "]")
            i += 1
        close = i - 1
        text = text[:close].rstrip() + f', "{phrase}"' + text[close:]
    return text


def only_additions(old, new):
    """The new parsed file must contain the old one unchanged, plus the added phrases and nothing else."""
    problems = []

    def walk(a, b, path):
        if isinstance(a, dict):
            if not isinstance(b, dict):
                problems.append(f"{path} changed type"); return
            for k in a:
                if k not in b:
                    problems.append(f"{path}/{k} removed")
                else:
                    walk(a[k], b[k], f"{path}/{k}")
        elif isinstance(a, list):
            if not isinstance(b, list) or b[:len(a)] != a:
                problems.append(f"{path} is not the old list plus additions")
        elif a != b:
            problems.append(f"{path} changed: {a!r} -> {b!r}")
    walk(old, new, "")
    return problems


def regress(old_text, new_text):
    """Run the golden sets under the old and the new lexicon in separate processes; return regressions and improvements."""
    res = {}
    with tempfile.TemporaryDirectory() as td:
        for name, text in (("old", old_text), ("new", new_text)):
            d = Path(td) / name
            d.mkdir()
            (d / "lexicon.yaml").write_text(text, encoding="utf-8")
            for f in ("faq.yaml", "rulebook.yaml", "rulebook_current.txt"):
                if (P2 / f).exists():
                    shutil.copy2(P2 / f, d / f)
            if (P2 / "rulebook_versions").exists():
                shutil.copytree(P2 / "rulebook_versions", d / "rulebook_versions")
            out = d / "out.json"
            r = subprocess.run([sys.executable, str(HERE / "lexicon_regress_worker.py"), str(d), str(out)], capture_output=True, text=True,
                               env={**os.environ, "USE_TF": "0", "TRANSFORMERS_NO_TF": "1"})
            if r.returncode != 0:
                raise RuntimeError("worker failed: " + r.stderr[-400:])
            res[name] = json.loads(out.read_text(encoding="utf-8"))
    regressions, improvements = [], []
    for k, o in res["old"]["routes"].items():
        n = res["new"]["routes"][k]
        if o["verdict"] == "correct" and n["verdict"] != "correct":
            regressions.append((k, o["outcome"], n["outcome"]))
        elif o["verdict"] != "correct" and n["verdict"] == "correct":
            improvements.append(k)
    changed = [q for q, a in res["old"]["answers"].items() if a != res["new"]["answers"].get(q)]
    return regressions, improvements, changed


def log(rec):
    rec["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def update(proposals, apply=False, lex_path=LEX):
    old_text = Path(lex_path).read_text(encoding="utf-8")
    doc = yaml.safe_load(old_text)
    accepted, skipped, rejected = check_proposals(doc, proposals)
    rec = dict(old_sha=sha(old_text)[:12], accepted=[p for p in accepted], skipped=[(p, w) for p, w in skipped], rejected=[(p, w) for p, w in rejected], applied=False)
    if not accepted:
        rec["result"] = "nothing to add"
        log(rec); return rec
    new_text = insert_text(old_text, accepted)
    problems = only_additions(doc, yaml.safe_load(new_text))
    if problems:
        rec["result"] = "refused: the edit was not add-only: " + "; ".join(problems[:3])
        log(rec); return rec
    regressions, improvements, changed = regress(old_text, new_text)
    rec.update(regressions=regressions, improvements=len(improvements), answers_changed=len(changed))
    if regressions or changed:
        rec["result"] = f"refused by the regression gate: {len(regressions)} routing regressions, {len(changed)} deterministic answers changed"
        log(rec); return rec
    rec["result"] = "passed all checks"
    if apply:
        VERS.mkdir(exist_ok=True)
        n = len(list(VERS.glob("lexicon_v*.yaml"))) + 1
        shutil.copy2(lex_path, VERS / f"lexicon_v{n}_{sha(old_text)[:8]}.yaml")
        tmp = Path(lex_path).with_suffix(".tmp")
        tmp.write_text(new_text, encoding="utf-8")
        os.replace(tmp, lex_path)
        rec.update(applied=True, new_sha=sha(new_text)[:12], version_saved=n)
    log(rec)
    return rec


def rollback(lex_path=LEX):
    files = sorted(VERS.glob("lexicon_v*.yaml"), key=lambda p: int(re.search(r"_v(\d+)_", p.name).group(1)))
    if not files:
        return {"result": "no earlier version"}
    last = files[-1]
    shutil.copy2(last, lex_path)
    last.rename(last.with_suffix(".rolledback"))
    rec = {"result": "rolled back to " + last.name, "sha": sha(Path(lex_path).read_text(encoding="utf-8"))[:12]}
    log(rec)
    return rec


if __name__ == "__main__":
    if "--rollback" in sys.argv:
        print(json.dumps(rollback(), indent=1))
    else:
        props = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        print(json.dumps(update(props, apply="--apply" in sys.argv), indent=1, default=str))
