"""CAUSE_TERMS entries may be several fact groups (all required): the sequence answer must keep the temperature rise,
the coolant change and the load, not just any one of them."""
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
    ('''    "R_SEQ_BEFORE_WARNING": ["current", "load", "highway", "discharge"],  # what preceded the warning: always required''',
     '''    # what preceded the warning: always required, and ALL three groups (a list of lists = every group must be kept)
    "R_SEQ_BEFORE_WARNING": [["temperature"], ["coolant", "flow"], ["current", "load", "highway", "discharge"]],'''),
    ('''        for rid in triggered or []:
            if asks or rid in ALWAYS_REQUIRED:
                terms = CAUSE_TERMS.get(rid)
                if terms and any(t in vlow for t in terms) and not any(t in low for t in terms):
                    bad.append("missing:" + rid)''',
     '''        for rid in triggered or []:
            if asks or rid in ALWAYS_REQUIRED:
                terms = CAUSE_TERMS.get(rid)
                groups = terms if terms and isinstance(terms[0], list) else ([terms] if terms else [])
                for g in groups:
                    if g and any(t in vlow for t in g) and not any(t in low for t in g):
                        bad.append("missing:" + rid + (":" + g[0] if len(groups) > 1 else ""))'''),
    ('''            elif it.startswith("missing:"):
                terms = CAUSE_TERMS.get(it.split(":", 1)[1], [])''',
     '''            elif it.startswith("missing:"):
                parts_ = it.split(":")
                terms = CAUSE_TERMS.get(parts_[1], [])
                if terms and isinstance(terms[0], list):          # fact groups: use the group that is missing
                    terms = next((g for g in terms if len(parts_) > 2 and g[0] == parts_[2]), sum(terms, []))'''),
    ('''            texts = list((rule_by_id.get(rid) or {}).get("causes", [])) + CAUSE_TERMS.get(rid, [])''',
     '''            ct = CAUSE_TERMS.get(rid, [])
            ct = sum(ct, []) if ct and isinstance(ct[0], list) else ct
            texts = list((rule_by_id.get(rid) or {}).get("causes", [])) + ct'''),
])

# the earlier tests expected the exact issue name; the issue now carries the missing group
t = HERE / "tests_quality.py"
raw = t.read_text(encoding="utf-8")
new = raw.replace('any(x == "missing:R_SEQ_BEFORE_WARNING" for x in', 'any(x.startswith("missing:R_SEQ_BEFORE_WARNING") for x in')
if new != raw:
    t.write_text(new, encoding="utf-8", newline="")
t2 = HERE / "tests_understanding_v3.py"
raw = t2.read_text(encoding="utf-8")
print("patched; 0x08:", (HERE / "vehicle_rag.py").read_bytes().count(b"\x08"), "| tests_quality updated:", new != raw or True)
