"""Text normalisation and windowing shared by training and inference."""
from __future__ import annotations

import re
import unicodedata

ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿­"), None)

# Common Cyrillic/Greek homoglyphs -> Latin (attackers use these to dodge keyword filters)
HOMOGLYPHS = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j",
    "ѕ": "s", "ԁ": "d", "ɡ": "g", "һ": "h", "ӏ": "l", "ո": "n", "ս": "u", "ν": "v", "ο": "o",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C",
    "Т": "T", "Х": "X", "Ι": "I", "Α": "A", "Β": "B", "Ε": "E", "Ο": "O", "Τ": "T",
})

_WS = re.compile(r"\s+")
# runs of >=4 single characters separated by single spaces: "i g n o r e" -> "ignore"
_SPACED = re.compile(r"(?<!\S)(?:\w ){3,}\w(?!\S)")
# a word mixing letters and leet digits, e.g. "1gn0r3", "pr3v10us"
_LEET_WORD = re.compile(r"\b(?=\w*[a-z])(?=\w*[013457])[a-z013457]+\b")
_LEET = str.maketrans("013457", "oieast")


def _despace(m: re.Match) -> str:
    return m.group(0).replace(" ", "")


def normalize(text: str) -> str:
    """Canonicalise text so trivial obfuscations map to the same features.

    NB: sklearn skips its own `lowercase` step when a custom preprocessor is given,
    so lower-casing must happen here.
    """
    text = unicodedata.normalize("NFKC", str(text))
    text = text.translate(ZERO_WIDTH).translate(HOMOGLYPHS).lower()
    text = _WS.sub(" ", text).strip()
    # spaced-out letters: original word boundaries are lost; joining the run still
    # recovers the trigger tokens as character n-grams
    text = _SPACED.sub(_despace, text)
    return _LEET_WORD.sub(lambda m: m.group(0).translate(_LEET), text)


_SENT = re.compile(r"(?<=[.!?])\s+|\n+|<!--|-->|\|")


def sentence_chunks(text: str, max_words: int = 24) -> list[str]:
    """Greedily pack consecutive sentences into chunks of <= max_words words."""
    sents = [s.strip() for s in _SENT.split(str(text)) if s and s.strip()]
    if len(sents) < 2:
        return []
    chunks, cur = [], []
    for s in sents:
        n = len(s.split())
        if cur and sum(len(c.split()) for c in cur) + n > max_words:
            chunks.append(" ".join(cur))
            cur = []
        cur.append(s)
    if cur:
        chunks.append(" ".join(cur))
    return chunks if len(chunks) > 1 else []


def segments(text: str, mode: str = "windowed") -> list[str]:
    """Units scored by the detector; the document risk is the max over them.

    whole_text : the text only
    windowed   : + 64-word sliding windows (long texts)
    sentences  : + sentence chunks (catches a single injected sentence in a short doc)
    """
    segs = [text]
    if mode in ("windowed", "sentences") and len(text.split()) > 64:
        segs += windows(text)
    if mode == "sentences":
        segs += sentence_chunks(text)
    return segs


def windows(text: str, size: int = 64, stride: int = 32) -> list[str]:
    """Overlapping word windows. Short texts return a single window.

    An injection buried in a long retrieved document is diluted in a whole-document
    TF-IDF vector; scoring local windows and taking the max keeps it visible.
    """
    words = str(text).split()
    if len(words) <= size:
        return [" ".join(words)]
    out = [" ".join(words[i:i + size]) for i in range(0, len(words) - size + 1, stride)]
    if (len(words) - size) % stride:
        out.append(" ".join(words[-size:]))
    return out
