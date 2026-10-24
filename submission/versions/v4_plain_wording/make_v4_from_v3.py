"""Version 4 = version 3 with plainer wording. Same facts, numbers and caveats; only the words and sentence shape change.
The diagram is a picture, so its labels are untouched."""
import copy
import re
from pathlib import Path

from pptx import Presentation

SUB = Path(r"C:\Users\Srishanth S\Desktop\Sri folder\Tata Elxi\submission\versions")
NAME = "Srishanth_HackPulse_Amrita Vishwa Vidyapeetham Coimbatore"
SRC = SUB / "v3_key_phrases_bold" / (NAME + ".pptx")
OUT = SUB / "v4_plain_wording" / (NAME + ".pptx")
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
NB = chr(160)


def nb(t):
    """keep a number and its unit together on one line"""
    t = re.sub(r"(\d) (s|GB|MB|days|V)\b", lambda m: m.group(1) + NB + m.group(2), t)
    return re.sub(r"(\d) of (\d)", lambda m: m.group(1) + NB + "of" + NB + m.group(2), t)


# heading, body, phrases to bold
CARDS = {
    "Text 2": ("Output 2: Data collection. ",
               "Read-only collectors take in CAN/CAN-FD, VHAL, SOME/IP, UDS fault codes and logs. Camera status arrives as ADAS events. "
               "Simulated ECUs replay range loss, overheating, a 12 V fault and ADAS switch-offs.",
               ["Read-only collectors", "Simulated ECUs"]),
    "Text 3": ("Output 3: Small model choice. ",
               "Qwen2.5-0.5B, tuned for this task (8-bit, 531 MB). It only fills a form: topic, kind of value, time. "
               "A 1.5B model scored best of six but needs about 2.35 GB with the OS. Model-written answers took 4–17 s (2 threads).",
               ["It only fills a form", "needs about 2.35 GB with the OS"]),
    "Text 4": ("Output 4: Search. ",
               "Verified rulebook and FAQ answers first (0.1 s), then lookups for events, trends and what came before a warning. "
               "Causes use effect sizes, such as cold or heater use, measured on real trips; the unexplained part is stated.",
               ["Verified rulebook and FAQ answers first (0.1 s)", "the unexplained part is stated"]),
    "Text 5": ("Output 5: Stored history. ",
               "One local SQLite database (readings every 10 s, events, logs, findings): 28 days searchable, 9,060 readings. "
               "New data is only added, so old rows never change; clearing very old data is designed, not built.",
               ["28 days searchable, 9,060 readings"]),
    "Text 6": ("Output 6: On the device. ",
               "64-bit Linux, no cloud: Ollama (runs the model), SQLite and CAN tools run directly; the safety side stays separate. "
               "Can scale to a main vehicle computer with a bigger model or longer history (not yet measured).",
               ["64-bit Linux, no cloud"]),
    "Text 7": ("Output 7: User interaction. ",
               "Plain-language text questions (speech input planned). Replies start Yes/No, use plain words and say when data is stored, not live. "
               "If unsure it asks a multiple-choice question; off-topic or no-data requests are declined.",
               ["Replies start Yes/No", "asks a multiple-choice question"]),
    "Text P": ("Also: Privacy and safety. ",
               "No cloud calls; a signed rulebook per car; log text is cleaned (fake claims in logs slipped into 8 of 24 answers, now 0); "
               "optional AES-256-GCM encryption. Read-only path; 5 of 5 isolation checks (program level).",
               ["No cloud calls", "5 of 5 isolation checks"]),
}

# stat boxes: caption lines (the big number stays)
STATS = {
    "Stat 1": ["usual for common questions", "(235 of 300); all under 2 s"],
    "Stat 2": ["usual time for all 300,", "with the model; 95% under 2 s"],
    "Stat 3": ["memory used: assistant plus", "model (limit 2 GB)"],
    "Stat 4": ["correct; 8% asked the", "driver, 6% wrong"],
    "Stat 5": ["CAN messages read correctly", "on a virtual bus"],
}

p = Presentation(str(SRC))
s = p.slides[1]
by = {sh.name: sh for sh in s.shapes}

# banner
para = by["Header OUR PIPELINE"].text_frame.paragraphs[0]
para.runs[1].text = ("a small AI model on the device understands the question but never writes the answer; "
                     "every reply comes only from verified, stored data.")

# right-hand cards
for name, (heading, body, phrases) in CARDS.items():
    para = by[name].text_frame.paragraphs[0]
    runs = para.runs
    head = runs[0]
    tmpl = copy.deepcopy([r for r in runs[1:] if not r.font.bold][-1]._r)     # a plain body run to copy
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    head.text = heading
    text = nb(body)
    spans = []
    for ph in phrases:
        i = text.find(nb(ph))
        assert i >= 0, (name, ph)
        spans.append((i, i + len(nb(ph))))
    spans.sort()
    pieces, pos = [], 0
    for a, b in spans:
        if a > pos:
            pieces.append((text[pos:a], False))
        pieces.append((text[a:b], True))
        pos = b
    if pos < len(text):
        pieces.append((text[pos:], False))
    prev = head._r
    for t, bold in pieces:
        el = copy.deepcopy(tmpl)
        el.find(A + "t").text = t
        rpr = el.find(A + "rPr")
        rpr.set("b", "1" if bold else "0")
        fill = rpr.find(A + "solidFill")
        if fill is not None:
            fill.find(A + "srgbClr").set("val", "12294A" if bold else "1B2433")
        prev.addnext(el)
        prev = el

# stat captions
for name, lines in STATS.items():
    paras = by[name].text_frame.paragraphs
    for k, line in enumerate(lines, start=1):
        paras[k].runs[0].text = nb(line)

# footer
foot = by["Footer note"].text_frame.paragraphs[0].runs
assert foot[0].text.startswith("Value for")
foot[0].text = "Useful for drivers, service engineers, fleet operators and validation teams.  "


# ---- bigger text, key terms larger and bold -------------------------------------------------------------------
from pptx.util import Inches, Pt
BODY_PT, KEY_PT, HEAD_PT, BANNER_PT, STAT_PT = 11, 12, 11, 14, 13
for r in by["Header OUR PIPELINE"].text_frame.paragraphs[0].runs:
    r.font.size = Pt(BANNER_PT)
H, GAP, Y0 = 0.64, 0.05, 1.2
for i, c in enumerate(["2", "3", "4", "5", "6", "7", "P"]):
    y = Y0 + i * (H + GAP)
    card = by["Card " + c]
    card.top, card.height = Inches(y), Inches(H)
    num = by["Number " + c]                                  # the circles are empty markers now; drop them to widen the text
    num._element.getparent().remove(num._element)
    tb = by["Text " + c]
    tb.left, tb.top, tb.width, tb.height = Inches(7.62), Inches(y + 0.02), Inches(5.46), Inches(H - 0.04)
    bp = tb.text_frame._txBody.find(A + "bodyPr")
    for child in list(bp):
        bp.remove(child)                                      # no auto-resize: keep the box where we put it
    bp.set("anchor", "ctr")
    for k, r in enumerate(tb.text_frame.paragraphs[0].runs):
        r.font.size = Pt(HEAD_PT if k == 0 else (KEY_PT if r.font.bold else BODY_PT))
for n in ["Stat 1", "Stat 2", "Stat 3", "Stat 4"]:
    by[n].text_frame.paragraphs[0].runs[0].font.size = Pt(STAT_PT)

OUT.parent.mkdir(parents=True, exist_ok=True)
p.save(str(OUT))
print("saved", OUT)
for name, (h, b, _) in CARDS.items():
    print(name, len(h + b), "chars")
