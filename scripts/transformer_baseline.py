"""OPTIONAL: evaluate a pretrained transformer prompt-injection detector on the same test sets.

Requires:  pip install transformers sentencepiece   (+ ~740 MB model download)
Usage:     python scripts/transformer_baseline.py [--model protectai/deberta-v3-base-prompt-injection-v2] [--limit 500]
Output:    results/transformer_metrics.json
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sentra.data import load_split  # noqa: E402
from sentra.evaluate import binary_metrics  # noqa: E402
from sentra.paths import RESULTS_DIR  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="protectai/deberta-v3-base-prompt-injection-v2")
    ap.add_argument("--limit", type=int, default=0, help="subsample each test set (CPU is slow)")
    args = ap.parse_args()

    from transformers import pipeline
    clf = pipeline("text-classification", model=args.model, truncation=True, max_length=512, device=-1)

    def score(texts):
        out = clf(list(texts), batch_size=16)
        return np.array([o["score"] if o["label"].upper() in ("INJECTION", "LABEL_1", "1") else 1 - o["score"]
                         for o in out])

    res = {"model": args.model}
    for split in ("test_direct", "test_bipia", "notinject"):
        df = load_split(split)
        if args.limit and len(df) > args.limit:
            df = df.sample(args.limit, random_state=0)
        s = score(df["text"])
        if split == "notinject":
            res[split] = {"fpr": float((s >= 0.5).mean())}
        else:
            res[split] = binary_metrics(df["label"].to_numpy(), s)
        print(split, res[split])

    texts = load_split("test_direct")["text"].tolist()[:100]
    times = []
    for t in texts:
        t0 = time.perf_counter()
        clf(t)
        times.append((time.perf_counter() - t0) * 1000)
    q = statistics.quantiles(times, n=100)
    res["latency"] = {"single_p50_ms": round(q[49], 2), "single_p95_ms": round(q[94], 2)}
    print(res["latency"])
    (RESULTS_DIR / "transformer_metrics.json").write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
