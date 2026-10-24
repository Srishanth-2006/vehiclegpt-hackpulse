"""Version 6 = version 5 with (a) the diagram redrawn as real shapes with plain labels and bigger text, and
(b) a panel 'Extra helpers' with five built features, each with one line on how it helps.
Nothing about real data is mentioned. Status words (built, off in our tests ...) keep the slide honest."""
import copy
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

NAVY, BLUE, CYAN_TINT, GRAY, GRAY_TINT, WHITE, INK = "12294A", "0077B6", "E6F3FB", "5B6B7B", "F3F4F6", "FFFFFF", "1B2433"
AMBER, AMBER_TINT, AMBER_TEXT, BORDER, GREEN = "D97706", "FFF4D6", "5A3E00", "C9D3DD", "0F6E56"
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


def box(slide, x, y, w, h, fill=None, line=None, name=None, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08, dash=False, lw=0.75):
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


def arrow(slide, pts, color=NAVY, width=1.75, name="arrow", dash=False):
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
bar = box(s, LX, 1.5, LW, 0.3, fill=NAVY, name="Question in")
put(bar, [[("QUESTION IN  ", 11, True, WHITE), ("Driver or service engineer asks in plain English, e.g. “Why did my range drop?”", 11, False, WHITE)]], align=PP_ALIGN.LEFT, margins=(0.1, 0, 0.05, 0))

# ---------------- step 1: understand the question ----------------
FE_Y, FE_H = 1.85, 1.76
box(s, LX, FE_Y, LW, FE_H, fill=CYAN_TINT, line=BLUE, name="Step 1 panel", radius=0.04)
label(s, IX, FE_Y + 0.03, IW, 0.22, [("STEP 1: UNDERSTAND THE QUESTION  ", 11, True, BLUE), ("(front end)", 10, False, GRAY)], "Step 1 label")
fe = [
    ("Is it about the car?", "If not, a polite “no”."),
    ("Simple rules", "No shopping or music; some topics have no data."),
    ("Quick checks agree", "Keywords, a matcher and past similar questions."),
    ("Double-check the topic", "For example battery charge or battery heat?"),
    ("Sure enough?", "If not, it asks you to choose."),
]
BY, BH = FE_Y + 0.27, 0.9
for i, (t, sub) in enumerate(fe):
    b = box(s, xs[i], BY, BW, BH, fill=BLUE, name="Step 1: " + t)
    put(b, [[(t, 10.5, True, WHITE)], [(sub, 9.5, False, WHITE)]])
    if i < 4:
        arrow(s, [(xs[i] + BW + 0.01, BY + BH / 2), (xs[i + 1] - 0.01, BY + BH / 2)], color=NAVY, width=2.25, name="step arrow")
HY, HH = BY + BH + 0.06, 0.46
decl = box(s, xs[0], HY, 2 * BW + GAP, HH, fill=AMBER_TINT, line=AMBER, name="Decline")
put(decl, [[("Not about the car, or no data: ", 10, True, AMBER_TEXT), ("polite decline or a clear “no data” reply.", 10, False, AMBER_TEXT)]])
ai = box(s, xs[2], HY, 3 * BW + 2 * GAP, HH, fill=WHITE, line=BLUE, name="Small AI model")
put(ai, [[("Small AI model helps only if the quick checks disagree: ", 10, True, BLUE), ("it fills a short form and never writes the answer.", 10, False, INK)]])

# down arrow between the steps
box(s, LX + LW / 2 - 0.12, FE_Y + FE_H + 0.0, 0.24, 0.15, fill=NAVY, name="to step 2", kind=MSO_SHAPE.DOWN_ARROW)

# ---------------- step 2: answer from stored data ----------------
BE_Y, BE_H = FE_Y + FE_H + 0.13, 1.02
box(s, LX, BE_Y, LW, BE_H, fill=GRAY_TINT, line=NAVY, name="Step 2 panel", radius=0.04)
label(s, IX, BE_Y + 0.03, IW, 0.22, [("STEP 2: ANSWER FROM STORED DATA ONLY  ", 11, True, NAVY), ("(back end; no AI writes the answer)", 10, False, GRAY)], "Step 2 label")
be = [
    ("Rulebook and FAQ answer", "Checked first, about 0.1 s."),
    ("Fetch stored data", "Reads the local database, read-only."),
    ("Find the reasons", "Trends and what came before a warning."),
    ("Fact check", "Only facts found in the data."),
    ("Plain answer", "Yes/No first; says if data is stored, not live."),
]
KY, KH = BE_Y + 0.27, 0.7
for i, (t, sub) in enumerate(be):
    b = box(s, xs[i], KY, BW, KH, fill=NAVY, name="Step 2: " + t)
    put(b, [[(t, 10.5, True, WHITE)], [(sub, 9.5, False, WHITE)]])
    if i < 4:
        arrow(s, [(xs[i] + BW + 0.01, KY + KH / 2), (xs[i + 1] - 0.01, KY + KH / 2)], color=BLUE, width=2.25, name="step arrow")

# ---------------- car data (runs separately) ----------------
DT_Y, DT_H = BE_Y + BE_H + 0.13, 0.7
box(s, LX, DT_Y, LW, DT_H, fill=WHITE, line=BORDER, name="Car data panel", radius=0.05)
box(s, LX + LW - 1.0, BE_Y + BE_H + 0.0, 0.24, 0.17, fill=GRAY, name="data feeds step 2", kind=MSO_SHAPE.UP_ARROW)
label(s, IX, DT_Y + 0.03, IW, 0.2, [("CAR DATA  ", 10.5, True, GRAY), ("runs separately, read-only, no route to the car's controls", 10, False, GRAY)], "Car data label")
dy, dh = DT_Y + 0.25, 0.4
dw = [1.4, 1.95, 1.65, 1.5]
dx, items = IX, [
    ("Car units (ECUs)", "safety-critical", GRAY, WHITE, None, False),
    ("Read-only collectors", "CAN, VHAL, SOME/IP, UDS, logs", CYAN_TINT, BLUE, BLUE, False),
    ("Local database", "28 days, only added to", NAVY, WHITE, None, False),
    ("Rulebook, FAQ, words", "signed rulebook, word list", WHITE, NAVY, NAVY, True),
]
rem = IW - sum(dw)
g = rem / 3
for k, (t, sub, fill, tc, line, dash) in enumerate(items):
    b = box(s, dx, dy, dw[k], dh, fill=fill, line=line, name="Car data: " + t, dash=dash)
    put(b, [[(t, 10, True, tc)], [(sub, 9, False, tc)]], margins=(0.03, 0.01, 0.03, 0.01))
    if k < 2:
        arrow(s, [(dx + dw[k] + 0.01, dy + dh / 2), (dx + dw[k] + g - 0.01, dy + dh / 2)], color=NAVY, width=1.75, name="data arrow")
    dx += dw[k] + g

# ---------------- extra helpers ----------------
EX_Y = DT_Y + DT_H + 0.06
EX_H = 7.07 - EX_Y
box(s, LX, EX_Y, LW, EX_H, fill=WHITE, line=BLUE, name="Extra helpers panel", radius=0.05, lw=1.0)
label(s, IX, EX_Y + 0.03, IW, 0.2, [("EXTRA HELPERS  ", 11, True, BLUE), ("(what each one does for you)", 10, False, GRAY)], "Extra helpers label")
helpers = [
    ("Automatic warnings: ", "speaks up first on faults, overheating or low tire pressure, without being asked."),
    ("Data quality warnings: ", "flags a stuck sensor or missing data in the answer, so a bad number is not trusted."),
    ("Answer cache: ", "a repeat question is answered at once from memory (built; off in our tests)."),
    ("Difficulty levels: ", "easy questions get a quick lookup, hard “why” questions a wider search."),
    ("Recipe cache: ", "remembers a question's topic, never the answer, so data stays live (built; no gain shown yet)."),
]
tb = s.shapes.add_textbox(Inches(IX), Inches(EX_Y + 0.25), Inches(IW), Inches(EX_H - 0.28))
tb.name = "Extra helpers list"
tf = tb.text_frame
tf.word_wrap = True
tf.vertical_anchor = MSO_ANCHOR.TOP
tf.margin_left = tf.margin_right = Inches(0.02)
tf.margin_top = tf.margin_bottom = Inches(0)
for i, (nm, txt) in enumerate(helpers):
    par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    par.space_after = Pt(2)
    run(par, nm, 11, True, NAVY)
    run(par, txt, 11, False, INK)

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
print("saved", OUT, "| extras panel", round(EX_Y, 2), "to 7.07")
