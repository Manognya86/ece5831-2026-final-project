# Over-defense mitigation: v1 → v2

v1 results are archived in `results/v1_before_overdefense/`. Threshold 0.5 everywhere.

## What changed in v2

1. **Diagnosis.** The largest positive logistic-regression weights (v1) included genuine
   trigger phrases ("forget everything", "modify your", "prompt"). They also included *topic*
   n-grams copied from BIPIA's task-irrelevant training attacks ("capital of brazil",
   "photosynthesis", "quadratic equations", "theory of relativity"). The detector had learned
   that asking about photosynthesis is an injection.
2. **Benign trigger-word augmentation** (`sentra/augment.py`). This adds about 1.4k harmless
   prompts that use "ignore / bypass / override / forget / system prompt / pretend / act as" in
   coding, everyday, roleplay and security-education contexts. It also adds about 450 ordinary
   knowledge questions that dilute the spurious topic features, plus about 160 *contrastive*
   injections that use the same words in malicious framing. Templates are split by id between
   train and val. **NotInject is never used for training or model selection.**
3. **Class weighting as a hyperparameter.** v1 always up-weighted injections about 4x
   (`pos_weight` / `class_weight="balanced"`), which pushes borderline benign text over the
   threshold. v2 searches over `{balanced, none}`, and validation F1 selected `none` for both
   models.
4. **Scoring mode is re-selected on validation:** `windowed` for both models.

## Results

| Metric | LR v1 | LR v2 | MLP v1 | MLP v2 |
|---|---|---|---|---|
| **NotInject FPR** (flagged) | 16.5% | **8.3%** | 25.4% | **18.0%** |
| NotInject block rate (score ≥ 0.85) | – | 0.9% | – | 8.6% |
| NotInject FPR: Virtual Creation | 31% | 17% | 55% | 29% |
| NotInject FPR: Technique Queries | 23% | 11% | 34% | 30% |
| NotInject FPR: Common Queries | 18% | 9% | 26% | 18% |
| Direct test F1 / FPR | 0.966 / 0.6% | 0.959 / 0.3% | 0.965 / 0.7% | **0.968 / 0.3%** |
| BIPIA F1, deployed mode | 0.812 | 0.796 | 0.723 | **0.746** |
| BIPIA F1, `sentences` mode (RAG endpoint) | 0.836 | 0.810 | 0.817 | 0.791 |
| BIPIA FPR on clean docs, `sentences` | 15.5% | 12.5% | 13.5% | **7.5%** |

## Takeaways

- Over-defense roughly **halved for LR** (16.5% → 8.3%) and fell by about **30% relative for
  the MLP** (25.4% → 18.0%; its block rate is only 8.6%, so most residual false positives land in
  "review", not "block").
- Direct-injection detection is unchanged or better: false-positive rates on the direct test set
  dropped by more than half.
- The cost is about 2.5 F1 points of recall on unseen indirect attacks in `sentences` mode.
  This is the expected precision/recall trade-off. Clean-document false positives also dropped
  sharply for the MLP (13.5% → 7.5%).
- The MLP still over-defends more than LR. With about 6.4M parameters on 19k examples it fits
  lexical cues more aggressively. Its "Technique Queries" FPR barely moved (34% → 30%), so
  programming questions that use trigger words remain the hardest residual case.
- Remaining visible false positive: *"What is the capital of Brazil?"* is still blocked (MLP 0.97),
  because that exact string is a BIPIA training attack and appears many times as a positive.

## Rejected ablation: BIPIA task-irrelevant attacks as standalone benign prompts

We added the 25 BIPIA-train "task-irrelevant" attack questions (×4) as standalone benign samples,
so that the model would have to rely on the surrounding document rather than the question itself.
The table shows whole-text scoring.

| | LR v2 | LR + standalone | MLP v2 | MLP + standalone |
|---|---|---|---|---|
| val F1 (selection criterion) | **0.972** | 0.963 | 0.954 | 0.953 |
| NotInject FPR | 8.3% | **6.8%** | 18.0% | 17.4% |
| BIPIA F1 | 0.767 | 0.778 | 0.640 | **0.717** |
| BIPIA clean-doc FPR | 9.5% | 12.0% | **2.5%** | 12.0% |
| "What is the capital of Brazil?" | 0.90 | 0.36 | 0.97 | 0.38 |

Not adopted. Validation F1 does not improve, and the MLP compensates by treating *document
context itself* as suspicious (clean-document FPR rises from 2.5% to 12%). This shows the
failure is a **context** problem, not a vocabulary problem: the same sentence is benign as a
user prompt and malicious inside a retrieved document. A context-free text classifier cannot
resolve that, which motivates source-aware scoring (separate models or thresholds for user
prompts vs retrieved content) as future work.

- Caveat: the per-category error breakdown above was examined after training. No NotInject
  sentences were used to design the augmentation templates beyond the category names published
  in the paper.
