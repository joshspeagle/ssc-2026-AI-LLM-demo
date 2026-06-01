export const meta = {
  name: 'verify-theory',
  description: 'Adversarially verify the Deadband-ACI theorems (T1-T4): find errors, hidden assumptions, or counterexamples',
  phases: [
    { title: 'Refute', detail: 'one skeptic per theorem + a global critic, each with numerical probes' },
    { title: 'Adjudicate', detail: 'synthesize verdicts and required fixes' },
  ],
}

const VERDICT = {
  type: 'object', additionalProperties: false,
  required: ['target','verdict','issues','counterexample','numerical_check','suggested_fix','confidence'],
  properties: {
    target: { type: 'string' },
    verdict: { type: 'string', enum: ['correct','correct_with_fixable_gap','incorrect','unverifiable'] },
    issues: { type: 'array', items: { type: 'string' }, description: 'specific logical gaps, hidden assumptions, or wrong constants' },
    counterexample: { type: 'string', description: 'an explicit counterexample (sequence/params) if the claim fails, else "none found"' },
    numerical_check: { type: 'string', description: 'what you actually ran (python) and what you observed — quote numbers' },
    suggested_fix: { type: 'string' },
    confidence: { type: 'number' },
  },
}

const ctx = `The method and proofs are in this repo. READ these files with absolute paths:
- /mnt/c/Users/joshs/Dropbox/GitHub/ssc2026_ai_demo/docs/theory.md  (statements + proofs)
- /mnt/c/Users/joshs/Dropbox/GitHub/ssc2026_ai_demo/src/methods.py  (run_db_aci, run_aci)
- /mnt/c/Users/joshs/Dropbox/GitHub/ssc2026_ai_demo/src/streams.py  (synthetic streams with known q*)
You may run python (numpy is installed) via Bash to probe claims empirically, e.g.
  cd /mnt/c/Users/joshs/Dropbox/GitHub/ssc2026_ai_demo && python3 -c "import numpy as np; from src.methods import run_db_aci, run_aci; ..."
Be a hostile referee: assume the claim is wrong and try hard to break it, including extreme/adversarial sequences and extreme alpha/eta/delta. Distinguish a genuine error from a fixable gap. Only report a counterexample you actually verified numerically or constructed explicitly.`

phase('Refute')
const targets = [
  ['T1 (coverage)', 'Attack Theorem 1 AND Lemma 2 (self-bounding). Is the telescoping identity exact given the deadband (err uses the EMITTED q, integrator g integrates it)? Is the self-bounding range really within [-(delta+eta c), B+delta+eta c] for ARBITRARY (adversarial) score sequences and any q_init in [0,B]? Probe with adversarial sequences (bursts, all-misses, all-covers) and extreme delta (e.g. delta >> B) and extreme alpha (0.01, 0.99). Does the coverage bound (B+2delta+2 eta c)/(eta T) ever get violated numerically? Report worst observed gap vs bound.'],
  ['T2 (stability)', 'Attack Theorem 2 (all parts a-d). Is N_T <= 1 + eta c T/delta tight/valid? Is the data-adaptive N_T <= TV(g)/delta valid? Is TV(q) <= TV(g) always true? Try to violate each numerically across stream types and params; also check the jump-size bounds (d). Watch for off-by-one in counting changes.'],
  ['T3 (no-chatter)', 'Attack Theorem 3. Is the stationary-variance formula sigma_eta^2 ≈ eta alpha(1-alpha)/(2 f(q*)) right (check via simulation of the integrator on iid scores: estimate Var(g) and compare to the formula across eta and a couple of densities, e.g. exponential where f(q*) is known)? Does delta ∝ sqrt(eta) actually suppress changes super-polynomially in kappa? Quantify the change-rate vs kappa empirically. Is the o(L) claim honest? Flag any overclaim.'],
  ['T4 (lower bound)', 'Attack Theorem 4. Is the pigeonhole lower bound max_t|q_t-q*_t| >= V/(2(N+1)) for a linear ramp with N+1 constant pieces correct (construct it; verify the factor 1/2)? Is the margin->coverage step valid? Is the matching upper bound (error x changes = O(V) for DB-ACI on a ramp) actually achieved — simulate DB-ACI on an exponential-scale ramp with known V and check error*changes scales like V across delta? Report the product across several delta.'],
  ['global', 'Global critic: hidden assumptions, inconsistent notation, claims in the summary table not supported by the proofs, places where "distribution-free/deterministic" is overstated, or where the empirical-vs-rigorous status is mislabeled. Re-derive the increment sign in run_db_aci/run_aci (err = 1{S>q}; g += eta(err-alpha)) and confirm it matches the proofs. Run the repo test suite (cd repo && python3 -m pytest -q) and report pass/fail.'],
]
const verdicts = (await parallel(targets.map(([t, p]) => () =>
  agent(`${ctx}\n\nYOUR TARGET: ${t}\n\n${p}`, { label: `refute:${t}`, phase: 'Refute', schema: VERDICT })
))).filter(Boolean)

phase('Adjudicate')
const summary = await agent(
  `You are the editor. Here are adversarial verdicts on the Deadband-ACI theorems (JSON):\n\n${JSON.stringify(verdicts)}\n\nProduce a crisp adjudication: for EACH of T1,T2,T3,T4 and the global check, state the final status (correct / fix-needed / incorrect), the exact fix if any (precise wording or constant), and whether the paper can rely on it as stated. Then give a prioritized list of concrete edits to docs/theory.md. Be specific and conservative: if a constant or assumption must change, say exactly what to.`,
  { label: 'adjudicate', phase: 'Adjudicate' }
)
return { verdicts, summary }
