"""Train the topic classifier head on bge-small embeddings (numpy-only at run time) and compare it with the current
prototype classifier on held-out questions. Thresholds are chosen from grouped cross-validation on the TRAINING data only.
  python train_clf.py -> data/clf.npz, results/clf_eval.txt
Pre-registered rule (fixed before looking at any held-out result): accept the top topic only if its probability >= T1 and
its lead over the second topic >= T2, where (T1, T2) is the cheapest pair with cross-validated precision >= 95% on accepted rows."""
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

import pip3
import vehicle_rag as vr

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
P2 = pip3.P2


def main():
    a = vr.Assistant()
    emb = lambda xs: a.embedder.encode(list(xs), normalize_embeddings=True, show_progress_bar=False, batch_size=64)  # noqa: E731
    rows = json.loads((DATA / "train.json").read_text(encoding="utf-8"))
    X = emb(r["text"] for r in rows)
    classes = sorted({r["topic"] for r in rows})
    y = np.array([classes.index(r["topic"]) for r in rows])
    groups = np.array([r["seed"] for r in rows])
    best = None
    for C in (2.0, 8.0, 32.0):
        oof = np.zeros((len(rows), len(classes)))
        for tr, te in GroupKFold(5).split(X, y, groups):
            m = LogisticRegression(C=C, max_iter=3000).fit(X[tr], y[tr])
            oof[np.ix_(te, [classes.index(classes[k]) for k in m.classes_])] = m.predict_proba(X[te])
        acc = float((oof.argmax(1) == y).mean())
        if best is None or acc > best[0]:
            best = (acc, C, oof)
    acc, C, oof = best
    top2 = np.sort(oof, axis=1)[:, -2:]
    p1, lead = top2[:, 1], top2[:, 1] - top2[:, 0]
    ok = oof.argmax(1) == y
    cand = None
    for t1 in np.arange(0.30, 0.91, 0.05):
        for t2 in np.arange(0.0, 0.61, 0.05):
            acc_mask = (p1 >= t1) & (lead >= t2)
            if acc_mask.sum() < 0.3 * len(y):
                continue
            prec = float(ok[acc_mask].mean())
            if prec >= 0.95 and (cand is None or acc_mask.mean() > cand[0]):
                cand = (float(acc_mask.mean()), float(t1), float(t2), prec)
    cov, T1, T2, prec = cand if cand else (0.0, 0.5, 0.2, 0.0)
    m = LogisticRegression(C=C, max_iter=3000).fit(X, y)
    np.savez(DATA / "clf.npz", W=m.coef_, b=m.intercept_, classes=np.array(classes), T1=T1, T2=T2)
    out = [f"training rows {len(rows)}, classes {len(classes)}, best C {C}, grouped 5-fold accuracy {acc:.3f}",
           f"thresholds chosen on training CV only: T1 {T1:.2f} lead T2 {T2:.2f} -> coverage {cov:.2f}, precision on accepted {prec:.3f}", ""]

    # held-out comparison
    d = json.loads((P2 / "wave_dev20.json").read_text(encoding="utf-8"))["items"]
    f = json.loads((P2 / "wave_questions.json").read_text(encoding="utf-8"))["fresh"]
    g = json.loads((P2 / "wave_questions2.json").read_text(encoding="utf-8"))["fresh2"]
    s3 = [dict(id=i["id"], text=i["text"], gold=sorted({t for p in i["parts"] for t in p}))
          for i in json.loads((HERE / "set3.json").read_text(encoding="utf-8"))["items"]]
    sets = {"dev20 (other AI)": d, "set3 (other AI)": s3, "fresh24 (assistant)": f, "fresh2 (assistant)": g}
    skip = {"no_data", "dtc_meaning"}
    tot = {"new": [0, 0, 0], "old": [0, 0, 0]}
    for name, items in sets.items():
        res = {"new": [0, 0, 0], "old": [0, 0, 0]}
        n = 0
        for it in items:
            gold = set(it["gold"])
            if gold <= skip:
                continue
            n += 1
            ql = vr.normalize_q(it["text"])
            pr = np.exp((emb([it["text"]]) @ m.coef_.T + m.intercept_)[0])
            pr = pr / pr.sum()
            o = np.argsort(-pr)
            if pr[o[0]] >= T1 and pr[o[0]] - pr[o[1]] >= T2:
                k = 0 if classes[o[0]] in gold else 2
            else:
                k = 1
            res["new"][k] += 1
            cls, conf = a.classify_intent(ql)
            if conf >= vr.CLASSIFY_MIN and a.last_margin >= vr.MARGIN_MIN and cls not in ("vague", "unknown"):
                k = 0 if cls in gold else 2
            else:
                k = 1
            res["old"][k] += 1
        for w in tot:
            for i in range(3):
                tot[w][i] += res[w][i]
        out.append(f"{name:22s} n={n:2d}  NEW head: correct {res['new'][0]:2d} asked {res['new'][1]:2d} wrong {res['new'][2]:2d} | "
                   f"OLD prototypes: correct {res['old'][0]:2d} asked {res['old'][1]:2d} wrong {res['old'][2]:2d}")
    out.append(f"{'ALL':22s} NEW correct {tot['new'][0]} asked {tot['new'][1]} wrong {tot['new'][2]} | OLD correct {tot['old'][0]} asked {tot['old'][1]} wrong {tot['old'][2]}")
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "clf_eval.txt").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


main()
