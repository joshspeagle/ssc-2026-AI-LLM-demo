"""Synthetic experiments + figures for Stable Online Conformal Prediction.

Produces (results/):
  tables/synthetic_metrics.csv          coverage / width / #changes / TV / local-cov
  figures/fig_trajectories.{pdf,png}    F4: ACI vs DB-ACI thresholds under change-points
  figures/fig_running_coverage.{pdf,png} F3: rolling coverage (all hug 1-alpha)
  figures/fig_pareto.{pdf,png}          F2: coverage-stability + width-stability frontier
  figures/fig_tradeoff.{pdf,png}        T4: error x #changes ~ V on the ramp family
  figures/fig_verification.{pdf,png}    F5: realized coverage gap & #changes vs theory bounds

Also prints the V1/V2 verification evidence (deterministic bounds never violated).
"""
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.streams import (gen_stationary, gen_smooth_drift, gen_changepoint,
                         gen_lower_bound_family, gen_triangle_ramp, qstar, path_length)
from src.methods import run_aci, run_db_aci, run_pid, run_dtaci, run_sfogd
from src.experiments import run_all, metrics, inst_miscov_exp
from src.plotting import setup_style, style, savefig, METHOD_STYLE
import matplotlib.pyplot as plt

ALPHA = 0.1
ETA = 0.5            # matched step for ACI/DB-ACI/PID
DELTA_MAIN = 2.0     # representative deadband for the headline table
ORDER = ["ACI", "PID", "DtACI", "SF-OGD", "DB-ACI"]
os.makedirs("results/tables", exist_ok=True)
os.makedirs("results/figures", exist_ok=True)


# --------------------------------------------------------------------------- #
def metrics_table():
    rows = []
    settings = {
        "stationary": gen_stationary(20000, scale=3.0, seed=101),
        "smooth_drift": gen_smooth_drift(20000, base=3.0, amp=3.0, n_cycles=6.0, seed=102),
        "changepoint": gen_changepoint(20000, scales=(2.0, 8.0, 3.0, 10.0), seed=103),
    }
    for name, (scores, scale) in settings.items():
        runs = run_all(scores, ALPHA, ETA, DELTA_MAIN)
        for meth in ORDER:
            m = metrics(runs[meth], ALPHA, scale=scale, window=500)
            m["setting"] = name
            rows.append(m)
    keys = ["setting", "method", "coverage", "coverage_gap", "mean_width",
            "n_changes", "changes_per_1k", "width_tv", "worst_window_miscov",
            "mean_inst_cov_err", "tracking_rmse"]
    with open("results/tables/synthetic_metrics.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print("\n=== Synthetic metrics (alpha=%.2f, eta=%.2f, DB-ACI delta=%.2f) ==="
          % (ALPHA, ETA, DELTA_MAIN))
    print(f"{'setting':12s} {'method':8s} {'cov':>6s} {'gap':>7s} {'width':>7s} "
          f"{'changes':>8s} {'wTV':>9s} {'wwErr':>7s}")
    for r in rows:
        print(f"{r['setting']:12s} {r['method']:8s} {r['coverage']:6.3f} "
              f"{r['coverage_gap']:7.4f} {r['mean_width']:7.2f} {r['n_changes']:8d} "
              f"{r['width_tv']:9.1f} {r['worst_window_miscov']:7.4f}")
    return rows


# --------------------------------------------------------------------------- #
def fig_trajectories():
    scores, scale = gen_changepoint(6000, scales=(2.0, 8.0, 3.0, 10.0), seed=7)
    qs = qstar(scale, ALPHA)
    ra = run_aci(scores, ALPHA, ETA)
    rb = run_db_aci(scores, ALPHA, ETA, DELTA_MAIN)
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    t = np.arange(len(scores))
    ax.plot(t, qs, color="0.2", ls=":", lw=1.3, label=r"optimal $q^\ast_t$", zorder=5)
    ax.plot(t, ra.q, **{**style("ACI"), "marker": None, "alpha": 0.8})
    ax.plot(t, rb.q, **{**style("DB-ACI"), "marker": None})
    ax.set_xlabel("round $t$")
    ax.set_ylabel("threshold $q_t$")
    ax.set_title("Threshold tracking under abrupt regime shifts")
    ax.legend(ncol=3, loc="upper left")
    savefig(fig, "fig_trajectories")


def fig_running_coverage():
    scores, scale = gen_smooth_drift(20000, base=3.0, amp=3.0, n_cycles=6.0, seed=202)
    runs = run_all(scores, ALPHA, ETA, DELTA_MAIN)
    W = 1000
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    for meth in ORDER:
        rc = runs[meth].rolling_coverage(W)
        ax.plot(np.arange(len(rc)) + W, rc, **{**style(meth), "marker": None,
                "alpha": 0.9 if meth == "DB-ACI" else 0.7})
    ax.axhline(1 - ALPHA, color="0.1", ls="--", lw=1.0)
    ax.set_xlabel("round $t$")
    ax.set_ylabel(f"rolling coverage (W={W})")
    ax.set_ylim(1 - ALPHA - 0.12, 1 - ALPHA + 0.12)
    ax.set_title("All methods track the nominal level under drift")
    ax.legend(ncol=3, loc="lower right")
    savefig(fig, "fig_running_coverage")


# --------------------------------------------------------------------------- #
def fig_pareto():
    scores, scale = gen_smooth_drift(20000, base=3.0, amp=3.0, n_cycles=6.0, seed=303)
    deltas = np.array([0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0])
    dchg, dww, dwidth = [], [], []
    for d in deltas:
        r = run_db_aci(scores, ALPHA, ETA, d)
        m = metrics(r, ALPHA, scale=scale)
        dchg.append(m["n_changes"]); dww.append(m["worst_window_miscov"])
        dwidth.append(m["mean_width"])
    base = {meth: metrics(run_all(scores, ALPHA, ETA, DELTA_MAIN)[meth], ALPHA, scale=scale)
            for meth in ["ACI", "PID", "DtACI", "SF-OGD"]}

    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.1))
    ax = axes[0]
    ax.plot(dchg, dww, "-*", color=METHOD_STYLE["DB-ACI"]["color"], lw=2.0, ms=11,
            label="DB-ACI (sweep $\\delta$)", zorder=6)
    for meth in ["ACI", "PID", "DtACI", "SF-OGD"]:
        ax.scatter(base[meth]["n_changes"], base[meth]["worst_window_miscov"],
                   color=style(meth)["color"], marker=style(meth)["marker"], s=55,
                   label=style(meth)["label"], zorder=5)
    ax.set_xscale("log"); ax.set_xlabel("# interval changes")
    ax.set_ylabel("worst-window coverage error")
    ax.set_title("(a) coverage stability frontier")
    ax = axes[1]
    ax.plot(dchg, dwidth, "-*", color=METHOD_STYLE["DB-ACI"]["color"], lw=2.0, ms=11,
            zorder=6)
    for meth in ["ACI", "PID", "DtACI", "SF-OGD"]:
        ax.scatter(base[meth]["n_changes"], base[meth]["mean_width"],
                   color=style(meth)["color"], marker=style(meth)["marker"], s=55,
                   zorder=5)
    ax.set_xscale("log"); ax.set_xlabel("# interval changes")
    ax.set_ylabel("mean interval width")
    ax.set_title("(b) width stability frontier")
    axes[0].legend(loc="upper right", fontsize=7.5)
    fig.suptitle("Deadband-ACI traces a Pareto frontier; baselines are stuck at $\\sim T$ changes",
                 fontsize=10)
    savefig(fig, "fig_pareto")
    return deltas, dchg, dww


# --------------------------------------------------------------------------- #
def fig_tradeoff():
    """T4: on a continuous (triangle) ramp with known path length V, DB-ACI's threshold
    tracking error stays ABOVE the fundamental lower bound V/(2(N+1)) and approaches it
    within a small constant factor (order-optimal). The product is NOT delta-invariant."""
    T = 40000
    burn = 2000
    scores, scale = gen_triangle_ramp(T, lo=2.0, hi=12.0, n_cycles=3, seed=404)
    qs = qstar(scale, ALPHA)
    V = path_length(scale, ALPHA)
    deltas = np.array([0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0])
    chg, terr = [], []
    for d in deltas:
        r = run_db_aci(scores, ALPHA, ETA, d)
        terr.append(float(np.max(np.abs(r.q[burn:] - qs[burn:]))))
        chg.append(r.n_changes)
    chg = np.array(chg, float); terr = np.array(terr, float)
    # baselines (sup tracking error vs their #changes)
    base = {}
    for meth, run in run_all(scores, ALPHA, ETA, DELTA_MAIN).items():
        if meth == "DB-ACI":
            continue
        base[meth] = (run.n_changes, float(np.max(np.abs(run.q[burn:] - qs[burn:]))))
    Ngrid = np.logspace(np.log10(chg.min() * 0.8), np.log10(2.2e4), 100)
    lb = V / (2 * (Ngrid + 1))

    fig, ax = plt.subplots(figsize=(5.4, 3.6))
    ax.fill_between(Ngrid, 1e-3, lb, color="0.88", zorder=0)
    ax.loglog(Ngrid, lb, "k--", lw=1.3, label="lower bound $V/2(N{+}1)$ (T4)")
    ax.text(1.3e2, V / (2 * 1.3e2) * 1.6, "unattainable", color="0.45", fontsize=8.5)
    ax.loglog(chg, terr, "-*", color=METHOD_STYLE["DB-ACI"]["color"], lw=2.2, ms=13,
              label="DB-ACI (sweep $\\delta$)", zorder=6)
    for meth, (n, e) in base.items():
        ax.scatter(n, e, color=style(meth)["color"], marker=style(meth)["marker"], s=55,
                   label=style(meth)["label"], zorder=5)
    ax.set_xlabel("# interval changes $N$")
    ax.set_ylabel("max tracking error $\\sup_t|q_t-q^\\ast_t|$")
    ax.set_title(f"Coverage–stability tradeoff under drift ($V$={V:.0f})\n"
                 "no method enters the unattainable region")
    ax.legend(loc="lower left", fontsize=7.8)
    savefig(fig, "fig_tradeoff")
    return V, list(zip([float(x) for x in deltas], [int(c) for c in chg],
                       [float(e) for e in terr]))


def fig_chatter():
    """T3: on a stationary stream, the per-round change rate decays as a power law ~1/kappa
    in the deadband (delta = kappa * sigma_eta) -- not super-polynomially."""
    alpha, eta, scale = 0.10, 0.05, 3.0
    f_qstar = alpha / scale
    sigma_eta = np.sqrt(eta * alpha * (1 - alpha) / (2 * f_qstar))
    qs = scale * (-np.log(alpha))
    scores, _ = gen_stationary(1_000_000, scale=scale, seed=909)
    # verify the stationary-variance formula (Prop. 1): Var(g) vs eta*a(1-a)/(2 f(q*))
    g_int = run_aci(scores, alpha, eta, q_init=qs).g[200000:]
    var_emp = float(np.var(g_int)); var_formula = float(sigma_eta ** 2)
    var_rel_err = abs(var_emp - var_formula) / var_formula
    print(f"=== T3 variance check ===\nVar(g) emp={var_emp:.5f} formula={var_formula:.5f} "
          f"rel.err={var_rel_err:.3%}")
    kappas = np.array([1, 1.5, 2, 3, 4, 6, 8, 12, 16, 24])
    rates = []
    for k in kappas:
        r = run_db_aci(scores, alpha, eta, k * sigma_eta, q_init=qs)
        rates.append(r.n_changes / len(scores))
    rates = np.array(rates)
    slope = np.polyfit(np.log(kappas), np.log(rates), 1)[0]
    fig, ax = plt.subplots(figsize=(4.3, 3.3))
    ax.loglog(kappas, rates, "-*", color=METHOD_STYLE["DB-ACI"]["color"], lw=2.0, ms=11,
              label=f"DB-ACI (slope={slope:.2f})")
    ref = rates[0] * (kappas / kappas[0]) ** (-1.0)
    ax.loglog(kappas, ref, "k--", lw=1.0, label="$\\propto 1/\\kappa$ reference")
    ax.set_xlabel("deadband $\\kappa=\\delta/\\sigma_\\eta$")
    ax.set_ylabel("change rate (per round)")
    ax.set_title("Stationary chatter: power-law\nsuppression (not exponential)")
    ax.legend(loc="lower left")
    savefig(fig, "fig_chatter")
    print(f"\n=== T3 chatter (stationary) ===\nchange-rate log-log slope in kappa = {slope:.2f}"
          f"  (power law ~1/kappa; NOT exp(-kappa^2/2))")
    return dict(slope=float(slope), var_emp=var_emp, var_formula=var_formula,
                var_rel_err=var_rel_err)


# --------------------------------------------------------------------------- #
def fig_verification():
    """V1, V2: across a grid of settings, realized coverage gap and #changes never
    exceed the Theorem 1 / Theorem 2 bounds."""
    setup = []
    streams = {
        "stationary": lambda sd: gen_stationary(5000, 3.0, seed=sd),
        "drift": lambda sd: gen_smooth_drift(5000, 3.0, 3.0, 6.0, seed=sd),
        "changepoint": lambda sd: gen_changepoint(5000, (2., 8., 3., 10.), seed=sd),
        "lowerbound": lambda sd: gen_lower_bound_family(5000, 6, 2., 9., seed=sd),
    }
    gaps, gap_bounds, nchg, chg_bounds = [], [], [], []
    worst_gap_ratio = worst_chg_ratio = 0.0
    for sk, gen in streams.items():
        for sd in range(4):
            scores, scale = gen(sd)
            B = float(scores.max())
            T = len(scores)
            for alpha in (0.05, 0.1, 0.2):
                c = max(alpha, 1 - alpha)
                for eta in (0.1, 0.3, 0.8):
                    for delta in (0.25, 1.0, 4.0):
                        r = run_db_aci(scores, alpha, eta, delta)
                        gap = abs(r.miscoverage - alpha)
                        gb = (B + 2 * delta + 2 * eta * c) / (eta * T)
                        cb = min(1 + eta * c * T / delta, 1e18)
                        gaps.append(gap); gap_bounds.append(gb)
                        nchg.append(r.n_changes); chg_bounds.append(cb)
                        worst_gap_ratio = max(worst_gap_ratio, gap / gb)
                        worst_chg_ratio = max(worst_chg_ratio, r.n_changes / cb)
    gaps = np.array(gaps); gap_bounds = np.array(gap_bounds)
    nchg = np.array(nchg); chg_bounds = np.array(chg_bounds)
    assert worst_gap_ratio <= 1.0 + 1e-9, f"T1 VIOLATED ratio={worst_gap_ratio}"
    assert worst_chg_ratio <= 1.0 + 1e-9, f"T2 VIOLATED ratio={worst_chg_ratio}"
    print("\n=== Deterministic-bound verification (over %d configs) ===" % len(gaps))
    print(f"V1 (coverage):  max realized_gap / bound = {worst_gap_ratio:.3f}  (<=1) PASS")
    print(f"V2 (#changes):  max realized_changes / bound = {worst_chg_ratio:.3f}  (<=1) PASS")

    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.2))
    ax = axes[0]
    lim = max(gap_bounds.max(), gaps.max()) * 1.05
    ax.scatter(gap_bounds, gaps, s=10, alpha=0.5, color="#4C72B0")
    ax.plot([0, lim], [0, lim], "k--", lw=1.0, label="$y=x$ (bound)")
    ax.set_xlabel("Theorem 1 bound $(B+2\\delta+2\\eta c_\\alpha)/(\\eta T)$")
    ax.set_ylabel("realized coverage gap")
    ax.set_title("(a) coverage gap $\\leq$ bound")
    ax.legend(loc="upper left")
    ax = axes[1]
    ax.scatter(chg_bounds, nchg, s=10, alpha=0.5, color="#C44E52")
    lim2 = chg_bounds.max() * 1.05
    ax.plot([0, lim2], [0, lim2], "k--", lw=1.0, label="$y=x$ (bound)")
    ax.set_xlabel("Theorem 2 bound $1+\\eta c_\\alpha T/\\delta$")
    ax.set_ylabel("realized # changes")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_title("(b) # changes $\\leq$ bound")
    ax.legend(loc="upper left")
    fig.suptitle("Deterministic guarantees hold across all tested sequences", fontsize=10)
    savefig(fig, "fig_verification")
    return worst_gap_ratio, worst_chg_ratio


def main():
    setup_style()
    rows = metrics_table()
    fig_trajectories()
    fig_running_coverage()
    deltas, dchg, dww = fig_pareto()
    V, tradeoff = fig_tradeoff()
    chatter = fig_chatter()
    wg, wc = fig_verification()
    summary = dict(alpha=ALPHA, eta=ETA, delta_main=DELTA_MAIN,
                   verification=dict(worst_gap_ratio=wg, worst_chg_ratio=wc),
                   tradeoff_V=V, chatter_loglog_slope=chatter["slope"],
                   variance_check=dict(emp=chatter["var_emp"], formula=chatter["var_formula"],
                                       rel_err=chatter["var_rel_err"]))
    with open("results/tables/synthetic_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print("\nFigures written to results/figures/. Summary -> results/tables/synthetic_summary.json")


if __name__ == "__main__":
    main()
