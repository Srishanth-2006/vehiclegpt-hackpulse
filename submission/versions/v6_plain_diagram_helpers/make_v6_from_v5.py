"""Version 6 = version 5 with (a) the diagram redrawn as real shapes with plain labels, in the SAME look as v5
(white boxes with coloured outlines, numbered badges, blue front end, green back end, orange decline boxes, green answer pill),
(b) a panel 'Extra helpers' with five built features, each with one line on how it helps, and
(c) a heading above the result boxes.
Nothing about real data is mentioned. Status words (built, off in our tests ...) keep the slide honest."""
import copy
import re
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

SUB = Path(r"C:\Users\Srishanth S\Desktop\Sri folder\Tata Elxi\submission\versions")
NAME = "Srishanth_HackPulse_Amrita Vishwa Vidyapeetham Coimbatore"
SRC = SUB / "v5_simple_plain" / (NAME + ".pptx")
OUT = SUB / "v6_plain_diagram_helpers" / (NAME + ".pptx")
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

# the v5 diagram palette
NAVY, BLUE, GREEN, ORANGE = "12294A", "0077B6", "0F7B5F", "C2410C"
BLUE_TINT, ORANGE_TINT, PANEL, SLATE, WHITE, INK, GRAY = "E6F3FB", "FFF1E6", "F7FAFC", "2C3C53", "FFFFFF", "1B2433", "5B6B7B"
FONT = "Calibri"


def rgb(h):
    return RGBColor.from_string(h)


def run(par, text, size, bold=False, color=INK):
    r = par.add_run()
    r.text = text
    f = r.font
    f.name, f.size, f.bold = FONT, Pt(size), bold
    f.color.rgb = rgb(color)
    return r


def box(slide, x, y, w, h, fill=None, line=None, name=None, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08, dash=False, lw=1.5):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(lw)
        if dash:
            s.line.dash_style = 4        # dash
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if name:
        s.name = name
    return s


def put(shape, paras, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margins=(0.05, 0.03, 0.05, 0.03)):
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = [Inches(m) for m in margins]
    for i, runs in enumerate(paras):
        par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        par.alignment = align
        for r in runs:
            run(par, *r)


def label(slide, x, y, w, h, runs, name, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tb.name = name
    put(tb, [runs], align=align, margins=(0.02, 0, 0.02, 0))
    return tb


def arrow(slide, pts, color=NAVY, width=2.0, name="arrow", dash=False):
    """polyline with an arrow head at the last point"""
    for k in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[k], pts[k + 1]
        c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        c.name = name
        c.line.color.rgb = rgb(color)
        c.line.width = Pt(width)
        if dash:
            c.line.dash_style = 4
        if k == len(pts) - 2:
            ln = c.line._get_or_add_ln()
            tail = etree.SubElement(ln, A + "tailEnd")
            tail.set("type", "triangle")
            tail.set("w", "med")
            tail.set("len", "med")


def badge(slide, x, y, n, color, d=0.2):
    b = box(slide, x, y, d, d, fill=color, name="Badge " + str(n), kind=MSO_SHAPE.OVAL)
    put(b, [[(str(n), 8.5, True, WHITE)]], margins=(0, 0, 0, 0))
    return b


def step_box(slide, x, y, w, h, n, title, body, color, tsz=10.5, bsz=9):
    """white box, coloured outline, number badge, bold title next to it, body text below"""
    b = box(slide, x, y, w, h, fill=WHITE, line=color, name="Box %d: %s" % (n, title))
    tf = b.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left, tf.margin_right, tf.margin_top, tf.margin_bottom = Inches(0.07), Inches(0.04), Inches(0.05), Inches(0.03)
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.LEFT
    p1._p.get_or_add_pPr().set("marL", str(int(Inches(0.25))))
    run(p1, title, tsz, True, NAVY)
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.LEFT
    p2.space_before = Pt(1)
    run(p2, body, bsz, False, INK)
    badge(slide, x + 0.07, y + 0.07, n, color)
    return b


p = Presentation(str(SRC))
s = p.slides[1]
by = {sh.name: sh for sh in s.shapes}
for n in ("Pipeline diagram", "Number 1"):          # the old picture and its overlay
    by[n]._element.getparent().remove(by[n]._element)

LX, LW = 0.2, 7.15
IX, IW, GAP = LX + 0.1, LW - 0.2, 0.2
BW = (IW - 4 * GAP) / 5
xs = [IX + i * (BW + GAP) for i in range(5)]

# ---------------- question bar ----------------
QY, QH = 1.5, 0.3
bar = box(s, LX, QY, LW, QH, fill=NAVY, name="Question in", radius=0.2)
put(bar, [[("QUESTION IN  ", 11, True, WHITE), ("Driver or service engineer asks in plain English, e.g. “Why did my range drop?”", 11, False, WHITE)]],
    align=PP_ALIGN.LEFT, margins=(0.4, 0, 0.05, 0))
badge(s, LX + 0.08, QY + 0.05, 1, BLUE)

# ---------------- step 1: understand the question (front end, blue) ----------------
FE_Y = QY + QH + 0.08
FB_H, DEC_H = 0.8, 0.5
FE_H = 0.24 + FB_H + 0.1 + DEC_H + 0.05
box(s, LX, FE_Y, LW, FE_H, fill=PANEL, line=BLUE, name="Step 1 panel", radius=0.04, lw=1.25)
label(s, IX, FE_Y + 0.03, IW, 0.2, [("STEP 1: UNDERSTAND THE QUESTION  ", 11, True, BLUE), ("(front end)", 10, False, GRAY)], "Step 1 label", align=PP_ALIGN.RIGHT)
fe = [
    ("Is it about the car?", "If not, a polite “no”."),
    ("Simple rules", "No music or shopping; no-data topics."),
    ("Quick checks agree", "Keywords, matcher, past cases."),
    ("Double-check the topic", "e.g. battery charge or heat?"),
    ("Sure enough?", "If not, it asks you to choose."),
]
FB_Y = FE_Y + 0.24
for i, (t, sub) in enumerate(fe):
    step_box(s, xs[i], FB_Y, BW, FB_H, i + 1, t, sub, NAVY if False else BLUE)
    if i < 4:
        arrow(s, [(xs[i] + BW + 0.01, FB_Y + FB_H / 2), (xs[i + 1] - 0.01, FB_Y + FB_H / 2)], color=NAVY, name="step arrow")
DEC_Y = FB_Y + FB_H + 0.1
for i, (t, sub) in enumerate([("Not about the car: ", "polite decline."), ("No data: ", "a clear “no data” reply.")]):
    d = box(s, xs[i], DEC_Y, BW, DEC_H, fill=ORANGE_TINT, line=ORANGE, name="Decline " + str(i + 1))
    put(d, [[(t, 9.5, True, ORANGE), (sub, 9, False, INK)]], align=PP_ALIGN.LEFT, margins=(0.07, 0.02, 0.04, 0.02))
    arrow(s, [(xs[i] + BW / 2, FB_Y + FB_H + 0.01), (xs[i] + BW / 2, DEC_Y - 0.01)], color=ORANGE, width=1.75, name="decline arrow")
mdl_w = 2 * BW + GAP
m = box(s, xs[2], DEC_Y, mdl_w, DEC_H, fill=BLUE_TINT, line=BLUE, name="Small AI model")
put(m, [[("Small AI model, only if the checks disagree: ", 9, True, NAVY),
         ("fills a short form, never writes the answer.", 9, False, INK)]], align=PP_ALIGN.LEFT, margins=(0.08, 0.02, 0.05, 0.02))
arrow(s, [(xs[2] + BW / 2, FB_Y + FB_H + 0.01), (xs[2] + BW / 2, DEC_Y - 0.01)], color=BLUE, width=1.75, name="to model")
arrow(s, [(xs[3] + BW / 2, DEC_Y - 0.01), (xs[3] + BW / 2, FB_Y + FB_H + 0.01)], color=BLUE, width=1.75, name="from model")

# ---------------- step 2: answer from stored data only (back end, green) ----------------
BE_Y = FE_Y + FE_H + 0.06
BB_H = 0.74
BE_H = 0.24 + BB_H + 0.08
box(s, LX, BE_Y, LW, BE_H, fill=PANEL, line=GREEN, name="Step 2 panel", radius=0.04, lw=1.25)
label(s, IX, BE_Y + 0.03, IW, 0.2, [("STEP 2: ANSWER FROM STORED DATA ONLY  ", 11, True, GREEN), ("(back end; no AI writes the answer)", 10, False, GRAY)], "Step 2 label")
be = [        # shown right to left, like v5: box 6 on the right, box 10 on the left
    (6, "Rulebook and FAQ answer", "Checked first, about 0.1 s."),
    (7, "Fetch stored data", "Reads the local database."),
    (8, "Find the reasons", "Trends; what came before a warning."),
    (9, "Fact check", "Only facts found in the data."),
    (10, "Plain answer", "Yes/No first; says if data is stored."),
]
BB_Y = BE_Y + 0.24
for k, (n, t, sub) in enumerate(be):
    col = 4 - k
    step_box(s, xs[col], BB_Y, BW, BB_H, n, t, sub, GREEN)
    if k < 4:
        arrow(s, [(xs[col] - 0.01, BB_Y + BB_H / 2), (xs[col - 1] + BW + 0.01, BB_Y + BB_H / 2)], color=GREEN, name="step arrow")
# front end -> back end
arrow(s, [(xs[4] + BW / 2, FB_Y + FB_H + 0.01), (xs[4] + BW / 2, BB_Y - 0.01)], color=NAVY, width=2.0, name="to step 2")

# answer pill and legend
PY = BE_Y + BE_H + 0.05
pill = box(s, IX - 0.1, PY, 1.6, 0.24, fill=GREEN, name="Answer to the driver", radius=0.3)
put(pill, [[("ANSWER TO THE DRIVER", 9, True, WHITE)]], margins=(0.02, 0, 0.02, 0))
arrow(s, [(xs[0] + BW / 2, BB_Y + BB_H + 0.01), (xs[0] + BW / 2, PY - 0.01)], color=GREEN, width=1.75, name="to driver")
leg = [("data flow", NAVY), ("decline", ORANGE), ("model", BLUE)]
lx = IX + 1.65
for t, c in leg:
    box(s, lx, PY + 0.08, 0.08, 0.08, fill=c, name="Legend " + t, kind=MSO_SHAPE.RECTANGLE)
    label(s, lx + 0.11, PY + 0.04, 0.9, 0.16, [(t, 8.5, False, GRAY)], "Legend text " + t)
    lx += 0.2 + 0.065 * len(t) + 0.1
label(s, lx, PY + 0.04, 1.0, 0.16, [("- - -  add-only", 8.5, False, GRAY)], "Legend add-only")

# ---------------- car data (runs separately, slate) ----------------
DT_Y = PY + 0.24 + 0.06
DB_H = 0.46
DT_H = 0.22 + DB_H + 0.07
box(s, LX, DT_Y, LW, DT_H, fill=WHITE, line=SLATE, name="Car data panel", radius=0.05, lw=1.25)
label(s, IX, DT_Y + 0.03, 4.8, 0.2, [("CAR DATA  ", 10.5, True, SLATE), ("runs separately, read-only, no route to the car's controls", 10, False, GRAY)], "Car data label")
DB_Y = DT_Y + 0.22
items = [        # (first column, columns wide, title, sub, dashed)
    (0, 1, "Car units (ECUs)", "safety-critical", False),
    (1, 2, "Read-only collectors", "CAN, VHAL, SOME/IP, UDS, logs", False),
    (3, 1, "Local database", "28 days; add-only", False),
    (4, 1, "Rulebook, FAQ", "signed; add-only", True),
]
for c0, nc, t, sub, dash in items:
    w = nc * BW + (nc - 1) * GAP
    b = box(s, xs[c0], DB_Y, w, DB_H, fill=WHITE, line=NAVY, name="Car data: " + t, dash=dash)
    put(b, [[(t, 10, True, NAVY)], [(sub, 9, False, INK)]], margins=(0.03, 0.01, 0.03, 0.01))
for a, b_ in ((0, 1), (1, 2)):
    x1 = xs[items[a][0]] + items[a][1] * BW + (items[a][1] - 1) * GAP
    arrow(s, [(x1 + 0.01, DB_Y + DB_H / 2), (xs[items[b_][0]] - 0.01, DB_Y + DB_H / 2)], color=NAVY, width=1.75, name="data arrow")
# stored data and rulebook feed the back end
arrow(s, [(xs[3] + BW / 2, DB_Y - 0.01), (xs[3] + BW / 2, BB_Y + BB_H + 0.01)], color=SLATE, width=1.75, name="data feeds step 2")
arrow(s, [(xs[4] + BW / 2, DB_Y - 0.01), (xs[4] + BW / 2, BB_Y + BB_H + 0.01)], color=SLATE, width=1.75, name="rulebook feeds step 2", dash=True)

# ---------------- extra helpers ----------------
EX_Y = DT_Y + DT_H + 0.06
EX_H = 7.07 - EX_Y
box(s, LX, EX_Y, LW, EX_H, fill=BLUE_TINT, line=BLUE, name="Extra helpers panel", radius=0.05, lw=1.25)
label(s, IX, EX_Y + 0.025, IW, 0.2, [("EXTRA HELPERS  ", 11, True, BLUE), ("(what each one does for you)", 10, False, GRAY)], "Extra helpers label")
helpers = [
    ("Automatic warnings: ", "speaks up first on faults, overheating or low tire pressure, without being asked."),
    ("Data quality warnings: ", "flags a stuck sensor or missing data in the answer, so a bad number is not trusted."),
    ("Answer cache: ", "a repeat question is answered at once from memory (built; off in our tests)."),
    ("Difficulty levels: ", "easy questions get a quick lookup, hard “why” questions a wider search."),
    ("Recipe cache: ", "remembers a question's topic, never the answer, so data stays live (built; no gain shown yet)."),
]
tb = s.shapes.add_textbox(Inches(IX), Inches(EX_Y + 0.22), Inches(IW), Inches(EX_H - 0.24))
tb.name = "Extra helpers list"
tf = tb.text_frame
tf.word_wrap = True
tf.vertical_anchor = MSO_ANCHOR.TOP
tf.margin_left = tf.margin_right = Inches(0.02)
tf.margin_top = tf.margin_bottom = Inches(0)
for i, (nm, txt) in enumerate(helpers):
    par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    par.space_after = Pt(1)
    run(par, nm, 10.5, True, NAVY)
    run(par, txt, 10.5, False, INK)

# ---- two small wording additions on the right-hand cards (same look as v5: bold key phrases) ----
NB = chr(160)


def nb(t):
    t = re.sub(r"(\d) (s|GB|MB|days|V)\b", lambda m: m.group(1) + NB + m.group(2), t)
    return re.sub(r"(\d) of (\d)", lambda m: m.group(1) + NB + "of" + NB + m.group(2), t)


def reword(card, body, phrases):
    par = by[card].text_frame.paragraphs[0]
    runs = par.runs
    head = runs[0]
    tmpl = copy.deepcopy([r for r in runs[1:] if not r.font.bold][-1]._r)
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    text = nb(body)
    spans = sorted((text.find(nb(ph)), text.find(nb(ph)) + len(nb(ph))) for ph in phrases)
    assert all(a >= 0 for a, _ in spans), (card, phrases)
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
        rpr.set("sz", "1200" if bold else "1100")
        fill = rpr.find(A + "solidFill")
        if fill is not None:
            fill.find(A + "srgbClr").set("val", NAVY if bold else INK)
        prev.addnext(el)
        prev = el


reword("Text 3", "A small model (Qwen2.5-0.5B, fine-tuned, 8-bit, 531 MB) only reads the question and fills a short form, "
                 "so it never makes up an answer. The most accurate of six (1.5B) needs about 2.35 GB: too big for this device.",
       ["only reads the question and fills a short form", "needs about 2.35 GB"])
reword("Text P", "No data leaves the device. The rulebook is signed and log text is cleaned of fake instructions. "
                 "The assistant can only read car data, never control the car. 5 of 5 safety tests passed (on a PC, not in a car).",
       ["No data leaves the device", "never control the car"])

# ---- heading above the result boxes (a little less card height makes room for it) ----
H2, GAP2, Y02 = 0.6, 0.05, 1.46
for i, c in enumerate(["2", "3", "4", "5", "6", "7", "P"]):
    y = Y02 + i * (H2 + GAP2)
    by["Card " + c].top, by["Card " + c].height = Inches(y), Inches(H2)
    by["Text " + c].top, by["Text " + c].height = Inches(y + 0.02), Inches(H2 - 0.04)
res_y = Y02 + 6 * (H2 + GAP2) + H2 + 0.03
label(s, 7.55, res_y, 5.6, 0.2, [("RESULTS  ", 10.5, True, BLUE), ("on a Raspberry Pi 5 (2 cores), 300 test questions", 10, True, NAVY)], "Results heading")

OUT.parent.mkdir(parents=True, exist_ok=True)
p.save(str(OUT))
print("saved", OUT, "| extras panel", round(EX_Y, 2), "to 7.07 (height", round(EX_H, 2), ")")
