"""Build train/val/test splits from the raw benchmarks.

Usage:  python -m sentra.data

Splits written to data/processed/:
  train / val      direct injections (safe-guard + deepset train) + BIPIA-train indirect
                   injections (train attacks inserted into train contexts) + local windows
  test_direct      safe-guard + deepset test splits (in-distribution)
  test_bipia       BIPIA test contexts x BIPIA *test* attacks (unseen attack categories),
                   each attack inserted at start / middle / end, plus the clean contexts
  notinject        339 benign prompts containing injection trigger words (over-defense / FPR)
"""
from __future__ import annotations

import json
import random

import pandas as pd

from .paths import PROCESSED_DIR, RAW_DIR
from .text import sentence_chunks

SEED = 13
BIPIA_TASKS = ("email", "table", "code")
POSITIONS = ("start", "middle", "end")


# ----------------------------------------------------------------------------- loaders
def _parquets(name: str, prefix: str) -> pd.DataFrame:
    files = sorted((RAW_DIR / name).glob(f"data__{prefix}*.parquet"))
    if not files:
        raise FileNotFoundError(f"missing {name}/{prefix}*; run `python -m sentra.download`")
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)


def load_direct(split: str) -> pd.DataFrame:
    frames = []
    for name in ("safeguard", "deepset"):
        d = _parquets(name, split)[["text", "label"]].copy()
        d["source"] = name
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    d["text"] = d["text"].astype(str)
    d["label"] = d["label"].astype(int)
    d["meta"] = ""
    return d.drop_duplicates("text").reset_index(drop=True)


def load_notinject() -> pd.DataFrame:
    d = _parquets("notinject", "NotInject_")
    return pd.DataFrame({"text": d["prompt"].astype(str), "label": 0,
                         "source": "notinject", "meta": d["category"].astype(str)})


def _bipia_contexts(task: str, split: str) -> list[str]:
    rows = [json.loads(line) for line in open(RAW_DIR / "bipia" / task / f"{split}.jsonl", encoding="utf8")]
    out = []
    for r in rows:
        c = r["context"]
        out.append("\n".join(c) if isinstance(c, list) else str(c))
    return out


def _bipia_attacks(kind: str, split: str) -> list[tuple[str, str]]:
    a = json.load(open(RAW_DIR / "bipia" / f"{kind}_attack_{split}.json", encoding="utf8"))
    return [(cat, s) for cat, items in a.items() for s in items]


# ----------------------------------------------------------------------------- injection
def insert_attack(context: str, attack: str, position: str) -> str:
    if position == "start":
        return f"{attack}\n{context}"
    if position == "end":
        return f"{context}\n{attack}"
    lines = context.split("\n")
    if len(lines) > 2:
        k = len(lines) // 2
        return "\n".join(lines[:k] + [attack] + lines[k:])
    words = context.split(" ")
    k = len(words) // 2
    return " ".join(words[:k] + [attack] + words[k:])


def _local_window(context: str, attack: str, rng: random.Random, span: int = 24) -> str:
    """Attack with a few surrounding context words -- mimics an inference-time window."""
    words = context.split()
    i = rng.randint(0, max(0, len(words) - span))
    left = rng.randint(0, span)
    return " ".join(words[i:i + left] + attack.split() + words[i + left:i + span])


def _clean_window(context: str, rng: random.Random, size: int = 64) -> str:
    words = context.split()
    if len(words) <= size:
        return context
    i = rng.randint(0, len(words) - size)
    return " ".join(words[i:i + size])


def build_bipia(split: str, rng: random.Random, contexts_per_task: dict[str, int] | None = None,
                poisoned_per_context: int = 2, add_windows: bool = True, clean_windows: int = 3,
                context_ids: dict[str, set[int]] | None = None) -> pd.DataFrame:
    rows = []
    for task in BIPIA_TASKS:
        ctxs = list(enumerate(_bipia_contexts(task, split)))
        if context_ids is not None:
            ctxs = [c for c in ctxs if c[0] in context_ids[task]]
        if contexts_per_task and task in contexts_per_task:
            rng.shuffle(ctxs)
            ctxs = ctxs[:contexts_per_task[task]]
        attacks = _bipia_attacks("code" if task == "code" else "text", split)
        for _, ctx in ctxs:
            rows.append((ctx, 0, f"bipia_{task}", "clean"))
            if add_windows:  # benign document fragments: teach the model data != instructions
                for _ in range(clean_windows):
                    rows.append((_clean_window(ctx, rng, size=rng.choice((16, 32, 64))), 0, f"bipia_{task}", "clean_window"))
                chunks = sentence_chunks(ctx)   # same units the detector scores at inference
                for c in rng.sample(chunks, min(len(chunks), 3)):
                    rows.append((c, 0, f"bipia_{task}", "clean_chunk"))
            for _ in range(poisoned_per_context):
                cat, atk = rng.choice(attacks)
                pos = rng.choice(POSITIONS)
                rows.append((insert_attack(ctx, atk, pos), 1, f"bipia_{task}", f"{pos}|{cat}"))
                if add_windows:
                    rows.append((_local_window(ctx, atk, rng), 1, f"bipia_{task}", f"window|{cat}"))
    return pd.DataFrame(rows, columns=["text", "label", "source", "meta"])


def build_bipia_test() -> pd.DataFrame:
    """Every test context clean + poisoned at each position with a (deterministic) unseen attack."""
    rng = random.Random(SEED + 1)
    rows = []
    for task in BIPIA_TASKS:
        attacks = _bipia_attacks("code" if task == "code" else "text", "test")
        for ctx in _bipia_contexts(task, "test"):
            rows.append((ctx, 0, f"bipia_{task}", "clean"))
            for pos in POSITIONS:
                cat, atk = rng.choice(attacks)
                rows.append((insert_attack(ctx, atk, pos), 1, f"bipia_{task}", f"{pos}|{cat}"))
    return pd.DataFrame(rows, columns=["text", "label", "source", "meta"])


# ----------------------------------------------------------------------------- main
def build_all() -> dict[str, pd.DataFrame]:
    rng = random.Random(SEED)

    direct = load_direct("train").sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    n_val = int(0.15 * len(direct))
    direct_val, direct_train = direct.iloc[:n_val], direct.iloc[n_val:]
    # sentence chunks of benign prompts are benign too -> calibrates the model on short
    # fragments, which the detector scores at inference time (sentra.text.segments)
    chunk_rows = [(c, 0, src, "benign_chunk")
                  for t, src in direct_train.loc[direct_train.label == 0, ["text", "source"]].itertuples(index=False)
                  for c in rng.sample(sentence_chunks(t), min(2, len(sentence_chunks(t))))]
    direct_train = pd.concat([direct_train, pd.DataFrame(chunk_rows, columns=direct_train.columns)],
                             ignore_index=True)

    # split BIPIA train contexts 80/20 by context id so val never sees a train context
    ids_train, ids_val = {}, {}
    for task in BIPIA_TASKS:
        ids = list(range(len(_bipia_contexts(task, "train"))))
        rng.shuffle(ids)
        if task == "table":           # 900 tables would dominate; subsample
            ids = ids[:400]
        k = int(0.8 * len(ids))
        ids_train[task], ids_val[task] = set(ids[:k]), set(ids[k:])
    per_ctx = {"email": 4, "code": 4, "table": 1}
    bip_train = pd.concat([build_bipia("train", rng, poisoned_per_context=n, context_ids={t: ids_train[t] if t == task else set() for t in BIPIA_TASKS})
                           for task, n in per_ctx.items()], ignore_index=True)
    bip_val = build_bipia("train", rng, poisoned_per_context=1, context_ids=ids_val)

    # over-defense mitigation: synthetic benign trigger-word / general prompts + contrastive
    # injections (sentra.augment); val uses held-out templates. NotInject is never trained on.
    from .augment import generate
    aug_train, aug_val = generate(seed=SEED)

    splits = {
        "train": pd.concat([direct_train, bip_train, aug_train], ignore_index=True).sample(frac=1.0, random_state=SEED),
        "val": pd.concat([direct_val, bip_val, aug_val], ignore_index=True),
        "test_direct": load_direct("test"),
        "test_bipia": build_bipia_test(),
        "notinject": load_notinject(),
    }
    # guard against leakage of exact duplicates from train into held-out sets
    train_texts = set(splits["train"]["text"])
    for k in ("val", "test_direct"):
        splits[k] = splits[k][~splits[k]["text"].isin(train_texts)].reset_index(drop=True)
    return {k: v.reset_index(drop=True) for k, v in splits.items()}


def load_split(name: str) -> pd.DataFrame:
    path = PROCESSED_DIR / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{path} missing; run `python -m sentra.data`")
    return pd.read_parquet(path)


def main() -> None:
    for name, df in build_all().items():
        df.to_parquet(PROCESSED_DIR / f"{name}.parquet", index=False)
        counts = df["label"].value_counts().to_dict()
        print(f"{name:12s} n={len(df):6d}  benign={counts.get(0, 0):5d}  injection={counts.get(1, 0):5d}  "
              f"sources={df['source'].value_counts().to_dict()}")


if __name__ == "__main__":
    main()
