"""Behavioral tests for baseline online-CP methods (PID, DtACI, SAOCP).

Baselines must (a) achieve approximately nominal marginal coverage on stationary
*and* drifting streams, and (b) churn the interval nearly every round -- which is
exactly the instability that Deadband-ACI removes.
"""
import numpy as np
import pytest

from src.methods import run_pid, run_dtaci, run_sfogd
from src.streams import gen_stationary, gen_smooth_drift


METHODS = [
    ("PID", lambda s, a: run_pid(s, alpha=a, eta=0.1, k_i=0.5, c_sat=20.0)),
    ("DtACI", lambda s, a: run_dtaci(s, alpha=a)),
    ("SF-OGD", lambda s, a: run_sfogd(s, alpha=a)),
]


@pytest.mark.parametrize("name,fn", METHODS)
@pytest.mark.parametrize("alpha", [0.1, 0.2])
def test_baseline_coverage_stationary(name, fn, alpha):
    s, _ = gen_stationary(40000, scale=3.0, seed=21)
    r = fn(s, alpha)
    assert abs(r.miscoverage - alpha) < 0.03, f"{name} miscov={r.miscoverage:.3f}"


@pytest.mark.parametrize("name,fn", METHODS)
@pytest.mark.parametrize("alpha", [0.1, 0.2])
def test_baseline_coverage_drift(name, fn, alpha):
    s, _ = gen_smooth_drift(40000, base=3.0, amp=3.0, n_cycles=5.0, seed=22)
    r = fn(s, alpha)
    assert abs(r.miscoverage - alpha) < 0.05, f"{name} miscov={r.miscoverage:.3f}"


@pytest.mark.parametrize("name,fn", METHODS)
def test_baseline_churns_every_round(name, fn):
    # per-step methods change the emitted interval almost every round
    s, _ = gen_stationary(20000, scale=3.0, seed=23)
    r = fn(s, 0.1)
    assert r.n_changes > 0.8 * (len(s) - 1), f"{name} n_changes={r.n_changes}"


def test_dtaci_matches_best_aci_coverage_under_drift():
    # DtACI should track coverage without picking a single eta
    from src.methods import run_aci
    s, _ = gen_smooth_drift(40000, base=3.0, amp=4.0, n_cycles=8.0, seed=24)
    rd = run_dtaci(s, alpha=0.1)
    ra = run_aci(s, alpha=0.1, eta=0.05)
    assert abs(rd.miscoverage - 0.1) < 0.04
    assert abs(ra.miscoverage - 0.1) < 0.04
