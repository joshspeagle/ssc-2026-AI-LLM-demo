# Design Spec — Stable Online Conformal Prediction

**Date:** 2026-05-31
**Status:** Approved (user, 2026-05-31)
**Working title:** *How Often Must a Conformal Interval Change? Coverage-Preserving Stable Online Conformal Prediction*

---

## 1. Motivation and gap

Online/adaptive conformal prediction (ACI; Gibbs & Candès 2021) and its descendants
(Conformal PID; DtACI/FACI; SAOCP; decaying step sizes; parameter-free UP-OCP) all
update the prediction-interval radius `q_t` by a step of size `±η` **every round**. As a
consequence:

- On a **stationary** stream the radius performs a mean-reverting random walk and the
  emitted interval width **jitters indefinitely** (fluctuation amplitude `~η`), even though
  nothing in the data is changing.
- To **adapt** to genuine drift one needs a **large** `η`, which makes the stationary jitter
  *worse*. This is the well-known ACI learning-rate tension.

In deployment, **every change of the prediction interval has a cost**: alarm fatigue in
monitoring, churn in risk limits / capital allocation, re-planning in control, and loss of
user trust when bands flicker. Despite this, **no conformal-prediction paper treats the
"churn" / temporal instability of the interval as a controlled quantity with a guarantee.**
The phenomenon is folklore; the *formalization + a method with a coverage-preserving
stability guarantee + a matching lower bound* is the open contribution.

This sits squarely in the user-selected subarea (**online/adaptive CP for time series**)
and delivers the requested shape (**new method + finite-sample guarantee + simulation +
one real dataset**).

## 2. Setting and notation

Rounds `t = 1..T`. A black-box predictor yields a nonconformity score function; at round `t`
we hold a threshold (radius) `q_t` and emit
`C_t = { y : s(x_t, y) ≤ q_t }`. For regression with point predictor `μ̂` and score
`s = |y − μ̂(x)|`, `C_t = [μ̂(x_t) − q_t, μ̂(x_t) + q_t]`, width `2 q_t`.
After observing `y_t` we get the score `S_t = s(x_t, y_t)` and the miscoverage indicator
`err_t = 1{ S_t > q_t } = 1{ y_t ∉ C_t }`. Scores are assumed to lie in a known/observed
range `[0, B]` (used only for clipping; no distributional assumption). Target miscoverage `α`,
`c_α := max(α, 1−α)`.

**Baseline (ACI / proportional quantile tracker):**
`q_{t+1} = clip_{[0,B]}( q_t + η (err_t − α) )`.
Standard deterministic guarantee: `|(1/T)Σ err_t − α| ≤ B/(ηT)`.
Its instability: `|q_{t+1} − q_t| = η|err_t − α| > 0` for **every** `t`, so it changes the
interval `T` times with total variation `TV(q^{ACI}) = η Σ |err_t − α|`.

## 3. Proposed method — Deadband-ACI (DB-ACI)

Maintain an internal **ideal iterate** `g_t` (the ACI integrator) and a lazily-emitted
threshold `q_t`:

```
g_1 = q_1 = q_init
for t = 1..T:
    emit q_t;  observe S_t;  err_t = 1{S_t > q_t}
    g_{t+1} = clip_{[0,B]}( g_t + η (err_t − α) )          # integrator keeps the books
    if |g_{t+1} − q_t| ≥ δ:  q_{t+1} = g_{t+1}             # snap to ideal
    else:                    q_{t+1} = q_t                 # hold (deadband)
```

`δ ≥ 0` is the deadband half-width (the single new knob; `δ = 0` recovers ACI). The method
composes with any base tracker (a **DB-PID** variant wraps the Conformal-PID threshold).
~20 lines of numpy.

**Key invariant:** `|g_t − q_t| < δ` at all times (holds by construction). This is what makes
coverage survive the deadband.

## 4. Theorems (targets; load-bearing ones pre-verified algebraically)

**T1 — Coverage (deterministic, distribution-free, arbitrary/adversarial sequences).**
`|(1/T) Σ_{t≤T} err_t − α| ≤ B/(ηT)`, *identical to ACI*, for every `δ ≥ 0`.
*Why true:* `err_t` uses the emitted `q_t`, but the **integrator** `g` accumulates it, so the
telescoping identity `g_{T+1} − g_1 = η Σ (err_t − α)` is untouched by the deadband; clipping
keeps `g ∈ [0,B]`. (Also holds anytime: same bound with `T → any t`.)

**T2 — Stability (deterministic).** For every sequence:
- `#changes := #{t : q_{t+1} ≠ q_t} ≤ c_α · η T / δ`  (vs `T` for ACI);
- `TV(q) ≤ TV(q^{ACI}) = η Σ|err_t − α|` (never worse), with each jump in `[δ, δ + c_α η)`.
*Why true:* `|g_{t+1}−g_t| ≤ c_α η`, so consecutive snaps are `≥ δ/(c_α η)` rounds apart; snap
values are a subsequence of `g`’s path so their absolute increments sum to `≤ TV(g)`.

**T3 — No-chatter under local stationarity (stochastic).** If scores are (locally) i.i.d./
mixing with a density bounded below near the `(1−α)`-quantile, `g` is a constant-step
stochastic-approximation recursion with stationary fluctuation scale `σ_η = Θ(√η)`. Choosing
`δ = κ σ_η` gives expected changes over a stationary stretch of length `L`:
`E[#changes] = O( η L · exp(−c κ²) )`, i.e. `o(L)` — formalizing "no jitter when nothing
drifts." Stated under explicit assumptions; verified numerically. *(May be demoted to an
empirical observation if the proof proves delicate — but T1+T2+T4 already constitute a
complete contribution.)*

**T4 — Lower bound / tradeoff (the characterization).** Under a margin condition (score
density `≥ f_min` near the operating quantile), **any** online predictor whose emitted
threshold changes at most `N` times incurs worst-case **local** (windowed) coverage error
`≥ Ω( f_min · V / N )` on some window, when the per-step coverage-optimal threshold drifts
with path length `V = Σ|q*_t − q*_{t−1}|`. DB-ACI achieves `N ≈ V/δ` changes with local error
`O(f_max δ)`, **matching the bound up to constants** ⇒ Pareto-optimal coverage–stability
frontier. *Proof idea:* pigeonhole (some piece carries `≥ V/N` of the drift) + margin
translates threshold error into miscoverage. (Consistent with the thesis: drift bites
**local**/efficiency behaviour, while **long-run-average** coverage telescopes for free, T1.)

## 5. Methods implemented (all from scratch, numpy)

DB-ACI (ours), DB-PID (ours, optional), ACI (Gibbs–Candès 2021), Conformal-PID
(Angelopoulos et al. 2023), DtACI (Gibbs–Candès 2022), SAOCP (Bhatnagar et al. 2023).
Shared online harness; identical score streams across methods.

## 6. Experiments

**Synthetic (exact ground truth → exact verification):**
1. *Stationary* (i.i.d. Gaussian/exponential scores): coverage parity with ACI; ACI changes
   every step while DB-ACI locks; bound checks.
2. *Smooth drift* (random-walk mean/scale): tracking with few changes.
3. *Change-points* (abrupt shifts): DB-ACI snaps at breaks, stable between.
4. *Adversarial* (the T4 lower-bound construction): no method beats `Ω(V/N)`; DB-ACI matches.
5. *Pareto sweep*: vary `δ` → coverage/width/#changes/width-TV frontier vs theoretical
   envelope `c_α ηT/δ`.

**Real data:** EnbPI/SPCI **electricity-load** series (continuous regression target, drift +
heteroscedasticity; standard in CP-for-time-series). Simple online base forecaster (e.g.
seasonal/last-value or online ridge); residual scores; run all methods online.
Report: marginal coverage, mean width, **#changes**, **width-TV**, worst-window (local)
coverage. Hero figure: jittery ACI band vs stable DB-ACI step-band at equal coverage.

## 7. Self-verification plan (the "verify before reporting" mandate)

- **V1** Deterministic coverage bound `B/(ηT)` never violated across all seeds/`δ`/`η`.
- **V2** `#changes ≤ c_α ηT/δ` never violated; `TV(q_DB) ≤ TV(q_ACI)` always.
- **V3** DB-ACI marginal coverage ≈ ACI marginal coverage at matched `η` (within MC error):
  "stability is (asymptotically) free in marginal coverage."
- **V4** Pareto frontier scaling matches theory (`#changes ∝ 1/δ`; local error `∝ δ`).
- **V5** Independent re-implementation of every reported statistic (coverage, #changes, TV)
  by a second code path / agents; reconcile to the bit.
- **V6** Each theorem adversarially proof-checked (independent agents seek counterexamples
  and numerical violations) before it enters the paper.

## 8. Figures (target ~6)

F1 hero (real series: ACI vs DB-ACI bands, equal coverage) · F2 coverage–stability Pareto
frontier + theory envelope · F3 running coverage (all hug `1−α`) · F4 threshold trajectories
under drift/change-points · F5 deterministic-bound verification panel (realized vs envelope)
· F6 real-data summary table + band excerpt.

## 9. Positioning (verified-real references)

Build on / differentiate from: ACI (2106.00170), Conformal PID (2307.16895), DtACI/FACI
(2208.08401), SAOCP (2302.07869), decaying step sizes (2402.01139), UP-OCP (2602.03168),
ACI-by-betting (2412.19318), no-regret↔OCP (2502.10947), efficiency (2507.02496),
training-conditional regret under drift (2602.16537), SPCI (2212.03463), EnbPI (2010.09107),
NexCP (2202.13415), CoCP (2603.01719), TCP (2507.05470). Explicitly distinguish from
*Stable Conformal Prediction Sets* (2112.10224 — algorithmic/model stability, different
notion) and connect to *Online Learning with Switching Costs* (1302.4387 — the OL root).

## 10. Deliverables

Compiled PDF draft (statistics-journal style), reproducible `src/` + `tests/`, figures in
`results/figures/`, tables in `results/tables/`, this spec. Target venue style: generic
methods-and-theory statistics journal (e.g. EJS/JASA T&M flavour).

## 11. Risks & mitigations

- *T3/T4 proof delicacy* → T1+T2 are bulletproof and self-sufficient; T4 has a clean
  pigeonhole+margin proof; T3 can be demoted to empirical. No single proof is load-bearing
  for the paper's validity.
- *"Phenomenon is folklore"* → contribution is the formal controlled quantity + guarantee +
  lower bound + Pareto-optimality, not the observation. Position accordingly.
- *Real-data access* → fallback chain: EnbPI CSV → UCI electricity load → synthetic-only with
  a clearly-labelled semi-real surrogate.
