"""Does a per-car fit beat the fleet coefficients on that car's LATER windows? (held-out cars only, chronological split)

  python percar_eval.py
Fleet coefficients come from calibration cars only (rulebook calibration block). For each held-out car with enough windows:
fit on the first 60% of its windows, test on the last 40%. Compared: fleet, own-only, blended (shrinkage).
"""
import json
from pathlib import Path

import numpy as np
import yaml

import percar
import ved_calibrate as vc

HERE = Path(__file__).parent


def corr(a, b):
    a, b = np.array(a), np.array(b)
    return float(np.corrcoef(a, b)[0, 1]) if len(a) > 2 and a.std() > 0 and b.std() > 0 else None


def main():
    fleet = yaml.safe_load((HERE / "rulebook.yaml").read_text(encoding="utf-8"))["calibration"]
    rows_out, pooled = [], {"fleet": ([], []), "own": ([], []), "blend": ([], [])}
    for vid in vc.SPLIT["held_out"]:
        df, typ = vc.load(vid)
        ws = [w for w in vc.windows(df) if w.get("d_hvac") is not None]
        if len(ws) < 12:
            rows_out.append({"vehicle": vid, "type": typ, "windows": len(ws), "note": "too few windows"})
            continue
        k = int(len(ws) * 0.6)
        train, test = ws[:k], ws[k:]
        own = percar.fit(train)
        bl = percar.blend(own, fleet, n=len(train))
        y = [w["d_eff"] * 100 for w in test]
        preds = {"fleet": [percar.predict(fleet, w["fall_t"], w["d_hvac"]) for w in test],
                 "own": [percar.predict(own, w["fall_t"], w["d_hvac"]) for w in test] if own else None,
                 "blend": [percar.predict(bl, w["fall_t"], w["d_hvac"]) for w in test]}
        rec = {"vehicle": vid, "type": typ, "train": len(train), "test": len(test), "weight_own": round(bl.get("weight_own", 0), 2)}
        for name, pr in preds.items():
            if pr is None:
                continue
            rec[name] = {"mae": round(float(np.mean(np.abs(np.array(pr) - np.array(y)))), 2), "corr": corr(pr, y)}
            pooled[name][0].extend(pr)
            pooled[name][1].extend(y)
        rows_out.append(rec)
    print(f"{'car':>5} {'type':5s} {'train/test':>10} {'w_own':>6} | " + " | ".join(f"{n:>5s} MAE  corr" for n in ("fleet", "own", "blend")))
    for r in rows_out:
        if "note" in r:
            print(f"{r['vehicle']:>5} {r['type']:5s} {r['windows']:>10} windows: {r['note']}")
            continue
        cells = []
        for n in ("fleet", "own", "blend"):
            c = r.get(n)
            cells.append(f"{c['mae']:>9.1f} {('-' if c['corr'] is None else format(c['corr'], '.2f')):>5s}" if c else f"{'-':>15s}")
        print(f"{r['vehicle']:>5} {r['type']:5s} {r['train']:>4}/{r['test']:<5} {r['weight_own']:>6} | " + " | ".join(cells))
    summ = {}
    for n, (p, y) in pooled.items():
        if len(p) > 3:
            summ[n] = {"mae": round(float(np.mean(np.abs(np.array(p) - np.array(y)))), 2), "corr": corr(p, y), "n": len(p)}
    print("\npooled test windows:", json.dumps(summ))
    (HERE / "results" / "percar_eval.json").write_text(json.dumps({"rows": rows_out, "pooled": summ}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
