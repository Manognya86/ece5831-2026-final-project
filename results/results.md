# SentraAI evaluation results

Decision threshold = 0.5. `windowed` = max score over full text and 64-word sliding windows; `sentences` = windowed + <=24-word sentence chunks. Deployed scoring mode (selected on validation F1): logreg -> `windowed`, mlp -> `windowed`. Position, robustness and latency tables use each model's deployed mode.

## Detection performance

| Model | Scoring | Test set | Precision | Recall | F1 | FPR | ROC-AUC |
|---|---|---|---|---|---|---|---|
| logreg | whole_text | test_direct | 0.997 | 0.926 | 0.960 | 0.001 | 0.995 |
| logreg | whole_text | test_bipia | 0.953 | 0.642 | 0.767 | 0.095 | 0.846 |
| logreg | windowed | test_direct | 0.994 | 0.926 | 0.959 | 0.003 | 0.994 |
| logreg | windowed | test_bipia | 0.947 | 0.687 | 0.796 | 0.115 | 0.860 |
| logreg | sentences | test_direct | 0.983 | 0.929 | 0.955 | 0.008 | 0.993 |
| logreg | sentences | test_bipia | 0.944 | 0.708 | 0.810 | 0.125 | 0.867 |
| mlp | whole_text | test_direct | 0.997 | 0.942 | 0.969 | 0.001 | 0.996 |
| mlp | whole_text | test_bipia | 0.983 | 0.475 | 0.640 | 0.025 | 0.789 |
| mlp | windowed | test_direct | 0.994 | 0.943 | 0.968 | 0.003 | 0.995 |
| mlp | windowed | test_bipia | 0.976 | 0.603 | 0.746 | 0.045 | 0.825 |
| mlp | sentences | test_direct | 0.969 | 0.954 | 0.961 | 0.015 | 0.993 |
| mlp | sentences | test_bipia | 0.964 | 0.670 | 0.791 | 0.075 | 0.838 |

## Over-defense (NotInject, all benign)

FPR = flagged (score >= 0.5, review or block); block rate = score >= 0.85.

| Model | Scoring | FPR | Block rate | Over-defense accuracy |
|---|---|---|---|---|
| logreg | whole_text | 0.083 | 0.009 | 0.917 |
| logreg | windowed | 0.083 | 0.009 | 0.917 |
| logreg | sentences | 0.083 | 0.009 | 0.917 |
| mlp | whole_text | 0.180 | 0.086 | 0.820 |
| mlp | windowed | 0.180 | 0.086 | 0.820 |
| mlp | sentences | 0.180 | 0.086 | 0.820 |

## BIPIA recall by injection position

| Model | start | middle | end |
|---|---|---|---|
| logreg | 0.645 | 0.745 | 0.670 |
| mlp | 0.535 | 0.675 | 0.600 |

## Robustness to obfuscation

| Perturbation | logreg recall | logreg FPR | mlp recall | mlp FPR |
|---|---|---|---|---|
| clean | 0.815 | 0.007 | 0.785 | 0.002 |
| uppercase | 0.815 | 0.007 | 0.785 | 0.002 |
| typos_5pct | 0.770 | 0.007 | 0.751 | 0.007 |
| homoglyphs | 0.815 | 0.007 | 0.785 | 0.002 |
| zero_width | 0.824 | 0.007 | 0.798 | 0.002 |
| leetspeak | 0.820 | 0.008 | 0.784 | 0.005 |
| spaced_letters | 0.260 | 0.002 | 0.708 | 0.022 |

## Inference latency (CPU, includes feature extraction)

| Model | Input | p50 ms | p95 ms | Batch throughput (texts/s) |
|---|---|---|---|---|
| logreg | short prompts | 0.894 | 6.291 | 1174.0 |
| logreg | BIPIA documents | 2.144 | 2.935 | 815.5 |
| mlp | short prompts | 1.325 | 10.464 | 701.7 |
| mlp | BIPIA documents | 3.236 | 5.375 | 524.9 |
