"""Generate the figures used in the final report and slides from saved metrics.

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
C = {"logreg": "#4C72B0", "mlp": "#DD8452", "transformer": "#55A868", "finetuned": "#8172B3"}
NAMES = {"logreg": "LR baseline", "mlp": "MLP", "transformer": "DeBERTa (zero-shot)", "finetuned": "DistilBERT (fine-tuned)"}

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
    ft_path = RES / "finetuned_transformer_metrics.json"
    if ft_path.exists():
        ft = json.loads(ft_path.read_text())
        pts.append(("finetuned", ft["latency"]["single_p50_ms"], ft["windowed"]["test_direct"]["f1"]))
    for m, lat, f1 in pts:
        ax.scatter(lat, f1, s=40, color=C[m], label=NAMES[m])
    ax.set_xscale("log")
    ax.set_xlabel("p50 latency per text (ms, CPU, log scale)")
    ax.set_ylabel("F1 (direct test)")
    ax.legend(fontsize=7, frameon=False)
    fig.savefig(OUT / "latency_f1.png")
    plt.close(fig)


def pipeline():
    """Block diagram of the scoring pipeline (used by the Word version of the report)."""
    from matplotlib.patches import FancyBboxPatch

    fig, ax = plt.subplots(figsize=(3.5, 1.7))
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.35, 4.1)
    ax.axis("off")
    top = [("Untrusted\ntext", 0.85), ("Normalise", 2.85), ("Segment", 4.85), ("TF-IDF\n50k", 6.85), ("MLP", 8.85)]
    bottom = [("Allow (< 0.50)", 1.95, "#e5f4e4"), ("Review (0.50-0.85)", 1.0, "#f9eeda"), ("Block (>= 0.85)", 0.05, "#fbebeb")]

    def box(x, y, label, color="#f2f2f2", w=1.6, h=1.15):
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.05,rounding_size=0.15",
                                    fc=color, ec="#555555", lw=0.8))
        ax.text(x, y, label, ha="center", va="center", fontsize=6)

    for label, x in top:
        box(x, 3.4, label, "#dbe7f5" if label == "MLP" else "#f2f2f2")
    for (_, x1), (_, x2) in zip(top[:-1], top[1:]):
        ax.annotate("", xy=(x2 - 0.85, 3.4), xytext=(x1 + 0.85, 3.4),
                    arrowprops=dict(arrowstyle="-|>", lw=0.7, color="#555555", mutation_scale=6))
    box(8.85, 1.0, "Max over\nsegments\n+ policy", w=1.7, h=1.45)
    ax.annotate("", xy=(8.85, 1.75), xytext=(8.85, 2.82),
                arrowprops=dict(arrowstyle="-|>", lw=0.7, color="#555555", mutation_scale=6))
    for label, y, c in bottom:
        box(5.25, y, label, c, w=3.2, h=0.72)
        ax.annotate("", xy=(6.92, y), xytext=(7.98, 1.0),
                    arrowprops=dict(arrowstyle="-|>", lw=0.7, color="#555555", mutation_scale=6))
    ax.text(0.2, 1.0, "Decision sent to\nthe application", ha="left", va="center", fontsize=6, color="#555555")
    fig.savefig(OUT / "pipeline.png")
    plt.close(fig)


if __name__ == "__main__":
    pipeline()
    robustness()
    overdefense()
    scoring_modes()
    latency_vs_f1()
    for f in ("roc_curves.png", "mlp_training_curve.png"):
        shutil.copy(RES / f, OUT / f)
    print("figures written to", OUT)
