export const meta = {
  name: 'review-paper',
  description: 'Adversarially review the final draft: claims-vs-evidence, theory honesty, fair positioning, consistency',
  phases: [
    { title: 'Review', detail: '4 reviewers cross-check claims, theory, positioning, consistency' },
    { title: 'Synthesize', detail: 'prioritized fix list' },
  ],
}
const FIND = {
  type: 'object', additionalProperties: false,
  required: ['lens','blocking','findings'],
  properties: {
    lens: { type: 'string' },
    blocking: { type: 'boolean', description: 'true if any finding would mislead a reader / is a factual error' },
    findings: { type: 'array', items: { type: 'object', additionalProperties: false,
      required: ['severity','where','issue','fix'],
      properties: {
        severity: { type: 'string', enum: ['critical','major','minor','nit'] },
        where: { type: 'string', description: 'file + location/quote' },
        issue: { type: 'string' },
        fix: { type: 'string' },
      } } },
  },
}
const repo = '/mnt/c/Users/joshs/Dropbox/GitHub/ssc2026_ai_demo'
const ctx = `Review the final draft of a statistics methods paper on Stable Online Conformal Prediction (Deadband-ACI). READ (absolute paths):
- ${repo}/paper/main.tex            (the paper)
- ${repo}/docs/theory.md            (proofs, already adversarially corrected once)
- ${repo}/results/tables/synthetic_metrics.csv, real_metrics.csv, synthetic_summary.json, real_summary.json
- ${repo}/src/methods.py, src/experiments.py, scripts/run_synthetic.py, scripts/run_real.py
You may run: cd ${repo} && python3 -m pytest -q  (956 tests), and re-run scripts to check numbers.
Be a tough but fair referee. Only flag real problems; cite exact quotes/locations and give a concrete fix. Distinguish blocking factual errors from style.`

phase('Review')
const lenses = [
  ['claims-vs-evidence', 'Cross-check EVERY quantitative claim in main.tex (abstract, Sec 6 prose, Tables 1-2, the "432 configs / ratio 0.44 / 0.22", "82x", "211 changes", "once every three days", "~120x", chatter slope) against results/tables/*.csv/json and by re-running the scripts. Flag any number in the paper that does not match the produced results, and any claim with no supporting evidence.'],
  ['theory-honesty', 'Re-check the paper theorem statements vs docs/theory.md and vs what is actually true. Confirm NO residual over-claim survives (esp. T3 must say power-law ~1/kappa NOT exponential; T4 must NOT claim a delta-invariant Theta(V) product; rigor scope labeling must be correct). Verify the proofs in the appendix are valid and match the algorithm in src/methods.py (sign of update, deadband). Flag any place the paper claims more than is proven.'],
  ['positioning-novelty', 'Is the related-work fair and the novelty claim defensible? The claim is "first to treat temporal interval churn as a controlled quantity in conformal prediction with a coverage-preserving guarantee + lower bound." Check it does not overstate vs ACI/DtACI/PID/SAOCP/SPCI/Ndiaye(stable sets)/Cesa-Bianchi(switching costs). Are baselines represented fairly (PID/DtACI/SF-OGD)? Any obvious missing caveat a referee would demand? Are all cited claims about prior work accurate?'],
  ['clarity-consistency', 'Notation/consistency: are all symbols defined (q,g,delta,eta,c_alpha,B,V,kappa,sigma_eta), figure/table refs correct, abstract consistent with body, numbers in abstract matching tables, no dangling references, units consistent (width=2q), captions accurate? Does the paper read as a coherent stats-journal draft?'],
]
const reviews = (await parallel(lenses.map(([lens, p]) => () =>
  agent(`${ctx}\n\nYOUR LENS: ${lens}\n\n${p}`, { label: `review:${lens}`, phase: 'Review', schema: FIND })
))).filter(Boolean)

phase('Synthesize')
const plan = await agent(
  `You are the editor. Reviewer findings (JSON):\n\n${JSON.stringify(reviews)}\n\nProduce a single PRIORITIZED, de-duplicated fix list for the paper draft. For each: severity, exact location, the concrete edit. Put any BLOCKING factual/over-claim issues first. End with a one-line verdict: is the draft sound to ship after the listed fixes, or are there deeper problems?`,
  { label: 'synthesize', phase: 'Synthesize' }
)
return { reviews, plan }
