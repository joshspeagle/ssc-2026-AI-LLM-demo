"""Shared, publication-quality plotting style and helpers."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FIGDIR = "results/figures"

# Per-method visual identity. DB-ACI (ours) is highlighted.
METHOD_STYLE = {
    "ACI":    dict(color="#4C72B0", marker="o", ls="-",  lw=1.4, label="ACI"),
    "PID":    dict(color="#55A868", marker="s", ls="-",  lw=1.4, label="Conformal PID"),
    "DtACI":  dict(color="#8172B3", marker="^", ls="-",  lw=1.4, label="DtACI"),
    "SF-OGD": dict(color="#C44E52", marker="D", ls="-",  lw=1.4, label="SF-OGD"),
    "DB-ACI": dict(color="#D1361C", marker="*", ls="-",  lw=2.4, label="DB-ACI (ours)"),
}


def setup_style():
    plt.rcParams.update({
        "figure.dpi": 130,
        "savefig.dpi": 200,
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "legend.fontsize": 8.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linewidth": 0.6,
        "lines.solid_capstyle": "round",
        "legend.frameon": False,
        "figure.constrained_layout.use": True,
    })


def style(method):
    return METHOD_STYLE.get(method, dict(color="0.4", marker="o", ls="-", lw=1.2,
                                         label=method))


def savefig(fig, name):
    """Write both PDF (for LaTeX) and PNG (for quick view)."""
    for ext in ("pdf", "png"):
        fig.savefig(f"{FIGDIR}/{name}.{ext}", bbox_inches="tight")
    plt.close(fig)
