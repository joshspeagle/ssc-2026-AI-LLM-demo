export const meta = {
  name: 'cp-lit-scan',
  description: 'arXiv literature scan of online/adaptive conformal prediction for time series; find a novel, verifiable research question',
  phases: [
    { title: 'Survey', detail: '8 parallel arXiv surveys across the online/adaptive CP frontier' },
    { title: 'Synthesize', detail: 'map the frontier -> 3 candidate research questions' },
    { title: 'NoveltyCheck', detail: 'adversarial prior-art search per candidate' },
    { title: 'Recommend', detail: 'rank candidates, recommend one + dataset' },
  ],
}

const SURVEY_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['subtopic', 'summary', 'papers', 'open_problems', 'datasets_used'],
  properties: {
    subtopic: { type: 'string' },
    summary: { type: 'string', description: '150-300 word synthesis of the state of this subtopic' },
    papers: {
      type: 'array',
      items: {
        type: 'object',
        additionalProperties: false,
        required: ['title', 'authors', 'year', 'arxiv_id', 'key_idea', 'guarantee', 'limitations'],
        properties: {
          title: { type: 'string' },
          authors: { type: 'string', description: 'first author et al.' },
          year: { type: 'string' },
          arxiv_id: { type: 'string', description: 'arXiv id like 2106.00170, or "n/a" if not on arXiv' },
          key_idea: { type: 'string' },
          guarantee: { type: 'string', description: 'what is proved: long-run/marginal coverage, dynamic/static regret, strongly-adaptive, conditional, none, etc.' },
          limitations: { type: 'string', description: 'tuning needed, assumptions, what it does NOT achieve' },
        },
      },
    },
    open_problems: { type: 'array', items: { type: 'string' } },
    datasets_used: { type: 'array', items: { type: 'string' }, description: 'real datasets used for time-series CP experiments in these papers' },
  },
}

const CANDIDATES_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['field_map', 'frontier', 'candidates', 'recommended_datasets'],
  properties: {
    field_map: { type: 'string', description: '250-400 word map of online/adaptive CP for time series: the main threads and how they relate' },
    frontier: { type: 'string', description: 'where the genuine open edge is, 150-250 words' },
    candidates: {
      type: 'array',
      minItems: 3,
      maxItems: 4,
      items: {
        type: 'object',
        additionalProperties: false,
        required: ['id','title','question','gap','why_novel','method_sketch','theory_feasibility','experiment_feasibility','verification_plan','risks','closest_prior_art'],
        properties: {
          id: { type: 'string' },
          title: { type: 'string' },
          question: { type: 'string', description: 'the precise research question' },
          gap: { type: 'string' },
          why_novel: { type: 'string' },
          method_sketch: { type: 'string', description: 'concrete algorithm idea, implementable in numpy' },
          theory_feasibility: { type: 'string', description: 'what finite-sample guarantee is plausibly provable and how hard' },
          experiment_feasibility: { type: 'string' },
          verification_plan: { type: 'string', description: 'how the central claims can be checked empirically/numerically' },
          risks: { type: 'string' },
          closest_prior_art: { type: 'string', description: 'arxiv ids of the nearest existing work' },
        },
      },
    },
    recommended_datasets: { type: 'array', items: { type: 'string' }, description: 'standard, easily-obtainable real datasets for online CP experiments' },
  },
}

const VERDICT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['candidate_id','verdict','prior_art','assessment','novelty_confidence'],
  properties: {
    candidate_id: { type: 'string' },
    verdict: { type: 'string', enum: ['clearly_novel','novel_with_caveats','partially_overlapping','likely_already_done'] },
    prior_art: {
      type: 'array',
      items: {
        type: 'object',
        additionalProperties: false,
        required: ['title','arxiv_id','overlap'],
        properties: { title: { type: 'string' }, arxiv_id: { type: 'string' }, overlap: { type: 'string' } },
      },
    },
    assessment: { type: 'string', description: 'honest judgment of how novel/feasible/verifiable, and how to sharpen the question to be defensibly novel' },
    novelty_confidence: { type: 'number', description: '0-1' },
  },
}

const toolNote = 'TOOLS: You can use WebSearch and WebFetch (if their schemas are not loaded, first call ToolSearch with query "select:WebSearch,WebFetch"). You can also use Bash to query the arXiv API directly, e.g. curl -sS "http://export.arxiv.org/api/query?search_query=all:%22adaptive+conformal%22&start=0&max_results=40&sortBy=relevance" and parse the Atom XML (titles, arxiv ids in the <id> tag, summaries). Prefer 2021-2025 papers. Return REAL arxiv ids you actually verified, not guesses. If unsure of an id, put "n/a".'

const SUBTOPICS = [
  { key: 'aci-foundations', prompt: 'Survey the FOUNDATIONS of Adaptive Conformal Inference (ACI) for distribution shift / time series. Center on Gibbs & Candes 2021 "Adaptive Conformal Inference Under Distribution Shift". Focus on: the alpha_t update rule, the DETERMINISTIC finite-sample long-run coverage bound (the |empirical coverage - (1-alpha)| <= (alpha_1 + gamma)/(gamma T)-style result that holds for ARBITRARY/adversarial sequences), the role of the learning rate gamma, and the known weakness (gamma is a nuisance: small=slow adaptation, large=unstable/uninformative intervals; intervals can become infinite or empty). Also note the online-convex-optimization / online subgradient interpretation of the update.' },
  { key: 'dtaci-aggregation', prompt: 'Survey methods that AGGREGATE or TUNE the ACI learning rate: Gibbs & Candes 2022 "Conformal Inference for Online Prediction with Arbitrary Distribution Shifts" (DtACI, running multiple gamma experts with exponential reweighting), and Zaffran et al. 2022 ICML "Adaptive Conformal Predictions for Time Series" (AgACI, online expert aggregation over gamma). Focus on: what regret/coverage guarantee each provides, that they compare to the BEST FIXED gamma in a grid, the need to specify a grid, and whether any provides a DYNAMIC-REGRET or PATH-LENGTH-ADAPTIVE guarantee (vs a time-varying comparator). Note any parameter-free claims.' },
  { key: 'conformal-pid-control', prompt: 'Survey CONTROL-THEORETIC online conformal prediction. Center on Angelopoulos, Candes, Tibshirani 2023 "Conformal PID Control for Time Series Prediction" (proportional=ACI, integral, derivative/scorecaster terms). Also Bellman Conformal Inference (Yang, Kuchibhotla, Tchetgen-Tchetgen 2024) and any MPC/dynamic-programming online CP. Focus on: what guarantees hold (long-run coverage of the integral/quantile-tracking term), how gains are chosen (heuristic vs principled), interval efficiency/width objectives, and open problems around principled/adaptive gain selection.' },
  { key: 'strongly-adaptive-multivalid', prompt: 'Survey STRONGLY ADAPTIVE / MULTIVALID online conformal prediction, i.e. coverage on EVERY sub-interval / local coverage. Center on Bhatnagar et al. 2023 ICML "Improved Online Conformal Prediction via Strongly Adaptive Online Learning" (SAOCP, strongly-adaptive regret), and Bastani et al. 2022 "Practical Adversarial Multivalid Conformal Prediction" (MVP). Focus on: the local/windowed coverage guarantees, how they relate to long-run marginal coverage, the online-learning machinery used (sleeping experts, strongly adaptive regret), efficiency tradeoffs, and remaining gaps (e.g. width control, dynamic regret, parameter-free).' },
  { key: 'stepsize-convergence-paramfree', prompt: 'Survey work on STEP-SIZE choice and CONVERGENCE in online conformal prediction, and any PARAMETER-FREE / scale-free / adaptive-gradient angle. Center on Angelopoulos, Barber, Bates 2024 "Online conformal prediction with decaying step sizes" (best-of-both: long-run coverage AND convergence to a fixed quantile when stable). Search explicitly for: "parameter-free online conformal", "AdaGrad conformal", "scale-free online learning conformal", "anytime-valid online conformal", coin-betting/online-learning applied to ACI. Report whether a parameter-free, data-adaptive-learning-rate ACI with a path-length/dynamic-regret guarantee already EXISTS.' },
  { key: 'dynamic-regret-online-cp', prompt: 'Search EXPLICITLY for any work connecting DYNAMIC REGRET (regret vs a time-varying comparator sequence, bounded by path length / total variation) or ADAPTIVE/UNIVERSAL online learning to online/adaptive conformal prediction and quantile tracking. Queries to try: "dynamic regret conformal", "online conformal dynamic regret", "path length conformal prediction", "online quantile tracking conformal dynamic regret", "adaptive regret conformal". The goal is to determine whether a method whose COVERAGE GAP and/or PINBALL-LOSS EFFICIENCY is bounded by the path length of the optimal time-varying threshold sequence ALREADY exists. Report the closest matches precisely with arxiv ids and exactly what they prove.' },
  { key: 'model-based-ts-cp', prompt: 'Survey MODEL-BASED time-series conformal prediction that exploits temporal dependence in the scores/residuals. Cover: Xu & Xie EnbPI 2021 "Conformal prediction interval for dynamic time-series", Xu & Xie 2023 "Sequential Predictive Conformal Inference" (SPCI, quantile-regress past residuals), HopCPT (Auer et al. 2023, modern Hopfield), NexCP/nonexchangeable weighted CP (Barber, Candes, Ramdas, Tibshirani 2023 "Conformal prediction beyond exchangeability"). Focus on what assumptions they need, what (if any) finite-sample guarantee they have, and how they handle adaptivity of interval WIDTH (heteroscedasticity over time).' },
  { key: 'multistep-apps-datasets', prompt: 'Survey (a) MULTI-STEP / multi-horizon online conformal prediction and any simultaneous-coverage-across-horizons work, and (b) the STANDARD REAL DATASETS and evaluation protocols used in the online/adaptive conformal time-series literature (e.g. electricity load / French or Spanish electricity price (EPF/ELEC), ELEC2, traffic, M4/M5, stock return volatility, COVID case counts, weather/temperature). For each common dataset note size, frequency, why it exhibits distribution shift, and ease of programmatic access (e.g. via sklearn, statsmodels, a stable URL, or a small CSV). Recommend which single dataset is easiest to obtain and most standard for demonstrating online CP under drift.' },
]

phase('Survey')
const surveys = (await parallel(SUBTOPICS.map(t => () =>
  agent(
    `You are a conformal-prediction literature expert doing a rigorous, citation-accurate survey of one subtopic for a methods paper on ONLINE/ADAPTIVE conformal prediction for time series.\n\nSUBTOPIC: ${t.key}\n\n${t.prompt}\n\n${toolNote}\n\nBe precise and honest. Distinguish what is PROVED from what is merely demonstrated. Return real verified arxiv ids. Identify concrete open problems a new methods paper could address.`,
    { label: `survey:${t.key}`, phase: 'Survey', schema: SURVEY_SCHEMA }
  )
))).filter(Boolean)

log(`Survey complete: ${surveys.length}/${SUBTOPICS.length} subtopics, ${surveys.reduce((n,s)=>n+(s.papers?.length||0),0)} papers catalogued`)

phase('Synthesize')
const synth = await agent(
  `You are a senior statistician choosing a PUBLISHABLE, NOVEL, and VERIFIABLE research question on ONLINE/ADAPTIVE conformal prediction for time series. The paper must deliver: a new method + a FINITE-SAMPLE guarantee (deterministic/adversarial coverage bounds are ideal here) + simulations (with exact coverage verification) + ONE real dataset. It must be implementable from scratch in numpy/sklearn and the central claims must be empirically checkable.\n\nHere are structured surveys of 8 subtopics (JSON):\n\n${JSON.stringify(surveys)}\n\nProduce: (1) a field_map, (2) the genuine frontier, (3) 3-4 concrete candidate research questions, and (4) recommended real datasets.\n\nFor candidates, FAVOR ideas with a clean deterministic finite-sample theory and an easy empirical check. A strong template to consider (improve or reject as you see fit): a PARAMETER-FREE / data-adaptive-learning-rate online conformal method that minimizes DYNAMIC REGRET of the pinball/quantile loss, yielding a coverage gap AND an interval-efficiency guarantee that ADAPT to the realized path length (total variation) of the optimal time-varying threshold sequence WITHOUT tuning gamma or specifying an expert grid (the key practical pain point of ACI/DtACI). For each candidate state the closest prior art (with arxiv ids) so novelty can be checked.`,
  { label: 'synthesize', phase: 'Synthesize', schema: CANDIDATES_SCHEMA }
)

log(`Synthesized ${synth.candidates.length} candidate questions`)

phase('NoveltyCheck')
const verdicts = (await parallel(synth.candidates.map(c => () =>
  agent(
    `You are an ADVERSARIAL reviewer whose job is to REFUTE the novelty of a proposed research question on online/adaptive conformal prediction. Assume it is probably already done; try hard to find prior art that already achieves it. Search arxiv and the web thoroughly.\n\nCANDIDATE:\n${JSON.stringify(c)}\n\n${toolNote}\n\nFind any paper that already does this or makes it incremental. Then give an honest verdict and, if it is salvageable, say precisely how to sharpen the question so it is defensibly novel. Default toward skepticism, but do not invent prior art — only cite papers you can actually verify exist.`,
    { label: `novelty:${c.id}`, phase: 'NoveltyCheck', schema: VERDICT_SCHEMA }
  )
))).filter(Boolean)

log(`Novelty checks complete: ${verdicts.map(v=>v.candidate_id+':'+v.verdict).join(', ')}`)

phase('Recommend')
const recommendation = await agent(
  `You are the senior author making the final call on which research question to pursue for a stats-journal methods paper on online/adaptive conformal prediction for time series (new method + finite-sample guarantee + simulation + 1 real dataset; must be implementable in numpy and verifiable).\n\nCANDIDATES:\n${JSON.stringify(synth.candidates)}\n\nADVERSARIAL NOVELTY VERDICTS:\n${JSON.stringify(verdicts)}\n\nRECOMMENDED DATASETS:\n${JSON.stringify(synth.recommended_datasets)}\n\nReturn a single clear recommendation: which question to pursue (sharpened to be defensibly novel given the verdicts), a crisp one-paragraph statement of the proposed method, the exact finite-sample theorem we will aim to prove (statement form), the simulation + real-data experiment plan, the self-verification plan, the closest prior art we must cite and differentiate from, and the main risk + mitigation. Also give a backup question. Be concrete and honest about novelty.`,
  { label: 'recommend', phase: 'Recommend' }
)

return { recommendation, candidates: synth.candidates, verdicts, field_map: synth.field_map, frontier: synth.frontier, datasets: synth.recommended_datasets }
