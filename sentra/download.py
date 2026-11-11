"""Download raw benchmark data with retries (HF / GitHub connections can be flaky).

Usage:  python -m sentra.download
"""
from __future__ import annotations

import sys
import time

import requests

from .paths import RAW_DIR

HF_DATASETS = {
    # training / in-distribution data (direct prompt injections + benign prompts)
    "deepset": "deepset/prompt-injections",
    "safeguard": "xTRam1/safe-guard-prompt-injection",
    # over-defense benchmark: benign sentences containing trigger words
    "notinject": "leolee99/NotInject",
}

BIPIA_FILES = [
    "benchmark/email/train.jsonl",
    "benchmark/email/test.jsonl",
    "benchmark/table/train.jsonl",
    "benchmark/table/test.jsonl",
    "benchmark/code/train.jsonl",
    "benchmark/code/test.jsonl",
    "benchmark/text_attack_train.json",
    "benchmark/text_attack_test.json",
    "benchmark/code_attack_train.json",
    "benchmark/code_attack_test.json",
]
BIPIA_RAW = "https://raw.githubusercontent.com/microsoft/BIPIA/main/"


def _get(url: str, *, json: bool = False, retries: int = 8):
    last = None
    for i in range(retries):
        try:
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            return r.json() if json else r.content
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(min(2 * (i + 1), 10))
    raise RuntimeError(f"failed to fetch {url}: {last}")


def download_hf(name: str, repo: str) -> None:
    out = RAW_DIR / name
    out.mkdir(parents=True, exist_ok=True)
    meta = _get(f"https://huggingface.co/api/datasets/{repo}", json=True)
    files = [s["rfilename"] for s in meta["siblings"] if s["rfilename"].endswith(".parquet")]
    for f in files:
        dest = out / f.replace("/", "__")
        if dest.exists() and dest.stat().st_size > 0:
            continue
        dest.write_bytes(_get(f"https://huggingface.co/datasets/{repo}/resolve/main/{f}"))
        print(f"  {repo}: {f}")


def download_bipia() -> None:
    out = RAW_DIR / "bipia"
    for f in BIPIA_FILES:
        dest = out / f.replace("benchmark/", "")
        if dest.exists() and dest.stat().st_size > 0:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(_get(BIPIA_RAW + f))
        print(f"  bipia: {f}")


def main() -> int:
    ok = True
    for name, repo in HF_DATASETS.items():
        try:
            download_hf(name, repo)
            print(f"[ok] {repo}")
        except Exception as e:  # noqa: BLE001
            ok = False
            print(f"[fail] {repo}: {e}", file=sys.stderr)
    try:
        download_bipia()
        print("[ok] microsoft/BIPIA")
    except Exception as e:  # noqa: BLE001
        ok = False
        print(f"[fail] BIPIA: {e}", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
