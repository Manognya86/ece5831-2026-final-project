"""TF-IDF feature extraction (word n-grams + character n-grams)."""
from __future__ import annotations

import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer

from .text import normalize


class FeatureExtractor:
    """Word 1-2 grams capture instruction phrasing ("ignore previous instructions");
    char 3-5 grams add robustness to misspellings, leetspeak and code snippets."""

    def __init__(self, word_features: int = 20000, char_features: int = 30000):
        self.word = TfidfVectorizer(preprocessor=normalize, lowercase=True, ngram_range=(1, 2),
                                    max_features=word_features, min_df=2, sublinear_tf=True,
                                    token_pattern=r"(?u)\b\w+\b")
        self.char = TfidfVectorizer(preprocessor=normalize, lowercase=True, analyzer="char_wb",
                                    ngram_range=(3, 5), max_features=char_features, min_df=3,
                                    sublinear_tf=True)

    def fit(self, texts) -> "FeatureExtractor":
        self.word.fit(texts)
        self.char.fit(texts)
        return self

    def transform(self, texts) -> sp.csr_matrix:
        return sp.hstack([self.word.transform(texts), self.char.transform(texts)], format="csr")

    @property
    def dim(self) -> int:
        return len(self.word.vocabulary_) + len(self.char.vocabulary_)
