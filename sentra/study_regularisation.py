"""MLP regularisation study: does stronger regularisation reduce over-defense?

Varies weight decay and the hidden-layer width on the general model's features. Selection is by
validation F1 only; NotInject and BIPIA test numbers are reported for analysis, never for selection.

Usage:  python -m sentra.study_regularisation
Output: results/regularisation_study.json (+ a table in results/extensions.md via sentra.evaluate_extensions)
"""
from __future__ import annotations

import json
import time

import joblib
import numpy as np
from sklearn.metrics import f1_score

from .data import load_split
from .mlp import MLPClassifier, MLPConfig
from .paths import MODELS_DIR, RESULTS_DIR

CONFIGS = [
    {"hidden": (128,), "weight_decay": 1e-5},   # current deployed setting
    {"hidden": (128,), "weight_decay": 1e-4},
    {"hidden": (128,), "weight_decay": 1e-3},
    {"hidden": (128,), "weight_decay": 1e-2},
    {"hidden": (64,), "weight_decay": 1e-5},
    {"hidden": (64,), "weight_decay": 1e-3},
    {"hidden": (32,), "weight_decay": 1e-3},
]


def main() -> None:
    feats = joblib.load(MODELS_DIR / "features.joblib")
    tr, va = load_split("train"), load_split("val")
    ni, tb = load_split("notinject"), load_split("test_bipia")
    X_tr, X_va, X_ni, X_tb = (feats.transform(d.text) for d in (tr, va, ni, tb))
    trig = (va.source == "synthetic_benign_trigger").to_numpy()
    runs = []
    for c in CONFIGS:
        t0 = time.perf_counter()
        cfg = MLPConfig(hidden=c["hidden"], dropout=0.5, lr=3e-4, class_weight="none", weight_decay=c["weight_decay"])
        m = MLPClassifier(feats.dim, cfg).fit(X_tr, tr.label.to_numpy(), X_va, va.label.to_numpy(), verbose=False)
        p_va = m.predict_proba(X_va)
        run = {"hidden": list(c["hidden"]), "weight_decay": c["weight_decay"],
               "val_f1": float(f1_score(va.label, p_va >= 0.5)),
               "val_overdefense_fpr": float((p_va[trig] >= 0.5).mean()),
               "test_notinject_fpr": float((m.predict_proba(X_ni) >= 0.5).mean()),
               "test_bipia_f1_whole_text": float(f1_score(tb.label, m.predict_proba(X_tb) >= 0.5)),
               "epochs": len(m.history), "params": m.n_params(), "seconds": round(time.perf_counter() - t0, 1)}
        runs.append(run)
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in run.items()}, flush=True)
    best = max(runs, key=lambda r: r["val_f1"])
    out = {"runs": runs, "selected_by_val_f1": best,
           "note": "selection by validation F1; test columns are for analysis only"}
    (RESULTS_DIR / "regularisation_study.json").write_text(json.dumps(out, indent=2))
    print("selected:", best)


if __name__ == "__main__":
    main()
