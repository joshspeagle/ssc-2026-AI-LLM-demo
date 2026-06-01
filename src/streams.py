"""Synthetic score streams with KNOWN per-step true quantiles.

Using exponential scores ``S_t ~ Exp(mean = scale_t)`` gives a closed-form true
upper ``(1 - alpha)`` quantile (equivalently, the threshold q with P(S_t > q) = alpha):

    q*_t(alpha) = scale_t * (-ln alpha).

So the optimal-threshold path length is V(alpha) = (-ln alpha) * sum_t |scale_t - scale_{t-1}|,
which we can compute exactly -- essential for verifying the tracking / lower-bound results.

Each generator returns ``(scores, scale)``; the true threshold is obtained via
:func:`qstar`.
"""
from __future__ import annotations

import numpy as np


def qstar(scale, alpha: float) -> np.ndarray:
    """True threshold q*_t with P(S_t > q*_t) = alpha for Exp(mean=scale_t) scores."""
    return np.asarray(scale, dtype=float) * (-np.log(alpha))


def path_length(scale, alpha: float) -> float:
    """V = sum_t |q*_t - q*_{t-1}|, the total variation of the optimal threshold."""
    q = qstar(scale, alpha)
    return float(np.sum(np.abs(np.diff(q))))


def _exp_scores(scale, rng) -> np.ndarray:
    scale = np.asarray(scale, dtype=float)
    return rng.exponential(scale=scale)


def gen_stationary(T: int, scale: float = 3.0, seed: int = 0):
    """i.i.d. exponential scores, constant scale (path length 0)."""
    rng = np.random.default_rng(seed)
    sc = np.full(T, float(scale))
    return _exp_scores(sc, rng), sc


def gen_smooth_drift(T: int, base: float = 3.0, amp: float = 2.0,
                     n_cycles: float = 3.0, rw: float = 0.0, seed: int = 0):
    """Exponential scores whose scale drifts smoothly (sinusoid + optional random walk)."""
    rng = np.random.default_rng(seed)
    t = np.arange(T)
    sc = base + amp * 0.5 * (1 + np.sin(2 * np.pi * n_cycles * t / T))
    if rw > 0:
        sc = sc + np.cumsum(rng.normal(0, rw, size=T))
    sc = np.clip(sc, 0.2, None)
    return _exp_scores(sc, rng), sc


def gen_changepoint(T: int, scales=(2.0, 8.0, 3.0, 10.0), seed: int = 0):
    """Exponential scores with abrupt scale change-points (piecewise-constant scale)."""
    rng = np.random.default_rng(seed)
    scales = list(scales)
    seg = T // len(scales)
    sc = np.empty(T)
    for i in range(T):
        sc[i] = scales[min(i // seg, len(scales) - 1)]
    return _exp_scores(sc, rng), sc


def gen_triangle_ramp(T: int, lo: float = 2.0, hi: float = 12.0, n_cycles: int = 3,
                      seed: int = 0):
    """Exponential scores whose scale is a continuous triangle wave lo<->hi.

    The optimal threshold is piecewise *linear* (continuous, monotone within each
    segment), so the Theorem-4 pigeonhole lower bound max_t |q_t - q*_t| >= V/(2N)
    applies. Total variation of the scale is 2 * n_cycles * (hi - lo).
    """
    rng = np.random.default_rng(seed)
    period = T / n_cycles
    t = np.arange(T)
    frac = (t % period) / period            # 0..1 within each cycle
    tri = np.where(frac < 0.5, 2 * frac, 2 * (1 - frac))   # 0->1->0 triangle
    sc = lo + (hi - lo) * tri
    return _exp_scores(sc, rng), sc


def gen_lower_bound_family(T: int, n_pieces: int, lo: float = 2.0, hi: float = 8.0,
                           seed: int = 0):
    """Adversarial-ish construction for the T4 lower bound.

    The scale alternates between ``lo`` and ``hi`` across ``n_pieces`` equal blocks, so
    the optimal threshold makes ``n_pieces - 1`` jumps of fixed size. Any predictor with
    few interval changes must lag these jumps, incurring local coverage error.
    """
    rng = np.random.default_rng(seed)
    seg = T // n_pieces
    sc = np.empty(T)
    for i in range(T):
        blk = min(i // seg, n_pieces - 1)
        sc[i] = hi if (blk % 2 == 1) else lo
    return _exp_scores(sc, rng), sc
