# An AI agent ran an entire research project — live

This repository is a **live demonstration**, prepared for the **Statistical Society of Canada
2026** annual meeting, of an AI agent (Claude, in [Claude Code](https://claude.com/claude-code))
carrying out a complete methodological research project **autonomously, end to end** — and,
crucially, **catching and correcting its own mistakes along the way**.

From a single prompt:

> *"Come up with a publishable research question from the conformal-prediction literature,
> gather the relevant arXiv literature, simulate or obtain data, implement and test the methods,
> produce figures, and write a draft paper suitable for a statistics journal. Verify your own
> results before reporting."*

the agent produced the paper, code, theory, experiments, and figures in this repo — and the
**complete transcript of how it did so** is included in [`transcripts/`](transcripts/).

---

## What it actually did (and where the demo gets interesting)

1. **Chose a research question** by surveying the arXiv frontier of *online/adaptive conformal
   prediction for time series* with a fan-out of 13 sub-agents, then **adversarially checking
   novelty**. It verified **every cited arXiv ID against the live arXiv** — and discarded one
   paper a sub-agent had mis-described. Finding the area saturated, it landed on a genuinely
   open gap: **the temporal *stability* (churn) of online conformal intervals.**

2. **Developed the method + theory.** *Deadband-ACI (DB-ACI)*: keep an internal ACI integrator
   but only *emit* a new interval once it drifts past a deadband `δ`. Four results: exact
   coverage preservation (T1), a deterministic stability bound (T2), a stationary chatter rate
   (T3), and a coverage–stability **lower bound** (T4).

3. **Verified the theory adversarially** — 6 sub-agents tried to *refute* each theorem. This
   **caught two over-claims**: T3's chatter suppression is a *power law* `~1/κ`, **not**
   exponential; and T4 is a **lower bound only**, not a clean `Θ(V)` product. The agent
   corrected both before writing them up.

4. **Implemented and tested everything from scratch** (NumPy): DB-ACI + four baselines, with a
   **956-case test suite** encoding the deterministic theorems on stationary / drift /
   change-point / adversarial streams. Ran controlled simulations (with exact ground truth) and
   a real electricity-load series, and **independently re-derived the headline numbers**.

5. **Wrote and reviewed the paper.** A 5-sub-agent review of the draft **caught residual prose
   over-claims** (a leftover "within a constant factor of the frontier", a cross-method TV claim
   the theorem doesn't support, a magnitude that actually *understated* the result). All fixed;
   the final draft states only what survived verification.

The headline scientific result:

> On real hourly electricity load, **DB-ACI matches ACI's coverage (0.898), interval width
> (14.6) and local coverage (0.150) while changing the interval 211 times instead of 17,395 —
> ≈ 82× fewer (once every ~3 days instead of every hour).** A lower bound shows stability and
> adaptivity are in fundamental tension.

**The point of the demo is not just the paper — it is the verifiable, self-correcting
*process*.** The errors above were caught *by the agent's own verification steps*, and the
full evidence is in the transcripts.

---

## Navigating this repository

```
README.md                     ← you are here (the demo story + navigation)
paper/
  main.pdf                     ← the finished 12-page draft paper
  main.tex, refs.bib           ← LaTeX source and (verified) bibliography
docs/
  specs/2026-05-31-stable-online-cp-design.md   ← the approved research design / spec
  theory.md                    ← full proofs (with the corrected, honestly-scoped claims)
src/
  methods.py                   ← DB-ACI + ACI, Conformal-PID, DtACI, SF-OGD (from scratch)
  streams.py                   ← synthetic score streams with known true quantiles
  experiments.py               ← metrics + runner ;  plotting.py — figure style
tests/                         ← 956 tests (the deterministic guarantees, as executable checks)
scripts/
  run_synthetic.py             ← simulations, verification panel, Pareto/tradeoff/chatter figs
  run_real.py                  ← electricity-load experiment + the hero figure
  reproduce.sh                 ← one command: tests → experiments → figures → paper PDF
results/
  figures/*.pdf,*.png          ← all 8 figures
  tables/*.csv,*.json          ← all reported numbers
  data/ETTh1.csv               ← the real dataset (hourly electricity transformer load)
transcripts/                   ← THE COMPLETE RECORD OF THE RUN (see transcripts/README.md)
  main-session.jsonl           ←   the agent's full conversation
  workflows/                   ←   the 3 sub-agent workflows (lit-scan, theory-verify, review)
```

**Suggested reading order for a visitor:**
1. This README, then `paper/main.pdf` (the result).
2. `transcripts/README.md` → skim `transcripts/main-session.jsonl` to watch the process.
3. The `transcripts/workflows/` folders to see the multi-agent verification that caught the
   errors.
4. `docs/theory.md` and `src/` for the math and the from-scratch implementation.

## Reproduce it yourself

```bash
pip install -r requirements.txt        # numpy, pandas, matplotlib, pytest
bash scripts/reproduce.sh              # 956 tests → experiments → 8 figures → paper/main.pdf
```
Everything is deterministic (fixed seeds). A TeX installation is needed to compile the PDF; the
real dataset is fetched automatically if absent.

## Honest scope (as stated in the paper, §7)

Theorems 1–2 and the Theorem 4 *lower* bound are rigorous and distribution-free. Proposition 3
(stationary chatter) and DB-ACI's empirical near-baseline accuracy rest on a stationarity /
margin condition and are confirmed numerically — the paper is explicit that DB-ACI does **not**
approach the lower bound (its accuracy is floored by the base tracker's lag, like every
per-round method's). Coverage is marginal/long-run, as in ACI; the deadband trades a little
local responsiveness for large stability gains.

---

*This repository — its research question, theory, code, experiments, figures, paper, and this
README — was produced autonomously by an AI agent as a methodological demonstration. The
transcripts are the unedited record (personal emails redacted). All numerical results are
reproducible from the code; all cited references were verified against arXiv.*
