"""Fine-tune a small transformer (DistilBERT) on the SentraAI training data and evaluate it on
the same test sets as the TF-IDF models. This gives a like-for-like transformer baseline (the
zero-shot DeBERTa in scripts/transformer_baseline.py was trained on different data).

Requires:  pip install transformers
Usage:     python scripts/finetune_transformer.py [--n-train 8000] [--epochs 2] [--max-len 128]
Outputs:   models/distilbert/ (weights, ~260 MB, not committed), results/finetuned_transformer_metrics.json
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sentra.data import load_split  # noqa: E402
from sentra.evaluate import binary_metrics  # noqa: E402
from sentra.paths import MODELS_DIR, RESULTS_DIR  # noqa: E402
from sentra.text import normalize, segments  # noqa: E402

MODEL_NAME = "distilbert-base-uncased"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-train", type=int, default=8000, help="training subsample (CPU budget)")
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--max-len", type=int, default=128)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=5e-5)
    args = ap.parse_args()

    torch.manual_seed(13)
    torch.set_num_threads(os.cpu_count() or 8)
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

    tok = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME, num_labels=2)

    train = load_split("train").sample(n=args.n_train, random_state=13).reset_index(drop=True)
    val = load_split("val").sample(n=min(1500, len(load_split("val"))), random_state=13).reset_index(drop=True)
    print(f"train={len(train)} (pos={int(train.label.sum())})  val={len(val)}", flush=True)

    def encode(texts):
        return tok([normalize(t) for t in texts], truncation=True, max_length=args.max_len,
                   padding=True, return_tensors="pt")

    @torch.no_grad()
    def predict(texts, bs=64):
        model.eval()
        out = []
        for i in range(0, len(texts), bs):
            enc = encode(texts[i:i + bs])
            out.append(torch.softmax(model(**enc).logits, -1)[:, 1].numpy())
        return np.concatenate(out) if out else np.zeros(0)

    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    steps = args.epochs * ((len(train) + args.batch - 1) // args.batch)
    sched = get_linear_schedule_with_warmup(opt, int(0.06 * steps), steps)
    from sklearn.metrics import f1_score

    best, history = -1.0, []
    out_dir = MODELS_DIR / "distilbert"
    for epoch in range(1, args.epochs + 1):
        model.train()
        order = np.random.default_rng(epoch).permutation(len(train))
        t0, total = time.perf_counter(), 0.0
        for k, i in enumerate(range(0, len(order), args.batch), 1):
            b = order[i:i + args.batch]
            enc = encode(train.text.iloc[b].tolist())
            loss = model(**enc, labels=torch.tensor(train.label.iloc[b].to_numpy())).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            total += loss.item()
            if k % 50 == 0:
                print(f"  epoch {epoch} step {k} loss={total / k:.4f} ({time.perf_counter() - t0:.0f}s)", flush=True)
        f1 = float(f1_score(val.label, predict(val.text.tolist()) >= 0.5))
        history.append({"epoch": epoch, "train_loss": total / k, "val_f1": f1, "seconds": time.perf_counter() - t0})
        print(f"epoch {epoch}: val_f1={f1:.4f}", flush=True)
        if f1 > best:
            best = f1
            model.save_pretrained(out_dir)
            tok.save_pretrained(out_dir)

    model = AutoModelForSequenceClassification.from_pretrained(out_dir)

    def doc_scores(texts, mode):
        pieces, bounds = [], [0]
        for t in texts:
            pieces += segments(t, mode)
            bounds.append(len(pieces))
        p = predict(pieces)
        return np.array([p[a:b].max() for a, b in zip(bounds[:-1], bounds[1:])])

    res = {"model": MODEL_NAME, "n_train": len(train), "epochs": args.epochs, "max_len": args.max_len,
           "history": history, "best_val_f1": best}
    for mode in ("whole_text", "windowed", "sentences"):
        r = {}
        for split in ("test_direct", "test_bipia"):
            df = load_split(split)
            r[split] = binary_metrics(df.label.to_numpy(), doc_scores(df.text.tolist(), mode))
        ni = load_split("notinject")
        r["notinject"] = {"fpr": float((doc_scores(ni.text.tolist(), mode) >= 0.5).mean())}
        res[mode] = r
        print(mode, {k: (round(v.get("f1", 0), 3), round(v["fpr"], 3)) for k, v in r.items()}, flush=True)

    texts = load_split("test_direct").text.tolist()[:200]
    times = []
    for t in texts:
        t0 = time.perf_counter()
        predict([t])
        times.append((time.perf_counter() - t0) * 1000)
    q = statistics.quantiles(times, n=100)
    res["latency"] = {"single_p50_ms": round(q[49], 2), "single_p95_ms": round(q[94], 2)}
    (RESULTS_DIR / "finetuned_transformer_metrics.json").write_text(json.dumps(res, indent=2))
    print("latency", res["latency"])


if __name__ == "__main__":
    main()
