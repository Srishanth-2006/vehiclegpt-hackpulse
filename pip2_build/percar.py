"""Per-vehicle calibration of the range split (T3b-5): start from the fleet coefficients, learn this car's own with shrinkage.

  blend(own, fleet, n, n0)  -> coefficients to use
  fit(rows)                 -> OLS on a car's own 14-day windows: change(%) = a + b_temp*fall_C + b_hvac*rise_kW

The weight on the car's own fit is n / (n + n0): with few windows the fleet values dominate; with many the car's own do.
"""
import numpy as np

N0 = 20          # number of own windows at which own and fleet coefficients are weighted equally
MIN_WINDOWS = 10


def fit(rows):
    """rows: list of dicts with d_eff (fraction), fall_t, d_hvac. Returns coefficients or None if too few windows."""
    rows = [r for r in rows if r.get("d_hvac") is not None]
    if len(rows) < MIN_WINDOWS:
        return None
    X = np.c_[np.ones(len(rows)), [r["fall_t"] for r in rows], [r["d_hvac"] for r in rows]]
    y = np.array([r["d_eff"] * 100.0 for r in rows])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return {"intercept": float(beta[0]), "b_temp": float(beta[1]), "b_hvac": float(beta[2]), "n": len(rows)}


def blend(own, fleet, n=None, n0=N0):
    if not own:
        return dict(fleet)
    n = own.get("n", 0) if n is None else n
    w = n / (n + n0)
    out = {k: w * own[k] + (1 - w) * fleet[k] for k in ("intercept", "b_temp", "b_hvac")}
    out["weight_own"] = w
    # physics: a colder day or a harder-working heater cannot make a car MORE efficient
    out["b_temp"] = max(out["b_temp"], 0.0)
    out["b_hvac"] = max(out["b_hvac"], 0.0)
    return out


def predict(c, fall_t, d_hvac):
    return c["intercept"] + c["b_temp"] * fall_t + c["b_hvac"] * d_hvac
