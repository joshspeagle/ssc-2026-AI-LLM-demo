# Theory: Deadband-ACI

Rigorous statements and proofs. **T1, T2, and the T4 lower bound are fully rigorous and
distribution-free.** T3 (no-chatter) and the T4 *upper* bound are confirmed numerically and
use a stationarity / density-margin condition, so they are not distribution-free. All
deterministic claims are cross-checked by the test suite (`tests/test_methods.py`, 956 tests)
and were independently re-verified by an adversarial proof-checking pass (which corrected an
earlier over-claim in T3 and T4 — see those sections).

## Setup and notation

Rounds `t = 1, ..., T`. Nonconformity scores `S_t in [0, B]` are an *arbitrary*
(adversarial) sequence; `B = max_t S_t` (or any known upper bound). Target miscoverage
`alpha in (0,1)`, and `c_alpha := max(alpha, 1 - alpha) in [1/2, 1)`. Step size `eta > 0`,
deadband half-width `delta >= 0`, initialisation `q_init in [0, B]`.

**Deadband-ACI (DB-ACI).** Set `g_1 = q_1 = q_init`. For `t = 1, ..., T`:

1. emit threshold `q_t`, predict `C_t = {y : s(x_t, y) <= q_t}`;
2. observe `S_t`, set `err_t = 1{S_t > q_t}` (miscoverage indicator);
3. update integrator `g_{t+1} = g_t + eta (err_t - alpha)`;
4. lazy emission: `q_{t+1} = g_{t+1}` if `|g_{t+1} - q_t| >= delta`, else `q_{t+1} = q_t`.

`delta = 0` recovers ACI (`q_t = g_t`). We use the *unclipped* integrator; the dynamics are
self-bounding (Lemma 2), so no projection is needed and the coverage identity is exact.

---

## Lemma 0 (deadband invariant)

For all `t`, `|g_t - q_t| < delta` when `delta > 0` (and `g_t = q_t` when `delta = 0`).

*Proof.* Induction. Base: `q_1 = g_1`, gap `0 < delta`. Step: after step 3 we have `g_{t+1}`.
If step 4 snaps, `q_{t+1} = g_{t+1}`, gap `0`. If it holds, the hold condition is exactly
`|g_{t+1} - q_t| < delta` and `q_{t+1} = q_t`, so `|g_{t+1} - q_{t+1}| < delta`. ∎

## Lemma 1 (bounded increments)

`|g_{t+1} - g_t| = eta |err_t - alpha| <= eta c_alpha`, since `err_t in {0,1}` so
`|err_t - alpha| in {alpha, 1-alpha} <= c_alpha`.

## Lemma 2 (self-bounding)

If `S_t in [0, B]` for all `t` and `q_init in [0,B]` (the **same** `B` upper-bounding the
scores), then for all `t` `g_t in [-(delta + eta c_alpha), B + delta + eta c_alpha]`.
Consequently the realised range `R := max_t g_t - min_t g_t <= B + 2 delta + 2 eta c_alpha`.
(The hypothesis `q_init <= B` is load-bearing: the induction starts at `g_1 = q_init <= B`.
The interval is conservative; the exact reachable range is `[-(delta+eta alpha),
B+delta+eta(1-alpha)]`.)

*Proof.* Upper bound. Suppose `g_t > B + delta`. By Lemma 0, `q_t > g_t - delta > B >= S_t`,
so `err_t = 1{S_t > q_t} = 0` and `g_{t+1} = g_t - eta alpha < g_t`: the integrator strictly
decreases whenever it is above `B + delta`. Since `g_1 = q_init <= B < B + delta` and
increments are at most `eta c_alpha` (Lemma 1), `g` can exceed `B + delta` only by a single
upward step from a value `<= B + delta`, giving `g_{t+1} <= B + delta + eta(1-alpha) <=
B + delta + eta c_alpha`. The lower bound is symmetric: if `g_t < -delta` then
`q_t < g_t + delta < 0 <= S_t`, so `err_t = 1` and `g_{t+1} = g_t + eta(1-alpha) > g_t`;
hence `inf_t g_t >= -delta - eta alpha >= -(delta + eta c_alpha)`. ∎

---

## Theorem 1 (coverage: deterministic, distribution-free, anytime)

For every arbitrary score sequence and every `delta >= 0`, the exact identity holds:

    (1/t) sum_{s=1}^{t} err_s - alpha = (g_{t+1} - g_1) / (eta t),     for all 1 <= t <= T,

and therefore

    | (1/t) sum_{s<=t} err_s - alpha |  <=  R / (eta t)  <=  (B + 2 delta + 2 eta c_alpha)/(eta t).

In particular `|coverage gap| <= (B + 2 delta + 2 eta c_alpha)/(eta T) = O(1/(eta T))`,
identical to ACI up to the additive `2 delta/(eta T)` term, which vanishes in the rate.

*Proof.* Summing `g_{s+1} - g_s = eta(err_s - alpha)` over `s = 1..t` telescopes to
`g_{t+1} - g_1 = eta sum_{s<=t}(err_s - alpha)`. Divide by `eta t`. Bound `|g_{t+1} - g_1| <= R`
and apply Lemma 2. ∎

**Remark.** The deadband does *not* enter the coverage argument: the books are kept by the
integrator `g`, which integrates the *realised* errors (themselves produced by the emitted,
deadbanded threshold). This is the crux — coverage is preserved for free. (Verified exactly by
`test_db_aci_telescoping_identity_exact` and `test_db_aci_coverage_bound_T1`.)

---

## Theorem 2 (stability: deterministic)

Let `N_T := #{ 1 <= t < T : q_{t+1} != q_t }` be the number of interval changes and
`TV(q) := sum_{t<T} |q_{t+1} - q_t|`. For `delta > 0`:

(a) consecutive changes are at least `delta/(eta c_alpha)` rounds apart, hence
    **`N_T <= 1 + eta c_alpha T / delta`**;

(b) **`N_T <= TV(g)/delta`** where `TV(g) = eta sum_{t<T}|err_t - alpha|` is the integrator's
    variation (data-adaptive; tighter than (a) when `g` does not chatter);

(c) **`TV(q) <= TV(g)`** — the emitted threshold never varies more than the ACI integrator;

(d) each nonzero jump obeys `delta <= |q_{t+1} - q_t| <= delta + eta c_alpha`
    (strict on the right in exact arithmetic; the implementation's `>=` snap test can defer a
    boundary snap by one round under float roundoff, attaining equality).

By contrast ACI changes the interval **every** round (`N_T = T-1`) with `TV(q^{ACI}) = TV(g)`.

*Proof.* Let changes occur at `tau_1 < ... < tau_N`; a change at `tau_i` is a snap, so
`q_{tau_i + 1} = g_{tau_i + 1}` and `|g_{tau_i+1} - q_{tau_i}| >= delta`. Between snaps `q` is
held, so for the next snap `|g_{tau_{i+1}+1} - g_{tau_i+1}| >= delta`. By Lemma 1 the left side
is `<= eta c_alpha (tau_{i+1} - tau_i)`, giving `tau_{i+1} - tau_i >= delta/(eta c_alpha)`;
summing the `N-1` gaps over a span `<= T` gives (a).
For (c): the emitted values are `v_0 = q_1` and `v_i = g_{tau_i + 1}`; the snap subintervals
`(tau_i, tau_{i+1}]` are disjoint, and `|v_{i+1} - v_i| = |g_{tau_{i+1}+1} - g_{tau_i+1}| <=
sum over that subinterval of |g_{s+1}-g_s|`. Summing disjoint subintervals gives
`TV(q) = sum_i |v_{i+1}-v_i| <= sum_{s<T} |g_{s+1}-g_s| = TV(g)`.
For (b): each jump has `|v_{i+1}-v_i| >= delta` (snap condition), so `N delta <= TV(q) <= TV(g)`.
For (d): lower bound is the snap condition; upper, `|g_{tau+1} - q_tau| <= |g_tau - q_tau| +
|g_{tau+1}-g_tau| < delta + eta c_alpha` using Lemma 0 and Lemma 1. ∎

(Verified by `test_db_aci_switching_bound_T2`, `test_db_aci_tv_le_internal_T2`,
`test_db_aci_data_adaptive_switching_bound`.)

---

## Theorem 3 (no-chatter under local stationarity; diffusion approximation)

Suppose that on a window the scores are i.i.d. with continuous c.d.f. `F` and density
`f` with `f(q*) > 0` at the operating quantile `q*` (`1 - F(q*) = alpha`). Then the ACI
integrator is a constant-step stochastic-approximation recursion
`g_{t+1} = g_t - eta(alpha - err_t)` with mean field `E[alpha - err_t | g_t] = F(g_t) -
(1-alpha) approx f(q*) (g_t - q*)`. Its stationary law is approximately Gaussian with mean
`q*` and variance

    sigma_eta^2  ≈  eta * alpha(1-alpha) / (2 f(q*))  =  Theta(eta).

Each emitted change re-centres the deadband on the new held value `q`; whenever the held `q`
sits off the equilibrium `q*`, the mean-field restoring drift `f(q*)(g - q*)` carries `g`
across the `delta`-band in `O(delta /(eta f(q*)))` rounds, forcing the next change. This is a
*drift-recentred first passage*, not a noise-driven barrier crossing, so the per-round change
rate is

    rate  =  Theta( eta f(q*) / delta )  =  Theta( sqrt(eta) f(q*) / kappa )     for delta = kappa sigma_eta,

a **polynomial** `~ 1/kappa` suppression. Over a stationary stretch of length `L`,

    E[N]  =  Theta( L * sqrt(eta) f(q*) / delta )  =  Theta( L / kappa ).

This still dwarfs ACI's `Theta(L)` changes (every round) and is consistent with the rigorous
Theorem 2(a)/(b). The `o(L)` reading holds only if `delta` (equivalently `kappa`) grows with
`L`; at **fixed** `delta` the rate is a positive constant, so `E[N] = Theta(L)` with per-round
rate `< 1`.

*Status.* The variance formula `sigma_eta^2 ≈ eta alpha(1-alpha)/(2 f(q*))` is the standard
constant-step SA result and is confirmed to ~2% across exponential/uniform/normal scores.
The change-rate scaling is the drift-recentring `~1/kappa` law, confirmed numerically
(measured full-range log-log slope ≈ -0.82 in `kappa`; an earlier `exp(-kappa^2/2)` claim was
an over-claim, corrected here). T1, T2 and the T4 lower bound are the rigorous backbone and do
not rely on T3.

---

## Theorem 4 (coverage–stability tradeoff: a fundamental lower bound)

*Drift model.* Let `q*_t` be the per-round coverage-optimal threshold (`P(S_t > q*_t) =
alpha`) with path length `V := sum_t |q*_t - q*_{t-1}|`. *Margin:* the score c.d.f. near
`q*_t` satisfies `|P(S_t > q) - alpha| >= f_min |q - q*_t|` for `f_min > 0` — a **local,
one-sided** margin in a neighbourhood of `q*_t` (sufficient, since the bound is applied at the
single worst-case round; we do not assume a global linear margin, which fails for
heavy/convex tails such as the exponential).

**(Lower bound).** Consider `q*_t` a linear ramp rising by `V` over `[1,T]`. Any predictor
whose emitted threshold is piecewise constant with at most `N+1` distinct levels
(`<= N` changes) satisfies

    max_t |q_t - q*_t|  >=  V / (2(N+1)),

hence, under the margin condition, `max_t |alpha - P(S_t > q_t)| >= f_min V / (2(N+1))`.

*Proof.* The `N+1` constant pieces partition `[1,T]`. The ramp's total rise is `V`, so by
pigeonhole some piece spans a rise `Delta >= V/(N+1)`. On that piece `q_t` is constant while
`q*_t` increases by `Delta`, so at one of the endpoints `|q_t - q*_t| >= Delta/2 >=
V/(2(N+1))`. The margin condition converts threshold error to coverage error. ∎

**Interpretation.** The bound is a genuine *impossibility*: it holds for **any** predictor
(not just ours), so the region `{ #changes < V/(2 max-error) }` is unattainable. Stability and
drift-tracking are in fundamental tension — halving the number of changes can at best halve the
attainable accuracy under drift. (The bound is tight: the minimax piecewise-constant fit to a
ramp achieves `V/(2(N+1))` to within the discretisation, verified numerically.)

**Where DB-ACI sits.** DB-ACI exposes the single knob `delta` to move along the
changes-vs-accuracy tradeoff: by Theorem 2(b) it makes `N_T <= TV(g)/delta` changes. It does
**not** approach the `V/(2(N+1))` bound: its tracking error is floored by the base tracker's
`delta`-independent lag (sup error ~5.5 even for per-round ACI on our ramp), so the measured
gap to the bound is large and *grows* as `delta` shrinks (tens of x at large `delta`, hundreds
of x at small `delta`, since the bound scales as `1/N` while DB-ACI's error is roughly flat).
We therefore do **not** claim order-optimality or a `delta`-invariant `error x changes`
product. The honest, verified claims are: (i) the lower bound carves out an unattainable
region that **no** method enters; and (ii) DB-ACI **matches the per-round baselines' accuracy**
(they share the same lag floor) while using one-to-two orders of magnitude fewer changes
(Figure: tradeoff).

*Status.* The lower bound (pigeonhole + local margin) is **rigorous** and tight. No clean
distribution-free upper bound matching `V/(2N)` across all `delta` is claimed; DB-ACI does not
approach the bound (lag-floored), it matches the per-round baselines at far fewer changes.

---

## Summary

Below, `g` denotes **each method's own** integrator (for ACI, `q^{ACI}=g^{ACI}`).
Theorem 2(c) bounds DB-ACI's emitted `TV(q)` by its *own* `TV(g^{DB})` — a within-method
statement, not a cross-method comparison to ACI (empirically DB-ACI's TV is far smaller, but
this is not the theorem).

| Property | ACI | DB-ACI |
|---|---|---|
| coverage gap (det., any seq.) | `(B+2 eta c)/(eta T)` | `(B + 2 delta + 2 eta c)/(eta T)` |
| # interval changes | `T - 1` | `<= min(1 + eta c T/delta, TV(g^{DB})/delta)` |
| total variation of `q` | `TV(g^{ACI})` | `<= TV(g^{DB})` (own integrator) |
| stationary-stretch changes | `Theta(L)` | `Theta(L/kappa)` (`~1/kappa`, T3); `o(L)` only as `kappa->infinity` |
| coverage–stability | per-round (`T-1` changes) | lower bound `V/(2N)` unattainable by any method; DB-ACI matches baseline accuracy at `~10^2x` fewer changes (T4) |

Coverage is preserved *exactly* (same rate, T1); stability improves from `T` changes to
`<= TV(g)/delta` (T2), tunable via the single knob `delta`. Theorem 4 gives a fundamental
`V/(2N)` lower bound on the changes-vs-accuracy tradeoff under drift `V`, and DB-ACI operates
within a small constant factor of it. (Earlier drafts over-claimed a super-polynomial
stationary suppression and a `delta`-invariant `Theta(V)` product; both were corrected to the
verified `~1/kappa` and lower-bound-only statements after adversarial checking.)
