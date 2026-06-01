"""Experiment harness: run all online-CP methods on a score stream and score them.

Metrics (per run):
  - marginal miscoverage / coverage and coverage gap |miscov - alpha|
  - mean / median interval width (= 2 * threshold for symmetric scores)
  - n_changes (interval changes) and width total variation
  - worst-window (local) miscoverage error -- local coverage quality
  - if the true conditional law is known (exponential scores), the EXACT instantaneous
    miscoverage P(S_t > q_t) = exp(-q_t / scale_t), giving exact local coverage error and
    tracking RMSE vs the true threshold q*_t.
"""
from __future__ import annotations

import numpy as np

from .methods import run_aci, run_db_aci, run_pid, run_dtaci, run_sfogd


def inst_miscov_exp(q, scale) -> np.ndarray:
    """Exact P(S_t > q_t) for Exp(mean=scale_t) scores (q clipped at 0)."""
    q = np.maximum(np.asarray(q, dtype=float), 0.0)
    return np.exp(-q / np.asarray(scale, dtype=float))


def worst_window_miscov(err, alpha: float, window: int) -> float:
    """max over trailing windows of |mean(err) - alpha| (local coverage error)."""
    err = np.asarray(err, dtype=float)
    if len(err) < window:
        window = len(err)
    c = np.convolve(err, np.ones(window), "valid") / window
    return float(np.max(np.abs(c - alpha)))


def metrics(run, alpha: float, scale=None, window: int = 500) -> dict:
    q, err = run.q, run.err
    T = len(q)
    m = dict(
        method=run.meta.get("method", "?"),
        miscoverage=float(err.mean()),
        coverage=float(1.0 - err.mean()),
        coverage_gap=float(abs(err.mean() - alpha)),
        mean_width=float(2.0 * q.mean()),
        median_width=float(2.0 * np.median(q)),
        n_changes=int(run.n_changes),
        width_tv=float(2.0 * run.tv),
        changes_per_1k=float(run.n_changes / T * 1000.0),
        worst_window_miscov=worst_window_miscov(err, alpha, window),
    )
    if scale is not None:
        im = inst_miscov_exp(q, scale)
        qs = np.asarray(scale, dtype=float) * (-np.log(alpha))
        m["mean_inst_cov_err"] = float(np.mean(np.abs(im - alpha)))
        m["max_inst_cov_err"] = float(np.max(np.abs(im - alpha)))
        m["tracking_rmse"] = float(np.sqrt(np.mean((q - qs) ** 2)))
    return m


def run_all(scores, alpha: float, eta: float, delta: float, q_init: float = 0.0,
            pid_ki: float = 0.5, pid_csat: float = 20.0) -> dict:
    """Run the flagship and all baselines on the same score stream.

    DB-ACI and ACI and PID share ``eta`` (matched adaptation capability); DtACI and SF-OGD
    self-tune. Returns an ordered dict {method_name: CPRun}.
    """
    return {
        "ACI": run_aci(scores, alpha, eta, q_init),
        "DB-ACI": run_db_aci(scores, alpha, eta, delta, q_init),
        "PID": run_pid(scores, alpha, eta, pid_ki, pid_csat, q_init),
        "DtACI": run_dtaci(scores, alpha, q_init=q_init),
        "SF-OGD": run_sfogd(scores, alpha, q_init=q_init),
    }
