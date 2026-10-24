"""Version 3 = version 2 + the key phrase of each right-hand card in bold, so a judge who skims gets the point.
No wording, number, picture or layout is changed."""
import copy
from pathlib import Path

from pptx import Presentation

SUB = Path(r"C:\Users\Srishanth S\Desktop\Sri folder\Tata Elxi\submission\versions")
NAME = "Srishanth_HackPulse_Amrita Vishwa Vidyapeetham Coimbatore"
SRC = SUB / "v2_cover_plus_slide" / (NAME + ".pptx")
OUT = SUB / "v3_key_phrases_bold" / (NAME + ".pptx")
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

KEY = {
    "Text 2": ["Read-only collectors", "Simulated ECUs"],
    "Text 3": ["only fills a form", "needs about 2.35 GB with the OS"],
    "Text 4": ["Verified rulebook and FAQ answer first (0.1 s)", "unexplained share is stated"],
    "Text 5": ["28 days searchable, 9,060 readings"],
    "Text 6": ["64-bit Linux, no cloud"],
    "Text 7": ["Replies start Yes/No", "asks a multiple-choice question"],
    "Text P": ["No cloud calls", "5 of 5 isolation checks"],
}

p = Presentation(str(SRC))
s = p.slides[1]
by = {sh.name: sh for sh in s.shapes}
for name, phrases in KEY.items():
    para = by[name].text_frame.paragraphs[0]
    runs = para.runs                         # run 0 is the bold heading; the rest is body text, sometimes split in pieces
    for extra in runs[2:]:                   # merge the pieces into one run (same look; they share one format)
        assert extra.font.bold in (False, None) and extra.font.size == runs[1].font.size, name
        runs[1].text = runs[1].text + extra.text
        extra._r.getparent().remove(extra._r)
    body = para.runs[1]
    text, r_el = body.text, body._r
    # cut points, in text order
    spans = []
    for ph in phrases:
        i = text.replace(chr(160), ' ').find(ph)      # the team's text has non-breaking spaces; match through them (same length)
        assert i >= 0, (name, ph)
        spans.append((i, i + len(ph)))
    spans.sort()
    pieces, pos = [], 0
    for a, b in spans:
        assert a >= pos, (name, "overlapping phrases")
        if a > pos:
            pieces.append((text[pos:a], False))
        pieces.append((text[a:b], True))
        pos = b
    if pos < len(text):
        pieces.append((text[pos:], False))
    prev = r_el
    for k, (t, bold) in enumerate(pieces):
        el = r_el if k == 0 else copy.deepcopy(r_el)
        if k > 0:
            prev.addnext(el)
        el.find(A + "t").text = t
        rpr = el.find(A + "rPr")
        rpr.set("b", "1" if bold else "0")
        fill = rpr.find(A + "solidFill")
        if fill is not None:
            fill.find(A + "srgbClr").set("val", "12294A" if bold else "1B2433")
        prev = el

OUT.parent.mkdir(parents=True, exist_ok=True)
p.save(str(OUT))
print("saved", OUT, "| slides:", len(p.slides))
