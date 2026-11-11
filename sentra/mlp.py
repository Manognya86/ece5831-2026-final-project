"""Multi-Layer Perceptron trained with backpropagation on sparse TF-IDF features."""
from __future__ import annotations

import copy
import time
from dataclasses import asdict, dataclass, field

import numpy as np
import scipy.sparse as sp
import torch
from torch import nn


@dataclass
class MLPConfig:
    hidden: tuple[int, ...] = (256, 64)
    dropout: float = 0.3
    lr: float = 1e-3
    weight_decay: float = 1e-5
    batch_size: int = 128
    max_epochs: int = 20
    patience: int = 3
    class_weight: str = "balanced"   # "balanced" (pos_weight = n_neg / n_pos) or "none"
    seed: int = 13
    extra: dict = field(default_factory=dict)


def to_torch_sparse(x: sp.csr_matrix) -> torch.Tensor:
    coo = x.tocoo()
    idx = torch.from_numpy(np.vstack([coo.row, coo.col]).astype(np.int64))
    return torch.sparse_coo_tensor(idx, torch.from_numpy(coo.data.astype(np.float32)), coo.shape,
                                   check_invariants=False).coalesce()


class SparseMLP(nn.Module):
    def __init__(self, in_dim: int, hidden=(256, 64), dropout: float = 0.3):
        super().__init__()
        hidden = tuple(hidden)
        # first layer is applied with a sparse matmul (input is ~50k-dim, very sparse)
        self.w0 = nn.Parameter(torch.empty(hidden[0], in_dim))
        self.b0 = nn.Parameter(torch.zeros(hidden[0]))
        nn.init.kaiming_uniform_(self.w0, a=5 ** 0.5)
        layers: list[nn.Module] = [nn.ReLU(), nn.Dropout(dropout)]
        for a, b in zip(hidden[:-1], hidden[1:]):
            layers += [nn.Linear(a, b), nn.ReLU(), nn.Dropout(dropout)]
        layers.append(nn.Linear(hidden[-1], 1))
        self.head = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = torch.sparse.mm(x, self.w0.t()) if x.is_sparse else x @ self.w0.t()
        return self.head(h + self.b0).squeeze(-1)


class MLPClassifier:
    def __init__(self, in_dim: int, config: MLPConfig | None = None):
        self.config = config or MLPConfig()
        self.in_dim = in_dim
        torch.manual_seed(self.config.seed)
        self.model = SparseMLP(in_dim, self.config.hidden, self.config.dropout)
        self.history: list[dict] = []

    # ------------------------------------------------------------------ training
    def fit(self, X: sp.csr_matrix, y: np.ndarray, X_val: sp.csr_matrix, y_val: np.ndarray,
            verbose: bool = True) -> "MLPClassifier":
        from sklearn.metrics import f1_score

        cfg = self.config
        rng = np.random.default_rng(cfg.seed)
        y = np.asarray(y, dtype=np.float32)
        ratio = (y == 0).sum() / max(1, (y == 1).sum()) if cfg.class_weight == "balanced" else 1.0
        pos_weight = torch.tensor(ratio, dtype=torch.float32)
        loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
        opt = torch.optim.AdamW(self.model.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
        Xv = to_torch_sparse(X_val)
        yv = torch.from_numpy(np.asarray(y_val, dtype=np.float32))

        best, best_state, bad = -1.0, None, 0
        for epoch in range(1, cfg.max_epochs + 1):
            t0 = time.perf_counter()
            self.model.train()
            order = rng.permutation(X.shape[0])
            total = 0.0
            for i in range(0, len(order), cfg.batch_size):
                b = order[i:i + cfg.batch_size]
                xb, yb = to_torch_sparse(X[b]), torch.from_numpy(y[b])
                opt.zero_grad()
                loss = loss_fn(self.model(xb), yb)
                loss.backward()          # backpropagation
                opt.step()
                total += loss.item() * len(b)
            self.model.eval()
            with torch.no_grad():
                logits = self.model(Xv)
                val_loss = loss_fn(logits, yv).item()
                val_f1 = f1_score(y_val, (torch.sigmoid(logits) >= 0.5).numpy().astype(int))
            rec = {"epoch": epoch, "train_loss": total / len(order), "val_loss": val_loss,
                   "val_f1": float(val_f1), "seconds": time.perf_counter() - t0}
            self.history.append(rec)
            if verbose:
                print(f"    epoch {epoch:2d} train_loss={rec['train_loss']:.4f} val_loss={val_loss:.4f} "
                      f"val_f1={val_f1:.4f} ({rec['seconds']:.1f}s)")
            if val_f1 > best + 1e-4:
                best, best_state, bad = val_f1, copy.deepcopy(self.model.state_dict()), 0
            else:
                bad += 1
                if bad >= cfg.patience:
                    break
        if best_state is not None:
            self.model.load_state_dict(best_state)
        self.best_val_f1 = best
        return self

    # ------------------------------------------------------------------ inference
    @torch.no_grad()
    def predict_proba(self, X: sp.csr_matrix, batch_size: int = 1024) -> np.ndarray:
        self.model.eval()
        out = []
        for i in range(0, X.shape[0], batch_size):
            out.append(torch.sigmoid(self.model(to_torch_sparse(X[i:i + batch_size]))).numpy())
        return np.concatenate(out) if out else np.zeros(0, dtype=np.float32)

    # ------------------------------------------------------------------ persistence
    def save(self, path) -> None:
        torch.save({"state_dict": self.model.state_dict(), "in_dim": self.in_dim,
                    "config": asdict(self.config), "history": self.history}, path)

    @classmethod
    def load(cls, path) -> "MLPClassifier":
        ck = torch.load(path, map_location="cpu", weights_only=False)
        cfg = ck["config"]
        cfg["hidden"] = tuple(cfg["hidden"])
        obj = cls(ck["in_dim"], MLPConfig(**cfg))
        obj.model.load_state_dict(ck["state_dict"])
        obj.model.eval()
        obj.history = ck.get("history", [])
        return obj

    def n_params(self) -> int:
        return sum(p.numel() for p in self.model.parameters())
