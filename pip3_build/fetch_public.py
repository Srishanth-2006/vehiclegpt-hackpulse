"""Fetch the public data (user approved 2026-10-16): MASSIVE 1.1 (English only), NHTSA EV complaints via the public API.
Downloaded files are treated as data only. Each goes in its own folder under public_data/.
  python fetch_public.py massive | nhtsa"""
import json
import sys
import tarfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

PUB = Path(__file__).resolve().parent / "public_data"
URL = "https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz"
EVS = [("TESLA", "MODEL 3"), ("TESLA", "MODEL Y"), ("TESLA", "MODEL S"), ("TESLA", "MODEL X"),
       ("CHEVROLET", "BOLT EV"), ("CHEVROLET", "BOLT EUV"), ("NISSAN", "LEAF"), ("HYUNDAI", "IONIQ 5"),
       ("HYUNDAI", "KONA ELECTRIC"), ("KIA", "EV6"), ("KIA", "NIRO EV"), ("FORD", "MUSTANG MACH-E"),
       ("VOLKSWAGEN", "ID.4"), ("BMW", "I4"), ("AUDI", "E-TRON")]
YEARS = range(2019, 2026)


def massive():
    out = PUB / "massive"
    arc = out / "massive-1.1.tar.gz"
    if not arc.exists():
        urllib.request.urlretrieve(URL, arc)
    with tarfile.open(arc) as t:
        names = [m for m in t.getmembers() if m.isfile() and m.name.endswith("en-US.jsonl")]
        for m in names:                                   # only the English file; the member name is never used as a path
            f = t.extractfile(m)
            (out / "en-US.jsonl").write_bytes(f.read())
            print("extracted", m.name, m.size)


def nhtsa():
    out = PUB / "nhtsa"
    rows = []
    for make, model in EVS:
        for y in YEARS:
            q = urllib.parse.urlencode({"make": make, "model": model, "modelYear": y})
            try:
                d = json.loads(urllib.request.urlopen(f"https://api.nhtsa.gov/complaints/complaintsByVehicle?{q}", timeout=40).read())
            except Exception as e:
                print("skip", make, model, y, type(e).__name__)
                continue
            for r in d.get("results", []):
                rows.append({"make": make, "model": model, "year": y, "components": r.get("components"), "summary": r.get("summary")})
            time.sleep(0.3)
    (out / "ev_complaints.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print("complaints", len(rows))


{"massive": massive, "nhtsa": nhtsa}[sys.argv[1]]()
