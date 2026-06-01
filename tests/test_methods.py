"""Test-first specification of the online conformal methods.

These tests encode the paper's *deterministic* theorems and therefore double as
verification checks (V1, V2 in the design spec). They must hold for EVERY input
sequence, so we test on adversarial / stationary / drifting score streams.

Theorems under test (DB-ACI, unclipped self-bounding formulation):
  T1 coverage:   |mean(err) - alpha| == (g_T - g_0)/(eta T)  (exact telescoping)
                 and <= (B + 2 delta + 2 eta c_alpha)/(eta T)         [bounded scores]
  T2 stability:  #changes <= eta c_alpha T / delta ;  TV(q_emit) <= TV(g_internal)
  self-bound:    g in [-(delta+eta c_alpha), B + delta + eta c_alpha]
  reduction:     delta = 0  =>  DB-ACI == ACI
"""
import numpy as np
import pytest

from src.methods import run_aci, run_db_aci


def _stream(kind, T, seed=0):
    rng = np.random.default_rng(seed)
    if kind == "stationary":            # iid, bounded in [0, B]
        s = rng.gamma(shape=2.0, scale=1.0, size=T)
        return np.clip(s, 0, 20.0)
    if kind == "drift":                 # slow random-walk drift in location
        loc = 5.0 + np.cumsum(rng.normal(0, 0.02, size=T))
        s = np.abs(rng.normal(loc, 1.0))
        return np.clip(s, 0, 60.0)
    if kind == "changepoint":           # abrupt regime shifts
        s = np.empty(T)
        levels = [2.0, 9.0, 4.0, 12.0]
        for i in range(T):
            lv = levels[(i // (T // 4 + 1)) % len(levels)]
            s[i] = abs(rng.normal(lv, 0.8))
        return np.clip(s, 0, 40.0)
    if kind == "adversarial":           # alternating extreme bursts
        s = np.where(rng.random(T) < 0.5, 0.1, 15.0)
        s[::50] = 30.0
        return s
    raise ValueError(kind)


STREAMS = ["stationary", "drift", "changepoint", "adversarial"]
ALPHAS = [0.1, 0.2, 0.5]
ETAS = [0.01, 0.05, 0.2]
DELTAS = [0.05, 0.25, 1.0, 3.0]


@pytest.mark.parametrize("kind", STREAMS)
@pytest.mark.parametrize("alpha", ALPHAS)
@pytest.mark.parametrize("eta", ETAS)
def test_aci_telescoping_identity_exact(kind, alpha, eta):
    s = _stream(kind, 3000, seed=1)
    r = run_aci(s, alpha=alpha, eta=eta, q_init=0.0)
    lhs = r.err.mean() - alpha
    rhs = (r.g[-1] - r.g[0]) / (eta * len(s))
    assert abs(lhs - rhs) < 1e-9


@pytest.mark.parametrize("kind", STREAMS)
@pytest.mark.parametrize("alpha", ALPHAS)
@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("delta", DELTAS)
def test_db_aci_telescoping_identity_exact(kind, alpha, eta, delta):
    s = _stream(kind, 3000, seed=2)
    r = run_db_aci(s, alpha=alpha, eta=eta, delta=delta, q_init=0.0)
    lhs = r.err.mean() - alpha
    rhs = (r.g[-1] - r.g[0]) / (eta * len(s))
    assert abs(lhs - rhs) < 1e-9


@pytest.mark.parametrize("kind", STREAMS)
@pytest.mark.parametrize("alpha", ALPHAS)
@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("delta", DELTAS)
def test_db_aci_coverage_bound_T1(kind, alpha, eta, delta):
    s = _stream(kind, 3000, seed=3)
    B = float(s.max())
    c = max(alpha, 1 - alpha)
    r = run_db_aci(s, alpha=alpha, eta=eta, delta=delta, q_init=0.0)
    gap = abs(r.err.mean() - alpha)
    # exact telescoping bound via realized range
    realized = (r.g.max() - r.g.min()) / (eta * len(s))
    assert gap <= realized + 1e-9
    # closed-form self-bounding bound
    closed = (B + 2 * delta + 2 * eta * c) / (eta * len(s))
    assert gap <= closed + 1e-9


@pytest.mark.parametrize("kind", STREAMS)
@pytest.mark.parametrize("alpha", ALPHAS)
@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("delta", DELTAS)
def test_g_self_bounding(kind, alpha, eta, delta):
    s = _stream(kind, 3000, seed=4)
    B = float(s.max())
    c = max(alpha, 1 - alpha)
    r = run_db_aci(s, alpha=alpha, eta=eta, delta=delta, q_init=0.0)
    assert r.g.min() >= -(delta + eta * c) - 1e-9
    assert r.g.max() <= B + delta + eta * c + 1e-9


@pytest.mark.parametrize("kind", STREAMS)
@pytest.mark.parametrize("alpha", ALPHAS)
@pytest.mark.parametrize("eta", ETAS)
def test_delta_zero_recovers_aci(kind, alpha, eta):
    s = _stream(kind, 2000, seed=5)
    ra = run_aci(s, alpha=alpha, eta=eta, q_init=0.0)
    rb = run_db_aci(s, alpha=alpha, eta=eta, delta=0.0, q_init=0.0)
    assert np.array_equal(ra.err, rb.err)
    assert np.allclose(ra.q, rb.q, atol=1e-12)


@pytest.mark.parametrize("kind", STREAMS)
@pytest.mark.parametrize("alpha", ALPHAS)
@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("delta", DELTAS)
def test_db_aci_switching_bound_T2(kind, alpha, eta, delta):
    s = _stream(kind, 3000, seed=6)
    c = max(alpha, 1 - alpha)
    r = run_db_aci(s, alpha=alpha, eta=eta, delta=delta, q_init=0.0)
    bound = eta * c * len(s) / delta
    assert r.n_changes <= bound + 1  # +1 slack for the initial emit / boundary


@pytest.mark.parametrize("kind", STREAMS)
@pytest.mark.parametrize("alpha", ALPHAS)
@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("delta", DELTAS)
def test_db_aci_tv_le_internal_T2(kind, alpha, eta, delta):
    s = _stream(kind, 3000, seed=7)
    r = run_db_aci(s, alpha=alpha, eta=eta, delta=delta, q_init=0.0)
    tv_emit = float(np.sum(np.abs(np.diff(r.q))))
    tv_internal = float(np.sum(np.abs(np.diff(r.g))))
    assert tv_emit <= tv_internal + 1e-9


@pytest.mark.parametrize("kind", STREAMS)
@pytest.mark.parametrize("alpha", ALPHAS)
@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("delta", DELTAS)
def test_db_aci_data_adaptive_switching_bound(kind, alpha, eta, delta):
    # N_T <= TV(g)/delta : each interval change moves q by >= delta, and the emitted
    # jumps sum to at most TV(g) (T2). This is tighter than eta*c_alpha*T/delta.
    s = _stream(kind, 3000, seed=12)
    r = run_db_aci(s, alpha=alpha, eta=eta, delta=delta, q_init=0.0)
    tv_internal = float(np.sum(np.abs(np.diff(r.g))))
    assert r.n_changes * delta <= float(np.sum(np.abs(np.diff(r.q)))) + 1e-9
    assert r.n_changes <= tv_internal / delta + 1e-9


def test_aci_changes_every_step():
    # ACI moves the threshold every round (err != alpha always for alpha in (0,1))
    s = _stream("stationary", 1000, seed=8)
    r = run_aci(s, alpha=0.1, eta=0.05, q_init=0.0)
    assert r.n_changes == len(s) - 1


def test_aci_coverage_converges_stationary():
    s = _stream("stationary", 40000, seed=9)
    r = run_aci(s, alpha=0.1, eta=0.05, q_init=0.0)
    assert abs(r.err.mean() - 0.1) < 0.02


def test_db_aci_coverage_matches_aci_stationary():
    # V3: stability is (asymptotically) free in marginal coverage
    s = _stream("stationary", 40000, seed=10)
    ra = run_aci(s, alpha=0.1, eta=0.05, q_init=0.0)
    rb = run_db_aci(s, alpha=0.1, eta=0.05, delta=1.0, q_init=0.0)
    assert abs(ra.err.mean() - 0.1) < 0.02
    assert abs(rb.err.mean() - 0.1) < 0.02
    assert abs(ra.err.mean() - rb.err.mean()) < 0.02


def test_db_aci_far_fewer_changes_stationary():
    # The motivating win: on a stationary stream DB-ACI locks while ACI churns.
    s = _stream("stationary", 40000, seed=11)
    ra = run_aci(s, alpha=0.1, eta=0.05, q_init=0.0)
    rb = run_db_aci(s, alpha=0.1, eta=0.05, delta=1.0, q_init=0.0)
    assert rb.n_changes < 0.2 * ra.n_changes
