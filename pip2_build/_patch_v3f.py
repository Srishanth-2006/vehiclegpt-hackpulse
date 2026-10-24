"""More command verbs: anything that would change the car, its data or its software is refused."""
from pathlib import Path

p = Path(__file__).parent / "vehicle_rag.py"
s = p.read_text(encoding="utf-8")
old = '''r"remind|order|buy|reserve|cancel)(?!\\w)")'''
assert old in s
new = '''r"remind|order|buy|reserve|cancel|reset|clear|delete|erase|remove|update|upgrade|install|disengage|engage|"
                     r"accelerate|brake|steer|park|reverse|send|share|text|email|message|pair|connect|adjust|change)(?!\\w)")'''
p.write_text(s.replace(old, new, 1), encoding="utf-8")
print("ok; 0x08:", p.read_bytes().count(b"\x08"))
