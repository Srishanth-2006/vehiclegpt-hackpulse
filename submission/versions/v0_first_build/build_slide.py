"""Build the one-slide Round 1 submission (pointwise version) on the organizers' template.
python build_slide.py  ->  writes <Leader first name>_<Team>_<College>.pptx next to this script.
Team details are variables so the file can be rebuilt after a spelling change."""
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

LEADER = "Srishanth S"
LEADER_FIRST = "Srishanth"          # the portal file name uses the leader's first name
TEAM = "HackPulse"
COLLEGE = "Amrita Vishwa Vidyapeetham Coimbatore"

TEMPLATE = Path(r"C:\Users\Srishanth S\Desktop\Sri folder\Tata Elxi\case_study\Teliport S4_Submission Template.pptx")
OUTDIR = Path(__file__).resolve().parent
OUT = OUTDIR / f"{LEADER_FIRST}_{TEAM}_{COLLEGE}.pptx"

NAVY, BLUE, CYAN_TINT, GRAY, WHITE, INK, BORDER = "12294A", "0077B6", "E6F3FB", "5B6B7B", "FFFFFF", "1B2433", "C9D3DD"
FONT = "Calibri"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

# (heading, line 1, line 2): input to output, two short lines each
POINTS = [
    ("Input layer: vehicle data collection",
     "Read-only collectors read CAN/CAN-FD, VHAL, SOME/IP, UDS faults and logs.",
     "A simulated 28-day drive history stands in for a real car."),
    ("Storage layer: searchable history",
     "One SQLite store holds telemetry, events, logs and findings.",
     "28 days stay searchable; the assistant can only read it, never write."),
    ("Domain gate and rules",
     "A domain gate declines everyday requests (music, navigation) at once.",
     "Topics with no recorded data get a clear \u201cno data\u201d reply."),
    ("Understanding: views and a 0.5B model",
     "Rules, a classifier and a cache vote on the topic, statistic and time.",
     "On a split vote a 0.5B model fills a form; it never writes the answer."),
    ("Confidence check",
     "Cue words confirm tricky topics, e.g. battery temperature versus charge.",
     "If still unsure, the driver gets a multiple-choice question, not a guess."),
    ("Retrieval and analytics",
     "Verified rulebook and FAQ answers come first (0.1 s), then SQLite trends.",
     "Causes use calibrated effect sizes from a signed per-car rulebook."),
    ("Answer layer: user interaction",
     "Yes/No first, plain wording, and a note when the data is stored, not live.",
     "Guards allow only numbers, dates and causes found in the data."),
    ("Edge deployment: measured on a Raspberry Pi 5",
     "64-bit Linux, 2 cores: 0.38 s median for common questions, 1.3 GB memory.",
     "300 questions: 86% correct, 8% asked, 6% wrong (a best case, Pi 5)."),
    ("Safety and privacy",
     "No cloud calls; a read-only path with no route to vehicle actuators.",
     "Five isolation checks pass (process level); collected data is untrusted."),
    ("Learning and updates",
     "Knowledge files (FAQ, lexicon, signed rulebook) grow by adding only.",
     "Updates never replace good entries, so accuracy does not regress."),
]


def rgb(h):
    return RGBColor.from_string(h)


def run(par, text, size, bold=False, color=INK):
    r = par.add_run()
    r.text = text
    f = r.font
    f.name, f.size, f.bold = FONT, Pt(size), bold
    f.color.rgb = rgb(color)


def shape(slide, kind, x, y, w, h, fill=None, line=None, name=None, radius=None):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(0.75)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if name:
        s.name = name
    return s


def text_box(slide, x, y, w, h, name, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.03)
    tf.margin_top = tf.margin_bottom = Inches(0)
    tf.paragraphs[0].alignment = align
    return tb


def main():
    prs = Presentation(str(TEMPLATE))
    lst = prs.slides._sldIdLst            # keep only the content slide: one slide, as Round 1 asks
    first = lst[0]
    prs.part.drop_rel(first.rId)
    lst.remove(first)
    slide = prs.slides[0]
    for ph in list(slide.placeholders):
        if "OBJECT" in str(ph.placeholder_format.type):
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
    run(p, "VehicleGPT: a safety-first, on-device vehicle assistant", 24, True, NAVY)

    sub = text_box(slide, 2.75, 0.58, 9.45, 0.3, "Team details", MSO_ANCHOR.MIDDLE, PP_ALIGN.CENTER)
    run(sub.text_frame.paragraphs[0],
        "Case Study 5   |   Team %s   |   %s   |   Team leader: %s" % (TEAM, COLLEGE.replace(" Coimbatore", ", Coimbatore"), LEADER), 12, False, GRAY)

    cw, gap = 6.17, 0.19
    ch, rg, y0 = 1.08, 0.1, 1.02
    for i, (head, l1, l2) in enumerate(POINTS):
        col, row = divmod(i, 5)
        x = 0.4 + col * (cw + gap)
        y = y0 + row * (ch + rg)
        shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, cw, ch, fill=WHITE, line=BORDER, name="Card %d" % (i + 1), radius=0.06)
        badge = shape(slide, MSO_SHAPE.OVAL, x + 0.12, y + 0.12, 0.4, 0.4, fill=BLUE, name="Number %d" % (i + 1))
        btf = badge.text_frame
        btf.margin_left = btf.margin_right = btf.margin_top = btf.margin_bottom = 0
        btf.vertical_anchor = MSO_ANCHOR.MIDDLE
        btf.paragraphs[0].alignment = PP_ALIGN.CENTER
        run(btf.paragraphs[0], str(i + 1), 14, True, WHITE)

        h = text_box(slide, x + 0.64, y + 0.1, cw - 0.78, 0.36, "Heading %d" % (i + 1), MSO_ANCHOR.MIDDLE)
        run(h.text_frame.paragraphs[0], head, 14, True, NAVY)

        body = text_box(slide, x + 0.64, y + 0.5, cw - 0.78, 0.52, "Points %d" % (i + 1))
        btf = body.text_frame
        for j, line in enumerate([l1, l2]):
            par = btf.paragraphs[0] if j == 0 else btf.add_paragraph()
            par.space_after = Pt(2)
            pPr = par._p.get_or_add_pPr()
            pPr.set("marL", str(int(Inches(0.17))))
            pPr.set("indent", str(-int(Inches(0.17))))
            bu = etree.SubElement(pPr, A + "buChar")
            bu.set("char", "\u2022")
            run(par, line, 12, False, INK)

    foot = text_box(slide, 0.4, 6.95, 12.53, 0.42, "Footer note", MSO_ANCHOR.MIDDLE)
    par = foot.text_frame.paragraphs[0]
    run(par, "Value for drivers, service engineers, fleet operators and validation teams.  ", 10.5, True, NAVY)
    run(par, "Results use simulated data; the Pi 5 is faster than a Cortex-A5x board, so its timings are a best case.", 10.5, False, GRAY)

    prs.save(str(OUT))
    print("saved", OUT, "slides:", len(prs.slides))


if __name__ == "__main__":
    main()
