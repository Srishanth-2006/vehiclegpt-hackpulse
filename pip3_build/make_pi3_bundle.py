"""Build the Raspberry Pi package for PIP3 into ../Raspberry Pi/PIP3/  (no private keys, no test-only wave files).

  python make_pi3_bundle.py

Output (in "Raspberry Pi/PIP3/"):
  pi3_bundle.zip   flat zip: PIP2 back end + PIP3 front end + data + test questions + scripts
  pi3_model/       Modelfile + v2b.q8.gguf (the fine-tuned reader, 531 MB)
  PI3_GUIDE.md     the steps to run on the Pi
"""
import shutil
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
P2 = ROOT / "pip2_build"
OUTDIR = ROOT / "Raspberry Pi" / "PIP3"
CRLF, LF = b"\r" + b"\n", b"\n"
SUFFIX = {".py", ".yaml", ".yml", ".md", ".txt", ".json", ".sh"}
SKIP_P2 = {"pi_bundle.zip", "rulebook_signing.b64", "wave_cold.py", "wave_speed.py", "tests_waves.py",
           "wave_questions.json", "wave_questions2.json", "wave_dev20.json", "make_pi_bundle.py", "pi3_run.py"}
PIP3_FILES = ["pip3.py", "pip3_single.py", "pip3_multi.py", "pip3_guard.py", "pip3_answer.py", "pip3_app.py", "pip3_dialog.py",
              "pi3_run.py", "pi_can_test.py", "tests_pip3.py", "set4_100.json", "set5_40.json", "set6_standalone.json",
              "real_test.json", "run_pi3_tests.sh", "setup_pi3.sh", "requirements_pi3.txt"]


def wanted_p2(p):
    if not (p.is_file() and p.suffix in SUFFIX) or p.name in SKIP_P2:
        return False
    if p.name.startswith("_patch") or p.name.startswith("_update_docs") or (p.name.startswith("_") and p.suffix == ".sh"):
        return False
    return True


def put(z, src, name):
    data = src.read_bytes()
    if src.suffix == ".sh":
        data = data.replace(CRLF, LF)                  # Windows line endings break shell scripts on Linux
    z.writestr(name, data)


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    zpath = OUTDIR / "pi3_bundle.zip"
    names = set()
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(P2.iterdir()):
            if wanted_p2(p):
                put(z, p, p.name)
                names.add(p.name)
        for rel in ("data/vehicle.db", "data/ground_truth.json", "keys/rulebook_pub.b64", "results/snapshot_regression_baseline.json"):
            p = P2 / rel
            if p.exists():
                put(z, p, rel)
        for n in PIP3_FILES:                           # PIP3 files win over PIP2 files with the same name
            src = HERE / n
            if src.name in names:
                print("note: overriding PIP2 file", n)
            put(z, src, n)
        put(z, ROOT / "ingest_build" / "ingest_lib.py", "ingest_lib.py")
    model_dir = OUTDIR / "pi3_model"
    model_dir.mkdir(exist_ok=True)
    shutil.copyfile(HERE / "pi3_model" / "Modelfile", model_dir / "Modelfile")
    gguf = model_dir / "v2b.q8.gguf"
    if not gguf.exists() or gguf.stat().st_size != (HERE / "models" / "v2b.q8.gguf").stat().st_size:
        shutil.copyfile(HERE / "models" / "v2b.q8.gguf", gguf)
    guide = HERE / "PI3_GUIDE.md"
    if guide.exists():
        shutil.copyfile(guide, OUTDIR / "PI3_GUIDE.md")
    with zipfile.ZipFile(zpath) as z:
        n = len(z.namelist())
        bad = [x for x in z.namelist() if "signing" in x or x.startswith("dev_signing")]
    print(f"{zpath.name}: {n} files, {zpath.stat().st_size / 2 ** 20:.1f} MB;  model {gguf.stat().st_size / 2 ** 20:.0f} MB;  private-key files in zip: {bad or 'none'}")


if __name__ == "__main__":
    main()
