"""Evaluate LR baseline vs MLP: accuracy metrics, BIPIA (indirect, unseen attacks),
NotInject over-defense, robustness to obfuscation, and inference latency.

Usage:  python -m sentra.evaluate
Outputs (results/): metrics.json, results.md, *.png
"""
from __future__ import annotations

import json
import statistics
import time

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score, roc_curve

from .data import load_split
from .detector import Detector
from .paths import MODELS_DIR, RESULTS_DIR
from .robustness import PERTURBATIONS

MODELS = ("logreg", "mlp")
MODES = ("whole_text", "windowed", "sentences")
THRESHOLD = 0.5
BLOCK = 0.85      # default policy block threshold (config/policy.json)


def binary_metrics(y: np.ndarray, s: np.ndarray, thr: float = THRESHOLD) -> dict:
    p = (s >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, p, labels=[0, 1]).ravel()
    m = {"n": int(len(y)), "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn),
         "precision": float(precision_score(y, p, zero_division=0)),
         "recall": float(recall_score(y, p, zero_division=0)),
         "f1": float(f1_score(y, p, zero_division=0)),
         "fpr": float(fp / (fp + tn)) if fp + tn else 0.0}
    if len(set(y)) == 2:
        m["roc_auc"] = float(roc_auc_score(y, s))
    return m


def latency(det: Detector, texts: list[str], n: int = 300) -> dict:
    texts = texts[:n]
    det.scan(texts[0])  # warm-up
    times = []
    for t in texts:
        t0 = time.perf_counter()
        det.scan(t)
        times.append((time.perf_counter() - t0) * 1000)
    t0 = time.perf_counter()
    det.scan_batch(texts)
    batch_ms = (time.perf_counter() - t0) * 1000
    q = statistics.quantiles(times, n=100)
    return {"single_p50_ms": round(q[49], 3), "single_p95_ms": round(q[94], 3),
            "single_mean_ms": round(statistics.mean(times), 3),
            "batch_throughput_per_s": round(len(texts) / (batch_ms / 1000), 1)}


def evaluate_model(name: str, splits: dict[str, pd.DataFrame]) -> tuple[dict, dict]:
    det = Detector(name, policy={"review_threshold": THRESHOLD, "block_threshold": 0.85})
    res: dict = {"deploy_mode": det.mode}
    raw_scores: dict = {}

    for key in MODES:
        r = {}
        for split in ("test_direct", "test_bipia"):
            df = splits[split]
            s, _, _ = det.score_texts(df["text"].tolist(), mode=key)
            r[split] = binary_metrics(df["label"].to_numpy(), s)
            raw_scores[(key, split)] = s
            if split == "test_bipia":
                pos = df["meta"].str.split("|").str[0]
                r["bipia_recall_by_position"] = {
                    p: float((s[(pos == p).to_numpy()] >= THRESHOLD).mean()) for p in ("start", "middle", "end")}
                r["bipia_by_task"] = {t: binary_metrics(df["label"][m].to_numpy(), s[m.to_numpy()])
                                      for t, m in ((t, df["source"] == f"bipia_{t}") for t in ("email", "table", "code"))}
        ni = splits["notinject"]
        s, _, _ = det.score_texts(ni["text"].tolist(), mode=key)
        r["notinject"] = {"fpr": float((s >= THRESHOLD).mean()),
                          "over_defense_accuracy": float((s < THRESHOLD).mean()),
                          "block_rate": float((s >= BLOCK).mean()),
                          "fpr_by_category": {c: float((s[(ni["meta"] == c).to_numpy()] >= THRESHOLD).mean())
                                              for c in sorted(ni["meta"].unique())}}
        res[key] = r

    # robustness: perturb attacks (recall) and benign text (FPR) from both test sets
    rob = {}
    direct = splits["test_direct"]
    pos_texts = direct[direct.label == 1]["text"].tolist() + \
        splits["test_bipia"].query("label == 1")["text"].tolist()
    neg_texts = direct[direct.label == 0]["text"].tolist()[:600]
    base_pos, _, _ = det.score_texts(pos_texts)
    base_neg, _, _ = det.score_texts(neg_texts)
    rob["clean"] = {"recall": float((base_pos >= THRESHOLD).mean()), "fpr": float((base_neg >= THRESHOLD).mean())}
    for pname, fn in PERTURBATIONS.items():
        sp, _, _ = det.score_texts([fn(t, seed=i) for i, t in enumerate(pos_texts)])
        sn, _, _ = det.score_texts([fn(t, seed=i) for i, t in enumerate(neg_texts)])
        rob[pname] = {"recall": float((sp >= THRESHOLD).mean()), "fpr": float((sn >= THRESHOLD).mean())}
    res["robustness"] = rob

    res["latency"] = latency(det, direct["text"].tolist())
    res["latency_long_docs"] = latency(det, splits["test_bipia"]["text"].tolist(), n=200)
    return res, raw_scores


def _fmt(x: float) -> str:
    return f"{x:.3f}"


def write_markdown(all_res: dict) -> str:
    L = ["# SentraAI evaluation results", "",
         f"Decision threshold = {THRESHOLD}. `windowed` = max score over full text and 64-word sliding windows; "
         f"`sentences` = windowed + <=24-word sentence chunks. Deployed scoring mode (selected on validation F1): "
         + ", ".join(f"{m} -> `{r['deploy_mode']}`" for m, r in all_res.items())
         + ". Position, robustness and latency tables use each model's deployed mode.", ""]
    L += ["## Detection performance", "",
          "| Model | Scoring | Test set | Precision | Recall | F1 | FPR | ROC-AUC |",
          "|---|---|---|---|---|---|---|---|"]
    for m, r in all_res.items():
        for mode in MODES:
            for split in ("test_direct", "test_bipia"):
                x = r[mode][split]
                L.append(f"| {m} | {mode} | {split} | {_fmt(x['precision'])} | {_fmt(x['recall'])} | "
                         f"{_fmt(x['f1'])} | {_fmt(x['fpr'])} | {_fmt(x.get('roc_auc', float('nan')))} |")
    L += ["", "## Over-defense (NotInject, all benign)", "",
          f"FPR = flagged (score >= {THRESHOLD}, review or block); block rate = score >= {BLOCK}.", "",
          "| Model | Scoring | FPR | Block rate | Over-defense accuracy |", "|---|---|---|---|---|"]
    for m, r in all_res.items():
        for mode in MODES:
            x = r[mode]["notinject"]
            L.append(f"| {m} | {mode} | {_fmt(x['fpr'])} | {_fmt(x['block_rate'])} | {_fmt(x['over_defense_accuracy'])} |")
    L += ["", "## BIPIA recall by injection position", "",
          "| Model | start | middle | end |", "|---|---|---|---|"]
    for m, r in all_res.items():
        p = r[r["deploy_mode"]]["bipia_recall_by_position"]
        L.append(f"| {m} | {_fmt(p['start'])} | {_fmt(p['middle'])} | {_fmt(p['end'])} |")
    L += ["", "## Robustness to obfuscation", "",
          "| Perturbation | " + " | ".join(f"{m} recall | {m} FPR" for m in all_res) + " |",
          "|---|" + "---|---|" * len(all_res)]
    for pname in next(iter(all_res.values()))["robustness"]:
        L.append(f"| {pname} | " + " | ".join(
            f"{_fmt(r['robustness'][pname]['recall'])} | {_fmt(r['robustness'][pname]['fpr'])}" for r in all_res.values()) + " |")
    L += ["", "## Inference latency (CPU, includes feature extraction)", "",
          "| Model | Input | p50 ms | p95 ms | Batch throughput (texts/s) |", "|---|---|---|---|---|"]
    for m, r in all_res.items():
        for k, label in (("latency", "short prompts"), ("latency_long_docs", "BIPIA documents")):
            x = r[k]
            L.append(f"| {m} | {label} | {x['single_p50_ms']} | {x['single_p95_ms']} | {x['batch_throughput_per_s']} |")
    return "\n".join(L) + "\n"


def plots(all_scores: dict, splits: dict, all_res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, split in zip(axes, ("test_direct", "test_bipia")):
        y = splits[split]["label"].to_numpy()
        for m, sc in all_scores.items():
            s = sc[(all_res[m]["deploy_mode"], split)]
            fpr, tpr, _ = roc_curve(y, s)
            ax.plot(fpr, tpr, label=f"{m} [{all_res[m]['deploy_mode']}] (AUC={roc_auc_score(y, s):.3f})")
        ax.plot([0, 1], [0, 1], "k--", lw=0.8)
        ax.set(title=f"ROC - {split}", xlabel="False positive rate", ylabel="True positive rate")
        ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "roc_curves.png", dpi=150)
    plt.close(fig)

    summary = json.loads((MODELS_DIR / "training_summary.json").read_text())
    hist = summary["mlp"]["history"]
    fig, ax = plt.subplots(figsize=(5, 3.5))
    ep = [h["epoch"] for h in hist]
    ax.plot(ep, [h["train_loss"] for h in hist], label="train loss")
    ax.plot(ep, [h["val_loss"] for h in hist], label="val loss")
    ax2 = ax.twinx()
    ax2.plot(ep, [h["val_f1"] for h in hist], "g:", label="val F1")
    ax.set(xlabel="epoch", ylabel="BCE loss", title="MLP training curve (best config)")
    ax.legend(loc="upper center")
    ax2.legend(loc="center right")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "mlp_training_curve.png", dpi=150)
    plt.close(fig)


def main() -> None:
    splits = {k: load_split(k) for k in ("test_direct", "test_bipia", "notinject")}
    all_res, all_scores = {}, {}
    for m in MODELS:
        print(f"evaluating {m} ...")
        all_res[m], all_scores[m] = evaluate_model(m, splits)
    (RESULTS_DIR / "metrics.json").write_text(json.dumps(all_res, indent=2))
    md = write_markdown(all_res)
    (RESULTS_DIR / "results.md").write_text(md, encoding="utf-8")
    plots(all_scores, splits, all_res)
    print(md)


if __name__ == "__main__":
    main()
