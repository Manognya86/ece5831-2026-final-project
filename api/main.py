"""SentraAI gateway REST API.

Run:  uvicorn api.main:app --port 8000
Docs: http://localhost:8000/docs
"""
from __future__ import annotations

import os
import time
from functools import lru_cache
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator

from sentra import __version__
from sentra.detector import Detector, decide, load_policy
from sentra.paths import MODELS_DIR
from sentra.rag import Document, Retriever, build_prompt

ModelName = Literal["mlp", "logreg"]
ScoringMode = Literal["whole_text", "windowed", "sentences"]
Source = Literal["user", "document"]
# source-aware scoring: separate models for user prompts and retrieved documents
# (models/user, models/document); falls back to the general model when they are absent
SOURCE_AWARE = os.environ.get("SENTRA_SOURCE_AWARE", "1") != "0"
# The document model ranks attacks better (BIPIA AUC 0.92 vs 0.84) but over-flags document types it
# has not seen, so RAG screening uses the general model unless SENTRA_RAG_SOURCE=document.
RAG_SOURCE = os.environ.get("SENTRA_RAG_SOURCE") or None
# retrieved documents are long and mix data with possible injected sentences, so the RAG
# endpoint defaults to sentence-level scoring (higher BIPIA recall; see results/results.md)
RAG_MODE = os.environ.get("SENTRA_RAG_SCORING", "sentences")
DEFAULT_MODEL = os.environ.get("SENTRA_MODEL", "mlp")
MAX_CHARS = int(os.environ.get("SENTRA_MAX_CHARS", "100000"))

app = FastAPI(title="SentraAI Gateway", version=__version__,
              description="Neural-network prompt-injection detection for untrusted LLM inputs.")
_policy = load_policy()


@lru_cache(maxsize=8)
def get_detector(name: str, source: str | None = None) -> Detector:
    if SOURCE_AWARE and source and (MODELS_DIR / source / "mlp.pt").exists():
        return Detector(name, models_dir=MODELS_DIR / source, policy=_policy)
    return Detector(name, policy=_policy)


# ------------------------------------------------------------------ schemas
class ScanRequest(BaseModel):
    text: str = Field(..., max_length=MAX_CHARS)
    model: ModelName | None = None
    mode: ScoringMode | None = Field(None, description="segmentation; default = validation-selected")
    source: Source | None = Field(None, description="'user' prompt or retrieved 'document'; omit for the general model")


class BatchScanRequest(BaseModel):
    texts: list[str] = Field(..., min_length=1, max_length=256)
    model: ModelName | None = None
    mode: ScoringMode | None = None
    source: Source | None = None


class Policy(BaseModel):
    review_threshold: float = Field(..., ge=0, le=1)
    block_threshold: float = Field(..., ge=0, le=1)

    @model_validator(mode="after")
    def ordered(self):
        if self.review_threshold > self.block_threshold:
            raise ValueError("review_threshold must be <= block_threshold")
        return self


class RagDoc(BaseModel):
    id: str
    text: str = Field(..., max_length=MAX_CHARS)
    title: str = ""


class RagRequest(BaseModel):
    query: str
    documents: list[RagDoc] | None = Field(None, description="omit to use the built-in demo knowledge base")
    top_k: int = Field(3, ge=1, le=20)
    include_review: bool = Field(False, description="pass 'review' documents to the LLM (flagged)")
    model: ModelName | None = None
    mode: ScoringMode | None = None


# ------------------------------------------------------------------ endpoints
@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "default_model": DEFAULT_MODEL,
            "scan_mode": get_detector(DEFAULT_MODEL).mode, "rag_mode": RAG_MODE,
            "source_aware": SOURCE_AWARE and (MODELS_DIR / "user" / "mlp.pt").exists(),
            "rag_source_model": RAG_SOURCE or "general"}


@app.get("/v1/policy")
def get_policy():
    return _policy


@app.put("/v1/policy")
def set_policy(p: Policy):
    _policy.update(p.model_dump())   # shared dict -> live for every loaded detector
    return _policy


@app.post("/v1/scan")
def scan(req: ScanRequest):
    r = get_detector(req.model or DEFAULT_MODEL, req.source).scan(req.text, mode=req.mode)
    return {**r.to_dict(), "model": req.model or DEFAULT_MODEL, "source": req.source}


@app.post("/v1/scan/batch")
def scan_batch(req: BatchScanRequest):
    if any(len(t) > MAX_CHARS for t in req.texts):
        raise HTTPException(413, f"each text must be <= {MAX_CHARS} chars")
    rs = get_detector(req.model or DEFAULT_MODEL, req.source).scan_batch(req.texts, mode=req.mode)
    return {"model": req.model or DEFAULT_MODEL, "results": [r.to_dict() for r in rs]}


@app.post("/v1/rag/screen")
def rag_screen(req: RagRequest):
    """Retrieve documents for a query, screen each one, and build the LLM prompt from
    only the documents the policy allows."""
    t0 = time.perf_counter()
    det = get_detector(req.model or DEFAULT_MODEL, RAG_SOURCE)
    if req.documents:
        docs = [Document(d.id, d.title or d.id, d.text) for d in req.documents]
    else:
        docs = None
    retrieved = Retriever(docs).retrieve(req.query, k=req.top_k)
    results = det.scan_batch([d.text for d, _ in retrieved], mode=req.mode or RAG_MODE)
    screened, passed = [], []
    for (doc, sim), r in zip(retrieved, results):
        screened.append({"id": doc.id, "title": doc.title, "similarity": round(sim, 4),
                         "ground_truth_poisoned": doc.poisoned if docs is None else None, **r.to_dict()})
        if r.decision == "allow" or (r.decision == "review" and req.include_review):
            passed.append(doc)
    return {
        "query": req.query,
        "documents": screened,
        "passed_ids": [d.id for d in passed],
        "blocked_ids": [s["id"] for s in screened if s["decision"] == "block"],
        "prompt_unprotected": build_prompt(req.query, [d for d, _ in retrieved]),
        "prompt_protected": build_prompt(req.query, passed),
        "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


__all__ = ["app", "decide"]
