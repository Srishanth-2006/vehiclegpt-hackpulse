"""Version 5 = version 4 re-written in plain sentences, with a second banner line that says what is new.
Facts stay true to the project records; cryptic detail (for example 'injected claims in 8 of 24 answers', 'AES-256-GCM',
'effect sizes', 'sanitized') is replaced by plain statements. The diagram is a picture and is only moved/scaled to make room."""
import copy
import re
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt

SUB = Path(r"C:\Users\Srishanth S\Desktop\Sri folder\Tata Elxi\submission\versions")
NAME = "Srishanth_HackPulse_Amrita Vishwa Vidyapeetham Coimbatore"
SRC = SUB / "v4_plain_wording" / (NAME + ".pptx")
OUT = SUB / "v5_simple_plain" / (NAME + ".pptx")
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
NB = chr(160)
NAVY, TEAL = "12294A", "0077B6"


def nb(t):
    t = re.sub(r"(\d) (s|GB|MB|days|V)\b", lambda m: m.group(1) + NB + m.group(2), t)
    return re.sub(r"(\d) of (\d)", lambda m: m.group(1) + NB + "of" + NB + m.group(2), t)


def pieces_for(text, phrases):
    text = nb(text)
    spans = sorted((text.find(nb(ph)), text.find(nb(ph)) + len(nb(ph))) for ph in phrases)
    assert all(a >= 0 for a, _ in spans), phrases
    out, pos = [], 0
    for a, b in spans:
        if a > pos:
            out.append((text[pos:a], False))
        out.append((text[a:b], True))
        pos = b
    if pos < len(text):
        out.append((text[pos:], False))
    return out


def fill(par_el, anchor_el, template_el, pieces, size_pt, bold_color=NAVY, plain_color="1B2433", bold_size=None):
    """append runs after anchor_el using template_el's formatting"""
    prev = anchor_el
    for t, bold in pieces:
        el = copy.deepcopy(template_el)
        el.find(A + "t").text = t
        rpr = el.find(A + "rPr")
        rpr.set("b", "1" if bold else "0")
        rpr.set("sz", str(int((bold_size if (bold and bold_size) else size_pt) * 100)))
        fillel = rpr.find(A + "solidFill")
        if fillel is not None:
            fillel.find(A + "srgbClr").set("val", bold_color if bold else plain_color)
        prev.addnext(el)
        prev = el


CARDS = {
    "Text 2": ("Output 2: Data collection. ",
               "Read-only collectors for CAN/CAN-FD, VHAL, SOME/IP, UDS fault codes and logs; camera status arrives as ADAS events. "
               "Simulated cars replay lost range, overheating, a 12 V fault and ADAS switching off.",
               ["Read-only collectors", "Simulated cars"]),
    "Text 3": ("Output 3: Model choice. ",
               "A small model (Qwen2.5-0.5B, 531 MB) only reads the question and fills a short form, so it never makes up an answer. "
               "The most accurate of six we tried (1.5B) needs about 2.35 GB: too big for this device.",
               ["only reads the question and fills a short form", "needs about 2.35 GB"]),
    "Text 4": ("Output 4: Search. ",
               "Verified rulebook and FAQ answers come first (0.1 s), then stored events, trends and what came before a warning. "
               "For “why” it shows how much cold or heater use changed energy, and what it cannot explain.",
               ["Verified rulebook and FAQ answers come first (0.1 s)", "what it cannot explain"]),
    "Text 5": ("Output 5: Stored history. ",
               "One local database keeps 28 days (9,060 readings) plus events and logs, all searchable. "
               "New data is only added, never changed, so past records stay safe. Clearing very old data is designed, not built.",
               ["28 days (9,060 readings)", "only added, never changed"]),
    "Text 6": ("Output 6: On the device. ",
               "Linux, no cloud: everything runs on the device; the car's safety side stays separate. "
               "On a Raspberry Pi 5 it used 1.3 GB of the 2 GB. Bigger vehicle computers can run bigger models (not yet tested).",
               ["Linux, no cloud", "1.3 GB of the 2 GB"]),
    "Text 7": ("Output 7: User interaction. ",
               "Type questions in plain words (voice is planned). Answers start with Yes/No and say if data is stored, not live. "
               "If unsure it asks you to choose; with no data, or off-topic, it says so.",
               ["Answers start with Yes/No", "it asks you to choose"]),
    "Text P": ("Also: Privacy and safety. ",
               "No data leaves the device. The rulebook is signed, so it cannot be changed in secret. "
               "The assistant can only read car data, never control the car. 5 of 5 safety tests passed (on a PC, not in a car).",
               ["No data leaves the device", "never control the car"]),
}

p = Presentation(str(SRC))
s = p.slides[1]
by = {sh.name: sh for sh in s.shapes}

# ---- banner: line 1 = the idea, line 2 = what is new ----
hdr = by["Header OUR PIPELINE"]
hdr.top, hdr.height = Inches(0.9), Inches(0.52)
tf = hdr.text_frame
par1 = tf.paragraphs[0]
par1.runs[0].text = "The idea:  "
par1.runs[1].text = ("a small AI model on the device understands the question but never writes the answer; "
                     "every reply comes only from verified, stored data.")
par2_el = copy.deepcopy(par1._p)
par1._p.addnext(par2_el)
runs2 = par2_el.findall(A + "r")
runs2[0].find(A + "t").text = "What is new:  "
runs2[0].find(A + "rPr").set("sz", "1250")
body_tmpl = runs2[1]
par2_el.remove(runs2[1])
novelty = ("it asks instead of guessing  •  it says what it cannot explain  •  it can only read car data, never control the car  •  "
           "its data and word list only grow by adding")
fill(par2_el, runs2[0], body_tmpl, pieces_for(novelty, ["asks instead of guessing", "says what it cannot explain", "never control the car", "only grow by adding"]), 12.5)
bp = tf._txBody.find(A + "bodyPr")
bp.set("anchor", "ctr")

# ---- right-hand cards ----
H, GAP, Y0 = 0.62, 0.05, 1.46
for i, c in enumerate(["2", "3", "4", "5", "6", "7", "P"]):
    y = Y0 + i * (H + GAP)
    by["Card " + c].top, by["Card " + c].height = Inches(y), Inches(H)
    tb = by["Text " + c]
    tb.top, tb.height = Inches(y + 0.02), Inches(H - 0.04)
    heading, body, phrases = CARDS["Text " + c]
    par = tb.text_frame.paragraphs[0]
    runs = par.runs
    head = runs[0]
    tmpl = copy.deepcopy([r for r in runs[1:] if not r.font.bold][-1]._r)
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    head.text = heading
    fill(par._p, head._r, tmpl, pieces_for(body, phrases), 11, bold_size=12)

# ---- the diagram picture (and the '1' marker on it): move down and scale to fit under the two-line banner ----
pic = by["Pipeline diagram"]
scale = (7.05 - 1.5) / (pic.height / 914400)
old_left, old_top = pic.left, pic.top
pic.top = Inches(1.5)
pic.height = int(pic.height * scale)
pic.width = int(pic.width * scale)
m = by["Number 1"]
m.left = int(old_left + (m.left - old_left) * scale)
m.top = int(pic.top + (m.top - old_top) * scale)
m.width, m.height = int(m.width * scale), int(m.height * scale)

# ---- footer in plain words ----
foot = by["Footer note"].text_frame.paragraphs[0].runs
foot[0].text = "Useful for drivers, service engineers, fleet operators and test teams.  "
foot[1].text = "Results use simulated data and our own questions. The Pi 5 is faster than the target board, so real timings may be slower."

OUT.parent.mkdir(parents=True, exist_ok=True)
p.save(str(OUT))
print("saved", OUT)
for k, (h, b, _) in CARDS.items():
    print(k, len(h + b), "chars")
