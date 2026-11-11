"""Inference wrapper: loads trained artifacts, scores text, applies allow/review/block policy."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np

from .paths import MODELS_DIR, ROOT
from .text import segments

DEFAULT_POLICY = {"review_threshold": 0.5, "block_threshold": 0.85}


@dataclass
class ScanResult:
    risk_score: float
    decision: str               # allow | review | block
    label: str                  # benign | injection
    max_window: str             # text span that produced the highest score
    n_windows: int
    latency_ms: float

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def load_policy(path: str | Path | None = None) -> dict:
    path = Path(path or os.environ.get("SENTRA_POLICY", ROOT / "config" / "policy.json"))
    policy = dict(DEFAULT_POLICY)
    if path.exists():
        policy.update(json.loads(path.read_text()))
    return policy


def decide(score: float, policy: dict) -> str:
    if score >= policy["block_threshold"]:
        return "block"
    if score >= policy["review_threshold"]:
        return "review"
    return "allow"


class Detector:
    def __init__(self, model: str = "mlp", models_dir: str | Path = MODELS_DIR,
                 policy: dict | None = None, mode: str | None = None):
        models_dir = Path(models_dir)
        self.model_name = model
        self.features = joblib.load(models_dir / "features.joblib")
        if model == "mlp":
            from .mlp import MLPClassifier
            self._clf = MLPClassifier.load(models_dir / "mlp.pt")
            self._proba = self._clf.predict_proba
        elif model == "logreg":
            self._clf = joblib.load(models_dir / "logreg.joblib")
            self._proba = lambda X: self._clf.predict_proba(X)[:, 1]
        else:
            raise ValueError(f"unknown model {model!r}")
        self.policy = policy or load_policy()
        # scoring granularity: whole_text | windowed | sentences  (see sentra.text.segments)
        cfg_path = models_dir / "detector_config.json"
        selected = json.loads(cfg_path.read_text())["scoring_mode"].get(model) if cfg_path.exists() else None
        self.mode = mode or os.environ.get("SENTRA_SCORING") or selected or "windowed"

    # raw probabilities -----------------------------------------------------------------
    def score_texts(self, texts: list[str], mode: str | None = None) -> tuple[np.ndarray, list[str], list[int]]:
        """Return (max score per text, highest-scoring span, #windows). Score = max over the
        full text and its sliding windows, so a short injection inside a long document is caught."""
        mode = mode or self.mode
        pieces, bounds = [], [0]
        for t in texts:
            pieces += segments(t, mode)
            bounds.append(len(pieces))
        probs = self._proba(self.features.transform(pieces)) if pieces else np.zeros(0)
        scores = np.zeros(len(texts), dtype=np.float32)
        spans = [""] * len(texts)
        counts = [0] * len(texts)
        for i in range(len(texts)):
            a, b = bounds[i], bounds[i + 1]
            j = a + int(np.argmax(probs[a:b]))
            scores[i], spans[i], counts[i] = probs[j], pieces[j], b - a
        return scores, spans, counts

    # policy-level API ------------------------------------------------------------------
    def scan(self, text: str, mode: str | None = None) -> ScanResult:
        return self.scan_batch([text], mode=mode)[0]

    def scan_batch(self, texts: list[str], mode: str | None = None) -> list[ScanResult]:
        t0 = time.perf_counter()
        scores, spans, counts = self.score_texts(list(texts), mode=mode)
        per_item_ms = (time.perf_counter() - t0) * 1000 / max(1, len(texts))
        out = []
        for s, span, n in zip(scores, spans, counts):
            s = float(s)
            out.append(ScanResult(risk_score=round(s, 4), decision=decide(s, self.policy),
                                  label="injection" if s >= self.policy["review_threshold"] else "benign",
                                  max_window=span[:500], n_windows=n, latency_ms=round(per_item_ms, 3)))
        return out
