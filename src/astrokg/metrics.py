"""Precision / recall / F1 over sets of experiments, with a bootstrap interval for F1."""

import random


def counts(pred: set, gold: set) -> tuple[int, int, int]:
    """True positives, false positives, false negatives for one paper."""
    return len(pred & gold), len(pred - gold), len(gold - pred)


def prf(rows: list[tuple[int, int, int]]) -> tuple[float, float, float]:
    """Micro precision, recall, F1: counts summed over all papers first."""
    tp, fp, fn = (sum(r[i] for r in rows) for i in range(3))
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def bootstrap_f1(rows: list[tuple[int, int, int]], n: int = 1000, seed: int = 42) -> tuple[float, float]:
    """95 % interval for F1: draw the papers again with replacement n times, take the 2.5 and 97.5 percentiles."""
    rng = random.Random(seed)
    f1s = sorted(prf([rng.choice(rows) for _ in rows])[2] for _ in range(n))
    return f1s[int(0.025 * n)], f1s[int(0.975 * n) - 1]
