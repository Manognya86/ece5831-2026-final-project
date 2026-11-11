"""Fit features, the logistic-regression baseline and the MLP (with hyperparameter search).

Usage:  python -m sentra.train [--quick]
Outputs (models/): features.joblib, logreg.joblib, mlp.pt, training_summary.json
"""
from __future__ import annotations

import argparse
import itertools
import json
import time

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score

from .data import load_split
from .features import FeatureExtractor
from .mlp import MLPClassifier, MLPConfig
from .paths import MODELS_DIR

# v1 search (3 sizes x 2 dropouts x 2 lrs) favoured small nets with dropout 0.5; v2 narrows to
# that region and adds class weighting, which strongly affects over-defense
MLP_GRID = {
    "hidden": [(128,), (256, 64)],
    "dropout": [0.5],
    "lr": [1e-3, 3e-4],
    "class_weight": ["balanced", "none"],
}
LR_GRID = {"C": [1.0, 3.0, 10.0, 30.0], "class_weight": ["balanced", None]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="single MLP config (smoke test)")
    args = ap.parse_args()

    train, val = load_split("train"), load_split("val")
    y_tr, y_va = train["label"].to_numpy(), val["label"].to_numpy()

    t0 = time.perf_counter()
    feats = FeatureExtractor().fit(train["text"])
    X_tr, X_va = feats.transform(train["text"]), feats.transform(val["text"])
    print(f"features: dim={feats.dim}  train={X_tr.shape}  ({time.perf_counter() - t0:.1f}s)")
    joblib.dump(feats, MODELS_DIR / "features.joblib")
    summary: dict = {"feature_dim": feats.dim, "n_train": len(train), "n_val": len(val)}

    # ---------------------------------------------------------------- baseline
    print("\n== Logistic regression baseline ==")
    lr_runs = []
    for C, cw in itertools.product(*LR_GRID.values()):
        clf = LogisticRegression(C=C, max_iter=3000, class_weight=cw, solver="liblinear")
        clf.fit(X_tr, y_tr)
        f1 = f1_score(y_va, clf.predict(X_va))
        lr_runs.append({"C": C, "class_weight": cw or "none", "val_f1": float(f1)})
        print(f"  C={C:<5} class_weight={cw or 'none':8s} val_f1={f1:.4f}")
    best_lr = max(lr_runs, key=lambda r: r["val_f1"])
    cw = None if best_lr["class_weight"] == "none" else best_lr["class_weight"]
    clf = LogisticRegression(C=best_lr["C"], max_iter=3000, class_weight=cw, solver="liblinear").fit(X_tr, y_tr)
    joblib.dump(clf, MODELS_DIR / "logreg.joblib")
    summary["logreg"] = {"search": lr_runs, "best": best_lr}

    # ---------------------------------------------------------------- MLP
    print("\n== MLP hyperparameter search ==")
    grid = [dict(zip(MLP_GRID, v)) for v in itertools.product(*MLP_GRID.values())]
    if args.quick:
        grid = [{"hidden": (128,), "dropout": 0.5, "lr": 3e-4, "class_weight": "none"}]
    runs, best_model = [], None
    for i, params in enumerate(grid, 1):
        print(f"  [{i}/{len(grid)}] {params}")
        t0 = time.perf_counter()
        m = MLPClassifier(feats.dim, MLPConfig(**params)).fit(X_tr, y_tr, X_va, y_va)
        run = {**{k: list(v) if isinstance(v, tuple) else v for k, v in params.items()},
               "val_f1": float(m.best_val_f1), "epochs": len(m.history),
               "seconds": round(time.perf_counter() - t0, 1), "params": m.n_params()}
        runs.append(run)
        if best_model is None or m.best_val_f1 > best_model.best_val_f1:
            best_model = m
    best_model.save(MODELS_DIR / "mlp.pt")
    best = max(runs, key=lambda r: r["val_f1"])
    print(f"\nbest MLP: {best}")
    summary["mlp"] = {"search": runs, "best": best, "history": best_model.history}

    # ---------------------------------------------------------------- scoring granularity
    # choose how documents are segmented at inference (whole / windows / sentence chunks)
    # by detector-level F1 on the validation set
    from .detector import Detector
    print("\n== Scoring-mode selection (validation) ==")
    det_cfg, summary["scoring_modes"] = {}, {}
    for name in ("logreg", "mlp"):
        det = Detector(name, policy={"review_threshold": 0.5, "block_threshold": 0.85})
        res = {}
        for mode in ("whole_text", "windowed", "sentences"):
            s, _, _ = det.score_texts(val["text"].tolist(), mode=mode)
            res[mode] = float(f1_score(y_va, (s >= 0.5).astype(int)))
            print(f"  {name:6s} {mode:10s} val_f1={res[mode]:.4f}")
        det_cfg[name] = max(res, key=res.get)
        summary["scoring_modes"][name] = res
        # over-defense on held-out synthetic benign trigger-word templates (not NotInject)
        m = (val["source"] == "synthetic_benign_trigger").to_numpy()
        s, _, _ = det.score_texts(val["text"][m].tolist(), mode=det_cfg[name])
        summary.setdefault("val_overdefense_fpr", {})[name] = float((s >= 0.5).mean())
        print(f"  {name:6s} val over-defense FPR (held-out trigger templates) = {(s >= 0.5).mean():.3f}")
    (MODELS_DIR / "detector_config.json").write_text(json.dumps({"scoring_mode": det_cfg}, indent=2))
    print(f"  selected: {det_cfg}")

    (MODELS_DIR / "training_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"saved artifacts to {MODELS_DIR}")


if __name__ == "__main__":
    main()
