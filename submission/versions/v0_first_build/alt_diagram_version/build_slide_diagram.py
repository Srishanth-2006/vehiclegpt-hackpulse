"""Build the one-slide Round 1 submission on the organizers' template.
python build.py  ->  writes ../../../../Tata Elxi/submission/<Leader>_<Team>_<College>.pptx (path set below)
Team details are variables so the file can be rebuilt after a spelling change."""
import copy
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

LEADER = "Srishanth S"
LEADER_FIRST = "Srishanth"          # the portal file name uses the leader's first name
TEAM = "HackPulse"
COLLEGE = "Amrita Vishwa Vidyapeetham Coimbatore"

TEMPLATE = Path(r"C:\Users\Srishanth S\Desktop\Sri folder\Tata Elxi\case_study\Teliport S4_Submission Template.pptx")
OUTDIR = Path(r"C:\Users\Srishanth S\Desktop\Sri folder\Tata Elxi\submission")
OUT = OUTDIR / f"{LEADER_FIRST}_{TEAM}_{COLLEGE}.pptx"

NAVY, BLUE, CYAN_TINT, AMBER, AMBER_TINT, GRAY, GRAY_TINT, WHITE, INK = (
    "12294A", "0077B6", "E6F3FB", "F2A900", "FFF4D6", "5B6B7B", "F3F4F6", "FFFFFF", "1B2433")
FONT = "Calibri"


def rgb(h):
    return RGBColor.from_string(h)


def style_runs(par, text, size, bold=False, color=INK, italic=False):
    r = par.add_run()
    r.text = text
    f = r.font
    f.name, f.size, f.bold, f.italic = FONT, Pt(size), bold, italic
    f.color.rgb = rgb(color)
    return r


def add_shape(slide, kind, x, y, w, h, fill=None, line=None, line_w=0.75, name=None, radius=None):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(line_w)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if name:
        s.name = name
    return s


def fill_text(shape, paras, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE, margins=(0.08, 0.04, 0.08, 0.04), space_after=0):
    """paras: list of list-of-(text,size,bold,color[,italic]) runs, one inner list per paragraph."""
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = [Inches(m) for m in margins]
    for i, runs in enumerate(paras):
        par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        par.alignment = align
        par.space_after = Pt(space_after)
        for run in runs:
            style_runs(par, *run)


def text_box(slide, x, y, w, h, paras, name, **kw):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tb.name = name
    fill_text(tb, paras, **kw)
    return tb


def arrow(slide, x1, y1, x2, y2, color=GRAY, width=1.5, name="arrow"):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.name = name
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    tail = etree.SubElement(ln, "{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd")
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return c


def mini(slide, x, y, w, h, title, sub, fill, name, title_size=12, sub_size=10.5):
    s = add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill=fill, name=name, radius=0.12)
    fill_text(s, [[(title, title_size, True, WHITE)], [(sub, sub_size, False, WHITE)]], align=PP_ALIGN.CENTER, margins=(0.05, 0.03, 0.05, 0.03))
    return s


def card(slide, x, y, w, h, title, name, fill=WHITE, line="C9D3DD"):
    s = add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill=fill, line=line, name=name, radius=0.05)
    text_box(slide, x + 0.08, y + 0.04, w - 0.16, 0.3, [[(title, 13, True, BLUE)]], name + " title", margins=(0.04, 0.0, 0.04, 0.0), anchor=MSO_ANCHOR.TOP)
    return s


def bullets(slide, x, y, w, h, items, name, size=11.5):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.0)
    for i, t in enumerate(items):
        par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        par.space_after = Pt(3)
        pPr = par._p.get_or_add_pPr()
        pPr.set("marL", str(int(Inches(0.16))))
        pPr.set("indent", str(-int(Inches(0.16))))
        bu = etree.SubElement(pPr, "{http://schemas.openxmlformats.org/drawingml/2006/main}buChar")
        bu.set("char", "\u2022")
        style_runs(par, t, size, False, INK)
    return tb


def main():
    prs = Presentation(str(TEMPLATE))
    # keep only the content slide (slide 2): one slide, as the Round 1 format asks
    lst = prs.slides._sldIdLst
    first = lst[0]
    prs.part.drop_rel(first.rId)
    lst.remove(first)
    slide = prs.slides[0]

    # remove the empty content placeholder; reuse the title placeholder for the header
    for ph in list(slide.placeholders):
        if ph.placeholder_format.type is not None and "OBJECT" in str(ph.placeholder_format.type):
            ph._element.getparent().remove(ph._element)
    title = slide.shapes.title
    title.left, title.top, title.width, title.height = Inches(2.75), Inches(0.08), Inches(9.45), Inches(0.5)
    tf = title.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    style_runs(p, "VehicleGPT: a safety-first, on-device vehicle assistant", 24, True, NAVY)
    text_box(slide, 2.75, 0.58, 9.45, 0.3,
             [[("Case Study 5   |   Team %s   |   %s   |   Team leader: %s" % (TEAM, COLLEGE.replace(" Coimbatore", ", Coimbatore"), LEADER), 12, False, GRAY)]],
             "Team details", align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margins=(0.04, 0, 0.04, 0))

    # ---------------- left panel: architecture ----------------
    text_box(slide, 0.4, 1.02, 7.3, 0.34,
             [[("Architecture: understand first, answer only from stored data", 14, True, NAVY)]],
             "Architecture heading", margins=(0.04, 0, 0.04, 0), anchor=MSO_ANCHOR.MIDDLE)

    # layer 1: front end
    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 0.4, 1.42, 7.3, 1.2, fill=CYAN_TINT, line=BLUE, name="Front end panel", radius=0.06)
    text_box(slide, 0.5, 1.45, 7.1, 0.28, [[("1  Front end: understand the question", 12, True, BLUE), ("   (driver or service engineer, in plain language)", 10.5, False, GRAY)]],
             "Front end label", margins=(0.04, 0, 0.04, 0), anchor=MSO_ANCHOR.MIDDLE)
    xs = [0.51, 2.33, 4.15, 5.97]
    for x, t, s_ in zip(xs, ["Domain gate", "Fixed rules", "Views + reader", "Cue checks"],
                        ["About the car?", "Nav, shop, no data", "0.5B fills a form", "Battery, compare"]):
        mini(slide, x, 1.78, 1.62, 0.7, t, s_, BLUE, "Front end: " + t, title_size=11.5, sub_size=10)
    for a, b in zip(xs[:-1], xs[1:]):
        arrow(slide, a + 1.62, 2.13, b, 2.13, color=BLUE, width=2, name="front end arrow")

    # exit callout between the layers
    arrow(slide, 2.2, 2.62, 2.2, 3.2, color=NAVY, width=2, name="front to back")
    s = add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 2.45, 2.7, 5.25, 0.46, fill=AMBER_TINT, line=AMBER, name="Unsure exit", radius=0.15)
    fill_text(s, [[("Unsure, no data or off-topic: ", 10.5, True, "5A3E00"), ("ask a choice or decline. Nothing is looked up.", 10.5, False, "5A3E00")]], margins=(0.08, 0.02, 0.08, 0.02))

    # layer 2: back end
    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 0.4, 3.22, 7.3, 1.2, fill=GRAY_TINT, line=NAVY, name="Back end panel", radius=0.06)
    text_box(slide, 0.5, 3.25, 7.1, 0.28, [[("2  Back end: answer from verified, stored data", 12, True, NAVY), ("   (no model writes the answer)", 10.5, False, GRAY)]],
             "Back end label", margins=(0.04, 0, 0.04, 0), anchor=MSO_ANCHOR.MIDDLE)
    for x, t, s_ in zip(xs, ["Verified answer", "Fetch + causes", "Guards", "Plain wording"],
                        ["Rulebook, FAQ, 0.1 s", "SQLite, effect sizes", "Only stored facts", "Yes/No first"]):
        mini(slide, x, 3.58, 1.62, 0.7, t, s_, NAVY, "Back end: " + t, title_size=11.5, sub_size=10)
    for a, b in zip(xs[:-1], xs[1:]):
        arrow(slide, a + 1.62, 3.93, b, 3.93, color=NAVY, width=2, name="back end arrow")

    # layer 3: data path
    arrow(slide, 6.4, 4.92, 6.4, 4.44, color=GRAY, width=2, name="data to back end")
    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 0.4, 4.9, 7.3, 0.65, fill=WHITE, line="C9D3DD", name="Data path panel", radius=0.1)
    b1 = add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 0.5, 4.97, 1.75, 0.51, fill=GRAY, name="Vehicle ECUs", radius=0.15)
    fill_text(b1, [[("Vehicle ECUs", 11, True, WHITE)], [("safety-critical", 10, False, WHITE)]], align=PP_ALIGN.CENTER, margins=(0.03, 0.02, 0.03, 0.02))
    arrow(slide, 2.25, 5.22, 2.75, 5.22, color=NAVY, width=2, name="one-way read")
    b2 = add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 2.77, 4.97, 3.2, 0.51, fill=CYAN_TINT, line=BLUE, name="Collectors", radius=0.15)
    fill_text(b2, [[("Read-only collectors", 11, True, BLUE)], [("CAN, VHAL, SOME/IP, UDS, logs", 10, False, INK)]], align=PP_ALIGN.CENTER, margins=(0.03, 0.02, 0.03, 0.02))
    arrow(slide, 5.97, 5.22, 6.15, 5.22, color=NAVY, width=2, name="to store")
    b3 = add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 6.17, 4.97, 1.43, 0.51, fill=NAVY, name="SQLite store", radius=0.15)
    fill_text(b3, [[("SQLite", 11, True, WHITE)], [("28 days kept", 10, False, WHITE)]], align=PP_ALIGN.CENTER, margins=(0.03, 0.02, 0.03, 0.02))

    # ---------------- right column ----------------
    rx, rw = 7.9, 5.03
    card(slide, rx, 1.02, rw, 1.62, "Data and storage", "Card data")
    bullets(slide, rx + 0.1, 1.38, rw - 0.2, 1.25, [
        "CAN/CAN-FD (DBC), Android VHAL, SOME/IP, UDS fault codes and logs go into one SQLite store",
        "28 days of history searchable in the demo (9,060 readings)",
        "Decoding checked: 144 of 144 values; 1000 of 1000 CAN frames on the Pi"], "Data bullets", size=11.5)

    card(slide, rx, 2.72, rw, 1.3, "Why a small 0.5B model", "Card model")
    bullets(slide, rx + 0.1, 3.08, rw - 0.2, 0.95, [
        "Qwen2.5-0.5B, LoRA fine-tuned, 8-bit (531 MB), on 64-bit Linux",
        "It only fills a form (topic, statistic, time); it never writes the answer",
        "Answers come from verified data, not model guesses"], "Model bullets", size=11.5)

    card(slide, rx, 4.1, rw, 1.45, "Measured on a Raspberry Pi 5 (2 cores, 300 questions)", "Card measured")
    stats = [("0.38 s", "median for common questions, all under 2 s"), ("1.3 GB", "assistant plus model, limit 2 GB"), ("86%", "correct; 8% asked, 6% wrong")]
    for i, (big, small) in enumerate(stats):
        sx = rx + 0.1 + i * 1.62
        text_box(slide, sx, 4.42, 1.55, 0.48, [[(big, 26, True, NAVY)]], "Stat " + big, margins=(0.02, 0, 0.02, 0), anchor=MSO_ANCHOR.MIDDLE)
        text_box(slide, sx, 4.9, 1.55, 0.6, [[(small, 10.5, False, GRAY)]], "Stat label " + big, margins=(0.02, 0, 0.02, 0), anchor=MSO_ANCHOR.TOP)

    # ---------------- bottom strip ----------------
    pillars = [
        ("Local and private", "No cloud calls. Signed per-car rulebook; collected data treated as untrusted."),
        ("Safety isolated", "Read-only data path, no route to actuators; 5 isolation checks pass (process level)."),
        ("Explains causes", "Trends and anomalies with calibrated effect sizes, e.g. cold weather and heating."),
        ("Grows without breaking", "Knowledge files are add-only; it asks or declines instead of guessing."),
    ]
    pw, gap = 3.0, 0.177
    for i, (t, d) in enumerate(pillars):
        px = 0.4 + i * (pw + gap)
        s = add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, px, 5.75, pw, 1.1, fill=CYAN_TINT, name="Pillar " + t, radius=0.08)
        fill_text(s, [[(t, 14, True, NAVY)], [(d, 12, False, INK)]], anchor=MSO_ANCHOR.TOP, margins=(0.12, 0.07, 0.1, 0.04), space_after=2)

    text_box(slide, 0.4, 6.95, 12.53, 0.42,
             [[("Value for drivers, service engineers, fleet operators and validation teams.  ", 10.5, True, NAVY),
               ("Results use simulated data; the Pi 5 is faster than a Cortex-A5x board, so its timings are a best case.", 10.5, False, GRAY)]],
             "Footer note", margins=(0.04, 0, 0.04, 0), anchor=MSO_ANCHOR.MIDDLE)

    OUTDIR.mkdir(exist_ok=True)
    prs.save(str(OUT))
    print("saved", OUT, "slides:", len(prs.slides))


if __name__ == "__main__":
    main()
