"""Version 2: the team's v1 deck with small judge-readability edits. v1 is left untouched.
Edits: (1) one-line 'the idea' banner replaces the 'OUR PIPELINE' label; (2) right cards say 'Output N' (the numbers no longer clash
with the diagram's step numbers); (3) 'speech' no longer reads as built; (4) the cover shows the college."""
import copy
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

SUB = Path(r"C:\Users\Srishanth S\Desktop\Sri folder\Tata Elxi\submission\versions")
NAME = "Srishanth_HackPulse_Amrita Vishwa Vidyapeetham Coimbatore"
SRC = SUB / "v1_team_edited" / (NAME + ".pptx")
OUT = SUB / "v2_cover_plus_slide" / (NAME + ".pptx")
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

p = Presentation(str(SRC))
cover, s = p.slides[0], p.slides[1]
by = {sh.name: sh for sh in s.shapes}


def run_text(shape, idx, new):
    runs = [r for para in shape.text_frame.paragraphs for r in para.runs]
    assert runs, shape.name
    runs[idx].text = new


# (1) banner with the idea, in the place of the 'OUR PIPELINE' label (and its underline)
hdr = by["Header OUR PIPELINE"]
hdr.left, hdr.top, hdr.width, hdr.height = Inches(0.3), Inches(0.9), Inches(12.7), Inches(0.26)
hdr.fill.solid()
hdr.fill.fore_color.rgb = RGBColor.from_string("E6F3FB")
tf = hdr.text_frame
par = tf.paragraphs[0]
for r in list(par.runs)[1:]:
    r._r.getparent().remove(r._r)
first = par.runs[0]
first.text = "The idea:  "
first.font.size = Pt(12.5)
second = copy.deepcopy(first._r)
first._r.addnext(second)
second_run = par.runs[1]
second_run.text = "a small on-device model understands the question but never writes the answer; replies come only from verified, stored data."
second_run.font.bold = False
second_run.font.size = Pt(12.5)
second_run.font.color.rgb = RGBColor.from_string("12294A")
bp = tf._txBody.find(A + "bodyPr")
bp.set("lIns", str(int(Inches(0.1))))
for child in list(bp):
    bp.remove(child)
conn = by["Connector 9"]
conn._element.getparent().remove(conn._element)

# (2) 'Output N' labels; the number circles become plain markers
labels = {"Text 2": "Output 2: ", "Text 3": "Output 3: ", "Text 4": "Output 4: ", "Text 5": "Output 5: ",
          "Text 6": "Output 6: ", "Text 7": "Output 7: ", "Text P": "Also: "}
for name, prefix in labels.items():
    shp = by[name]
    r0 = [r for para in shp.text_frame.paragraphs for r in para.runs][0]
    r0.text = prefix + r0.text
for name in ["Number 2", "Number 3", "Number 4", "Number 5", "Number 6", "Number 7", "Number P"]:
    for para in by[name].text_frame.paragraphs:
        for r in para.runs:
            r.text = ""

# card 2 was four lines long and touched its border: trim a few words
t2 = [r for para in by['Text 2'].text_frame.paragraphs for r in para.runs][1]
assert 'range loss in the cold, battery overheating' in t2.text
t2.text = t2.text.replace('range loss in the cold, battery overheating', 'range loss, overheating').replace('Android VHAL', 'VHAL')

# (3) speech is planned, not built
t7 = [r for para in by["Text 7"].text_frame.paragraphs for r in para.runs][1]
assert "(speech)" in t7.text
t7.text = t7.text.replace("text questions (speech)", "text questions (speech input planned)")

# (4) cover: add the college under the team name; make room by a slightly smaller autofit scale
sub = [sh for sh in cover.shapes if sh.name == "Subtitle 2"][0]
paras = sub.text_frame.paragraphs
new_p = copy.deepcopy(paras[0]._p)
paras[0]._p.addnext(new_p)
for t in new_p.iter(A + "t"):
    t.text = "Amrita Vishwa Vidyapeetham, Coimbatore"
na = sub.text_frame._txBody.find(A + "bodyPr").find(A + "normAutofit")
na.set("fontScale", "85000")
na.set("lnSpcReduction", "20000")

OUT.parent.mkdir(parents=True, exist_ok=True)
p.save(str(OUT))
print("saved", OUT, "| slides:", len(p.slides))
