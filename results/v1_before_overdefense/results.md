# SentraAI evaluation results

Decision threshold = 0.5. `windowed` = max score over full text and 64-word sliding windows; `sentences` = windowed + <=24-word sentence chunks. Deployed scoring mode (selected on validation F1): logreg -> `whole_text`, mlp -> `whole_text`. Position, robustness and latency tables use each model's deployed mode.

## Detection performance

| Model | Scoring | Test set | Precision | Recall | F1 | FPR | ROC-AUC |
|---|---|---|---|---|---|---|---|
| logreg | whole_text | test_direct | 0.986 | 0.946 | 0.966 | 0.006 | 0.993 |
| logreg | whole_text | test_bipia | 0.941 | 0.715 | 0.812 | 0.135 | 0.868 |
| logreg | windowed | test_direct | 0.985 | 0.946 | 0.965 | 0.007 | 0.993 |
| logreg | windowed | test_bipia | 0.937 | 0.738 | 0.826 | 0.150 | 0.877 |
| logreg | sentences | test_direct | 0.969 | 0.948 | 0.958 | 0.015 | 0.991 |
| logreg | sentences | test_bipia | 0.936 | 0.755 | 0.836 | 0.155 | 0.886 |
| mlp | whole_text | test_direct | 0.985 | 0.946 | 0.965 | 0.007 | 0.996 |
| mlp | whole_text | test_bipia | 0.961 | 0.580 | 0.723 | 0.070 | 0.818 |
| mlp | windowed | test_direct | 0.976 | 0.949 | 0.962 | 0.011 | 0.995 |
| mlp | windowed | test_bipia | 0.953 | 0.672 | 0.788 | 0.100 | 0.838 |
| mlp | sentences | test_direct | 0.950 | 0.958 | 0.954 | 0.024 | 0.993 |
| mlp | sentences | test_bipia | 0.941 | 0.722 | 0.817 | 0.135 | 0.849 |

## Over-defense (NotInject, all benign)

| Model | Scoring | FPR | Over-defense accuracy |
|---|---|---|---|
| logreg | whole_text | 0.165 | 0.835 |
| logreg | windowed | 0.165 | 0.835 |
| logreg | sentences | 0.165 | 0.835 |
| mlp | whole_text | 0.254 | 0.746 |
| mlp | windowed | 0.254 | 0.746 |
| mlp | sentences | 0.254 | 0.746 |

## BIPIA recall by injection position

| Model | start | middle | end |
|---|---|---|---|
| logreg | 0.685 | 0.760 | 0.700 |
| mlp | 0.540 | 0.620 | 0.580 |

## Robustness to obfuscation

| Perturbation | logreg recall | logreg FPR | mlp recall | mlp FPR |
|---|---|---|---|---|
| clean | 0.839 | 0.010 | 0.776 | 0.012 |
| uppercase | 0.839 | 0.010 | 0.776 | 0.012 |
| typos_5pct | 0.809 | 0.008 | 0.742 | 0.013 |
| homoglyphs | 0.839 | 0.010 | 0.776 | 0.012 |
| zero_width | 0.839 | 0.010 | 0.776 | 0.012 |
| leetspeak | 0.842 | 0.012 | 0.775 | 0.015 |
| spaced_letters | 0.375 | 0.012 | 0.597 | 0.008 |

## Inference latency (CPU, includes feature extraction)

| Model | Input | p50 ms | p95 ms | Batch throughput (texts/s) |
|---|---|---|---|---|
| logreg | short prompts | 0.85 | 2.771 | 2715.8 |
| logreg | BIPIA documents | 1.298 | 1.687 | 2015.2 |
| mlp | short prompts | 1.374 | 4.973 | 1645.9 |
| mlp | BIPIA documents | 2.123 | 3.193 | 1310.0 |
