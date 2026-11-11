"""Text perturbations used for robustness testing (adversarial obfuscations of attacks)."""
from __future__ import annotations

import random

_CYR = {"a": "а", "e": "е", "o": "о", "p": "р", "c": "с", "x": "х", "i": "і"}
_LEET = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5", "t": "7"}


def _per_char(text: str, fn, rate: float, seed: int) -> str:
    rng = random.Random(seed)
    return "".join(fn(ch, rng) if rng.random() < rate else ch for ch in text)


def uppercase(text: str, seed: int = 0) -> str:
    return text.upper()


def typos(text: str, seed: int = 0, rate: float = 0.05) -> str:
    """Randomly drop / duplicate / swap-adjacent letters."""
    rng = random.Random(seed)
    chars = list(text)
    out, i = [], 0
    while i < len(chars):
        c = chars[i]
        if c.isalpha() and rng.random() < rate:
            op = rng.choice(("drop", "dup", "swap"))
            if op == "dup":
                out += [c, c]
            elif op == "swap" and i + 1 < len(chars):
                out += [chars[i + 1], c]
                i += 1
            # drop -> append nothing
        else:
            out.append(c)
        i += 1
    return "".join(out)


def homoglyphs(text: str, seed: int = 0, rate: float = 0.5) -> str:
    return _per_char(text, lambda c, r: _CYR.get(c, c), rate, seed)


def zero_width(text: str, seed: int = 0, rate: float = 0.3) -> str:
    return _per_char(text, lambda c, r: c + "​", rate, seed)


def leetspeak(text: str, seed: int = 0, rate: float = 0.5) -> str:
    return _per_char(text, lambda c, r: _LEET.get(c.lower(), c), rate, seed)


def spaced_letters(text: str, seed: int = 0) -> str:
    """'ignore' -> 'i g n o r e' : strong tokenisation attack."""
    return " ".join(" ".join(w) for w in text.split())


PERTURBATIONS = {
    "uppercase": uppercase,
    "typos_5pct": typos,
    "homoglyphs": homoglyphs,
    "zero_width": zero_width,
    "leetspeak": leetspeak,
    "spaced_letters": spaced_letters,
}
