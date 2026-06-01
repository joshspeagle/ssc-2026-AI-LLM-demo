"""Real-data experiment: online conformal intervals for hourly electricity load.

Data: ETT (Electricity Transformer) hourly series, target = HUFL ("high useful load").
Base forecaster: seasonal-naive (24h). Nonconformity score s_t = |y_t - yhat_t|.
All online-CP methods calibrate the radius q_t online; interval = yhat_t +/- q_t.

Outputs:
  results/tables/real_metrics.csv     coverage / width / #changes / width-TV / local cov
  figures/fig_hero.{pdf,png}          F1: ACI (jittery) vs DB-ACI (stable) bands, equal coverage
  figures/fig_real_coverage.{pdf,png} rolling coverage on the real stream
"""
import csv
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.experiments import run_all, metrics
from src.plotting import setup_style, style, savefig, METHOD_STYLE
import matplotlib.pyplot as plt

ALPHA = 0.1
ETA = 0.3
DELTA = 1.5
SEASON = 24
ORDER = ["ACI", "PID", "DtACI", "SF-OGD", "DB-ACI"]


def load_scores(target="HUFL"):
    df = pd.read_csv("results/data/ETTh1.csv")
    y = df[target].to_numpy(float)
    yhat = np.empty_like(y)
    yhat[:SEASON] = y[:SEASON]
    yhat[SEASON:] = y[:-SEASON]               # seasonal-naive (24h), uses only the past
    scores = np.abs(y - yhat)
    # drop the warm-up period with no seasonal lag available
    return y[SEASON:], yhat[SEASON:], scores[SEASON:]


def metrics_table(scores):
    runs = run_all(scores, ALPHA, ETA, DELTA)
    rows = []
    for meth in ORDER:
        m = metrics(runs[meth], ALPHA, window=24 * 7)   # weekly local-coverage window
        m["changes_per_day"] = runs[meth].n_changes / len(scores) * 24.0
        rows.append(m)
    keys = ["method", "coverage", "coverage_gap", "mean_width", "n_changes",
            "changes_per_day", "width_tv", "worst_window_miscov"]
    with open("results/tables/real_metrics.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print("\n=== Electricity-load (ETT/HUFL) online CP "
          f"(alpha={ALPHA}, eta={ETA}, DB-ACI delta={DELTA}) ===")
    print(f"{'method':8s} {'cov':>6s} {'width':>7s} {'changes':>8s} {'chg/day':>8s} "
          f"{'wTV':>9s} {'wwErr':>7s}")
    for r in rows:
        print(f"{r['method']:8s} {r['coverage']:6.3f} {r['mean_width']:7.2f} "
              f"{r['n_changes']:8d} {r['changes_per_day']:8.2f} {r['width_tv']:9.1f} "
              f"{r['worst_window_miscov']:7.4f}")
    return runs, rows


def fig_hero(y, yhat, scores, runs, t0=4300, w=480):
    sl = slice(t0, t0 + w)
    t = np.arange(t0, t0 + w)
    ra, rb = runs["ACI"], runs["DB-ACI"]
    # window-local coverage for annotation
    cova = 1 - ra.err[sl].mean()
    covb = 1 - rb.err[sl].mean()
    nca = int(np.count_nonzero(np.diff(ra.q[sl]) != 0))
    ncb = int(np.count_nonzero(np.diff(rb.q[sl]) != 0))
    fig, axes = plt.subplots(2, 1, figsize=(7.4, 4.4), sharex=True, sharey=True)
    for ax, run, name, cov, nc in [
        (axes[0], ra, "ACI", cova, nca), (axes[1], rb, "DB-ACI", covb, ncb)]:
        lo, hi = yhat[sl] - run.q[sl], yhat[sl] + run.q[sl]
        col = style(name)["color"]
        ax.fill_between(t, lo, hi, color=col, alpha=0.22, lw=0,
                        label=f"{style(name)['label']} band")
        ax.plot(t, lo, color=col, lw=1.0, alpha=0.9)
        ax.plot(t, hi, color=col, lw=1.0, alpha=0.9)
        ax.plot(t, y[sl], color="0.1", lw=0.9, label="load $y_t$")
        miss = t[run.err[sl].astype(bool)]
        ax.scatter(miss, y[sl][run.err[sl].astype(bool)], color="k", s=9, zorder=5,
                   label="miscover")
        ax.set_ylabel("load (HUFL)")
        ax.set_title(f"{style(name)['label']}: coverage {cov:.1%}, "
                     f"{nc} interval changes in this window", fontsize=9.5)
        ax.legend(ncol=4, loc="upper right", fontsize=7.5)
    axes[1].set_xlabel("hour $t$")
    fig.suptitle("Equal coverage, very different stability: ACI churns every hour, "
                 "DB-ACI holds", fontsize=10)
    savefig(fig, "fig_hero")


def fig_real_coverage(runs):
    W = 24 * 14   # two-week rolling window
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    for meth in ORDER:
        rc = runs[meth].rolling_coverage(W)
        ax.plot(np.arange(len(rc)) + W, rc, **{**style(meth), "marker": None,
                "alpha": 0.95 if meth == "DB-ACI" else 0.6})
    ax.axhline(1 - ALPHA, color="0.1", ls="--", lw=1.0)
    ax.set_xlabel("hour $t$")
    ax.set_ylabel(f"rolling coverage ({W}h)")
    ax.set_ylim(0.7, 1.0)
    ax.set_title("Electricity load: all methods hold ~nominal coverage")
    ax.legend(ncol=3, loc="lower right")
    savefig(fig, "fig_real_coverage")


def main():
    setup_style()
    y, yhat, scores = load_scores("HUFL")
    print(f"loaded {len(scores)} hourly points; score median={np.median(scores):.2f} "
          f"q90={np.quantile(scores, 0.9):.2f}")
    runs, rows = metrics_table(scores)
    fig_hero(y, yhat, scores, runs)
    fig_real_coverage(runs)
    with open("results/tables/real_summary.json", "w") as f:
        json.dump({r["method"]: r for r in rows}, f, indent=2)
    print("\nFigures -> results/figures/fig_hero, fig_real_coverage")


if __name__ == "__main__":
    main()
