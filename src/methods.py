"""Online conformal prediction methods.

All methods consume an exogenous stream of nonconformity scores ``S_t`` (the score
``s(x_t, y_t)`` does not depend on the emitted threshold), output an emitted threshold
``q_t`` per round, and record the miscoverage indicator ``err_t = 1{S_t > q_t}``.

For a symmetric regression score ``s = |y - mu_hat(x)|`` the prediction interval is
``[mu_hat - q_t, mu_hat + q_t]`` with width ``2 q_t``; the number of interval *changes*
and the total variation of ``q`` are our stability metrics.

The flagship method is :func:`run_db_aci` (Deadband-ACI). :func:`run_aci` is the
Gibbs--Candes (2021) baseline. Both use the *unclipped, self-bounding* threshold-space
formulation, for which the coverage telescoping identity is exact.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class CPRun:
    """Result of running an online CP method on a score stream.

    Attributes
    ----------
    q : (T,) emitted threshold (radius) at each round.
    err : (T,) miscoverage indicators in {0, 1}.
    g : (T+1,) internal integrator path (g[0] = q_init, g[t] = state after t updates).
        For ACI, ``q == g[:-1]``.
    meta : parameters / bookkeeping.
    """

    q: np.ndarray
    err: np.ndarray
    g: np.ndarray
    meta: dict = field(default_factory=dict)

    @property
    def miscoverage(self) -> float:
        return float(self.err.mean())

    @property
    def coverage(self) -> float:
        return float(1.0 - self.err.mean())

    @property
    def n_changes(self) -> int:
        return int(np.count_nonzero(np.diff(self.q) != 0.0))

    @property
    def tv(self) -> float:
        """Total variation of the emitted threshold."""
        return float(np.sum(np.abs(np.diff(self.q))))

    @property
    def widths(self) -> np.ndarray:
        """Symmetric interval widths (2 * radius)."""
        return 2.0 * self.q

    def rolling_coverage(self, window: int) -> np.ndarray:
        """Local coverage 1 - mean(err) over a trailing window (length T-window+1)."""
        c = np.convolve(1.0 - self.err, np.ones(window), "valid") / window
        return c


def run_aci(scores, alpha: float, eta: float, q_init: float = 0.0) -> CPRun:
    """Adaptive Conformal Inference (Gibbs & Candes, 2021), threshold-space form.

    q_{t+1} = q_t + eta (err_t - alpha),  err_t = 1{S_t > q_t}.
    """
    scores = np.asarray(scores, dtype=float)
    T = scores.shape[0]
    q = np.empty(T)
    err = np.empty(T)
    g = np.empty(T + 1)
    g[0] = q_init
    cur = float(q_init)
    for t in range(T):
        q[t] = cur
        e = 1.0 if scores[t] > cur else 0.0
        err[t] = e
        cur = cur + eta * (e - alpha)
        g[t + 1] = cur
    return CPRun(q=q, err=err, g=g,
                 meta=dict(method="ACI", alpha=alpha, eta=eta, q_init=q_init))


def run_db_aci(scores, alpha: float, eta: float, delta: float,
               q_init: float = 0.0) -> CPRun:
    """Deadband-ACI (this work).

    Internal integrator (standard ACI, driven by the *emitted* threshold's errors):
        g_{t+1} = g_t + eta (err_t - alpha),  err_t = 1{S_t > q_t}.
    Lazy emission with deadband half-width ``delta``:
        q_{t+1} = g_{t+1}  if |g_{t+1} - q_t| >= delta   (snap to ideal)
                = q_t      otherwise                     (hold).

    ``delta = 0`` recovers :func:`run_aci` exactly.
    """
    scores = np.asarray(scores, dtype=float)
    T = scores.shape[0]
    q = np.empty(T)
    err = np.empty(T)
    g = np.empty(T + 1)
    g[0] = q_init
    gcur = float(q_init)
    qcur = float(q_init)
    for t in range(T):
        q[t] = qcur
        e = 1.0 if scores[t] > qcur else 0.0
        err[t] = e
        gcur = gcur + eta * (e - alpha)
        g[t + 1] = gcur
        if abs(gcur - qcur) >= delta:
            qcur = gcur
    return CPRun(q=q, err=err, g=g,
                 meta=dict(method="DB-ACI", alpha=alpha, eta=eta, delta=delta,
                           q_init=q_init))


# --------------------------------------------------------------------------- #
# Baselines
# --------------------------------------------------------------------------- #

def _pinball(u, tau):
    """Pinball / quantile loss rho_tau(u), u = S - q, minimised at the tau-quantile."""
    return np.where(u >= 0, tau * u, (tau - 1.0) * u)


def run_pid(scores, alpha: float, eta: float = 0.1, k_i: float = 0.5,
            c_sat: float = 20.0, q_init: float = 0.0) -> CPRun:
    """Conformal PID (proportional + integral), in the style of Angelopoulos et al. (2023).

    q_{t+1} = q_t + eta (err_t - alpha) + eta k_i tanh(I_t / c_sat),
    with integrator I_t = sum_{s<=t} (err_s - alpha) (saturated for anti-windup).
    The proportional term is ACI; the integral term removes residual coverage bias.
    (The optional 'scorecaster' derivative term is omitted on synthetic streams where
    scores are not forecastable; it is added for the real-data study.)
    """
    scores = np.asarray(scores, dtype=float)
    T = scores.shape[0]
    q = np.empty(T)
    err = np.empty(T)
    g = np.empty(T + 1)
    g[0] = q_init
    cur = float(q_init)
    integ = 0.0
    for t in range(T):
        q[t] = cur
        e = 1.0 if scores[t] > cur else 0.0
        err[t] = e
        ce = e - alpha
        integ += ce
        cur = cur + eta * ce + eta * k_i * np.tanh(integ / c_sat)
        g[t + 1] = cur
    return CPRun(q=q, err=err, g=g,
                 meta=dict(method="PID", alpha=alpha, eta=eta, k_i=k_i, c_sat=c_sat))


def run_dtaci(scores, alpha: float, gammas=None, eta_lr: float = 0.1,
              sigma: float = 0.01, q_init: float = 0.0) -> CPRun:
    """DtACI: aggregate a grid of ACI experts with different step sizes (Gibbs & Candes 2022).

    Each expert i runs ACI in threshold space with step gamma_i and is scored by the
    pinball loss; experts are combined by exponential weights with uniform mixing
    ``sigma`` (for non-stationarity). The emitted threshold is the weighted mean.
    Losses are normalised by a running score scale so ``eta_lr`` is scale-robust.
    """
    scores = np.asarray(scores, dtype=float)
    T = scores.shape[0]
    tau = 1.0 - alpha
    if gammas is None:
        gammas = np.array([0.005, 0.01, 0.02, 0.04, 0.08, 0.16, 0.32, 0.64])
    k = len(gammas)
    qi = np.full(k, float(q_init))
    w = np.ones(k) / k
    q = np.empty(T)
    err = np.empty(T)
    g = np.empty(T + 1)
    g[0] = q_init
    scale = 1.0  # running score scale for loss normalisation
    for t in range(T):
        qhat = float(np.dot(w, qi) / w.sum())
        q[t] = qhat
        e = 1.0 if scores[t] > qhat else 0.0
        err[t] = e
        # per-expert losses (pinball) and ACI updates use each expert's own threshold
        u = scores[t] - qi
        losses = _pinball(u, tau)
        scale = 0.999 * scale + 0.001 * abs(scores[t])
        w = w * np.exp(-eta_lr * losses / max(scale, 1e-6))
        w = w / w.sum()
        w = (1.0 - sigma) * w + sigma / k          # uniform mixing
        err_i = (scores[t] > qi).astype(float)
        qi = qi + gammas * (err_i - alpha)         # each expert: ACI step
        g[t + 1] = float(np.dot(w, qi) / w.sum())
    return CPRun(q=q, err=err, g=g,
                 meta=dict(method="DtACI", alpha=alpha, gammas=np.asarray(gammas),
                           eta_lr=eta_lr, sigma=sigma))


def run_sfogd(scores, alpha: float, D=None, q_init: float = 0.0,
              eps: float = 1e-8) -> CPRun:
    """Scale-free OGD on the pinball loss (Bhatnagar et al. 2023, the SAOCP base learner).

    Subgradient of the pinball loss w.r.t. the threshold is ``sub = alpha - err``; the
    scale-free step is ``lr_t = D / sqrt(sum_{s<=t} sub_s^2)`` so no learning rate need be
    tuned. ``D`` is a radius/scale; if ``None`` it is a running (predictable) estimate of
    the score scale. Like the other per-round methods it changes the interval every round.
    """
    scores = np.asarray(scores, dtype=float)
    T = scores.shape[0]
    q = np.empty(T)
    err = np.empty(T)
    g = np.empty(T + 1)
    g[0] = q_init
    cur = float(q_init)
    G2 = 0.0
    Dscale = 1.0  # running predictable scale estimate
    for t in range(T):
        q[t] = cur
        e = 1.0 if scores[t] > cur else 0.0
        err[t] = e
        sub = alpha - e
        G2 += sub * sub
        D_t = float(D) if D is not None else max(Dscale, 1e-3)
        lr = D_t / np.sqrt(G2 + eps)
        cur = cur - lr * sub
        Dscale = 0.999 * Dscale + 0.001 * abs(scores[t])
        g[t + 1] = cur
    return CPRun(q=q, err=err, g=g,
                 meta=dict(method="SF-OGD", alpha=alpha, D=D))
