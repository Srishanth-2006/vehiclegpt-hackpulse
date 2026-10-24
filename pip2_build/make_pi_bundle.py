"""Create a small bundle to copy to the Raspberry Pi (no 3 GB real-vehicle downloads, no private keys).

  python make_pi_bundle.py            -> pi_bundle.zip next to this file
"""
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "pi_bundle.zip"
INCLUDE_SUFFIX = {".py", ".yaml", ".yml", ".md", ".txt", ".json", ".sh"}
SKIP_NAMES = {"pi_bundle.zip", "rulebook_signing.b64"}
CRLF, LF = b"\r" + b"\n", b"\n"


def wanted(p):
    if not (p.is_file() and p.suffix in INCLUDE_SUFFIX) or p.name in SKIP_NAMES:
        return False
    if p.name.startswith("_patch") or p.name.startswith("_update_docs"):
        return False                                   # one-off edit scripts
    if p.name.startswith("_") and p.suffix == ".sh":
        return False                                   # local experiment helpers (paths and models of this PC)
    return True                                        # note: _stage.py is needed by the rulebook updater


def main():
    files = [p for p in sorted(HERE.iterdir()) if wanted(p)]
    extra = [HERE / "data" / "vehicle.db", HERE / "data" / "ground_truth.json", HERE / "keys" / "rulebook_pub.b64",
             HERE / "results" / "snapshot_regression_baseline.json"]
    files += [p for p in extra if p.exists()]
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            name = p.relative_to(HERE).as_posix()
            if p.suffix == ".sh":                      # a script with Windows line endings fails on Linux
                z.writestr(name, p.read_bytes().replace(CRLF, LF))
            else:
                z.write(p, name)
        guide = HERE.parent / "PI_GUIDE.md"
        if guide.exists():
            z.write(guide, "PI_GUIDE.md")
    mb = OUT.stat().st_size / 2 ** 20
    print(f"{OUT.name}: {len(files)} files, {mb:.1f} MB")


if __name__ == "__main__":
    main()
