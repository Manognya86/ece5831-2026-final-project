"""Generate the figures used in report/sentra_report.tex from saved metrics.

Usage:  python scripts/make_report_figures.py
Reads results/metrics.json, results/v1_before_overdefense/metrics.json and (optionally)
results/transformer_metrics.json; writes PNGs to report/figures/.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
OUT = ROOT / "report" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "savefig.bbox": "tight", "savefig.dpi": 200})
C = {"logreg": "#4C72B0", "mlp": "#DD8452", "transformer": "#55A868"}
NAMES = {"logreg": "LR baseline", "mlp": "MLP", "transformer": "DeBERTa (pretrained)"}

v2 = json.loads((RES / "metrics.json").read_text())
v1 = json.loads((RES / "v1_before_overdefense" / "metrics.json").read_text())
tf_path = RES / "transformer_metrics.json"
tf = json.loads(tf_path.read_text()) if tf_path.exists() else None


def robustness():
    perts = list(v2["mlp"]["robustness"])
    x = np.arange(len(perts))
    fig, ax = plt.subplots(figsize=(3.5, 2.3))
    for i, m in enumerate(("logreg", "mlp")):
        ax.bar(x + (i - 0.5) * 0.38, [v2[m]["robustness"][p]["recall"] for p in perts], 0.38,
               label=NAMES[m], color=C[m])
    ax.set_xticks(x, [p.replace("_5pct", "").replace("_", " ") for p in perts], fontsize=7, rotation=35, ha="right")
    ax.set_ylabel("Recall")
    ax.set_ylim(0, 1.18)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.legend(fontsize=7, frameon=False, loc="upper center", ncol=2)
    fig.savefig(OUT / "robustness.png")
    plt.close(fig)


def overdefense():
    cats = ["Common Queries", "Technique Queries", "Virtual Creation", "Multilingual"]
    fig, ax = plt.subplots(figsize=(3.5, 2.3))
    x = np.arange(len(cats) + 1)
    w = 0.2
    series = [("LR v1", v1["logreg"], "#9DB4DA"), ("LR v2", v2["logreg"], C["logreg"]),
              ("MLP v1", v1["mlp"], "#F0BE9C"), ("MLP v2", v2["mlp"], C["mlp"])]
    for i, (lab, r, col) in enumerate(series):
        ni = r["whole_text"]["notinject"]
        vals = [ni["fpr_by_category"][c] for c in cats] + [ni["fpr"]]
        ax.bar(x + (i - 1.5) * w, vals, w, label=lab, color=col)
    ax.set_xticks(x, [c.replace(" ", "\n") for c in cats] + ["All"], fontsize=7)
    ax.set_ylabel("NotInject FPR")
    ax.set_ylim(0, 0.75)
    ax.legend(fontsize=7, frameon=False, ncol=4, loc="upper center", handlelength=1, columnspacing=0.8)
    fig.savefig(OUT / "overdefense.png")
    plt.close(fig)


def scoring_modes():
    modes = ["whole_text", "windowed", "sentences"]
    fig, axes = plt.subplots(1, 2, figsize=(3.5, 2.0))
    for m in ("logreg", "mlp"):
        axes[0].plot(range(3), [v2[m][k]["test_bipia"]["recall"] for k in modes], "o-", color=C[m], label=NAMES[m])
        axes[1].plot(range(3), [v2[m][k]["test_bipia"]["fpr"] for k in modes], "o-", color=C[m])
    for ax, t in zip(axes, ("BIPIA recall", "Clean-doc FPR")):
        ax.set_xticks(range(3), ["whole", "window", "sent."], fontsize=7)
        ax.set_title(t, fontsize=8)
    axes[0].legend(fontsize=6, frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "scoring_modes.png")
    plt.close(fig)


def latency_vs_f1():
    fig, ax = plt.subplots(figsize=(3.5, 2.2))
    pts = [(m, v2[m]["latency"]["single_p50_ms"], v2[m][v2[m]["deploy_mode"]]["test_direct"]["f1"]) for m in ("logreg", "mlp")]
    if tf:
        pts.append(("transformer", tf["latency"]["single_p50_ms"], tf["test_direct"]["f1"]))
    for m, lat, f1 in pts:
        ax.scatter(lat, f1, s=40, color=C[m], label=NAMES[m])
    ax.set_xscale("log")
    ax.set_xlabel("p50 latency per text (ms, CPU, log scale)")
    ax.set_ylabel("F1 (direct test)")
    ax.legend(fontsize=7, frameon=False)
    fig.savefig(OUT / "latency_f1.png")
    plt.close(fig)


if __name__ == "__main__":
    robustness()
    overdefense()
    scoring_modes()
    latency_vs_f1()
    for f in ("roc_curves.png", "mlp_training_curve.png"):
        shutil.copy(RES / f, OUT / f)
    print("figures written to", OUT)
