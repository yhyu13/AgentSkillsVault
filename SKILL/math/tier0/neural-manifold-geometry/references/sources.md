# Verified sources and number ledger

All sources were retrieved on 2026-12-16 from publisher pages and saved under the task work folder
`research/raw/` (PLOS article XML, PLOS Primer HTML, PMC full-text HTML, arXiv abstract and ar5iv HTML).
Every number quoted in the skill, the deck, and the narration must appear in this ledger or in
`references/transcript-reviewed.md`.

## 1. Zhang & Wang et al. 2026 — PLOS Biology research article

- Citation: Zhang J, Wang S. "Neural manifolds dynamically encode and transform visual
  category and attentional information to support human goal-directed visual search." *PLOS Biology*
  2026;24(12):e3004097. DOI: 10.1371/journal.pbio.3004097. Published 2026-12-10.
- URL: https://journals.plos.org/plosbiology/article?id=10.1371/journal.pbio.3004097
- Source file: `research/raw/pbio_3004097.xml`

### Participants, sessions, neurons

| Item | Verified value | Where |
|---|---|---|
| Main task | 13 sessions from 10 patients | Results / Behavior |
| Control tasks (oddball, no-response) | 11 sessions from 9 patients | Results / Behavior |
| Amygdala neurons | 266 | Results / Dynamics of category and attention neural manifolds |
| Hippocampus neurons | 130 | same |
| dACC neurons | 211 | same |
| pre-SMA neurons | 182 | same |
| Total main-task neurons | 789 (= 266 + 130 + 211 + 182) | arithmetic check |
| Control-task counts | amygdala 219, hippocampus 89, dACC 206, pre-SMA 159 | same section |
| Recording type | single-neuron depth electrodes in patients with pharmacologically intractable epilepsy | Methods |

The video title's "789 颗活体神经元" is the sum of the four main-task region counts above. It is not
789 simultaneously recorded neurons in one session: dimensionality reduction was run per session on
simultaneously recorded neurons.

### Behavior

- Main task target-present reaction time: 1864.28 ± 709.53 ms; target-absent: 3932.30 ± 1432.43 ms.
- Oddball task average accuracy: 94.7 ± 4.04%.

### Geometry method (verbatim definitions)

- PCA builds the low-dimensional neural state space.
- Average-firing-rate axis: `u = r_pop / ||r_pop||`, where `r_pop` is the vector of mean responses of
  individual neurons.
- Orthogonal subspace: `Q = Null(u^T)`, the null space of the average-firing-rate axis; projection
  `r_perp = Q^T r` (Methods: Parallel axis and orthogonal subspace).
- The parallel axis and orthogonal subspace were computed **separately for each session** using
  simultaneously recorded neurons.

### Key results (exact statistics from the article)

| Finding | Statistic |
|---|---|
| Category and attention manifolds separated in MTL and MFC | time-by-time permutation tests, FDR corrected |
| Target compression on re-fixation (MFC distance) | t(9) = 2.77, P = 0.022, d = 0.88 |
| Target compression on re-fixation (MFC angle) | t(9) = 3.89, P = 0.0037, d = 1.23 |
| Distractor expansion after first target fixation (MTL angle) | t(10) = 3.24, P = 0.009, d = 0.98 |
| Distractor expansion after first target fixation (MFC distance) | t(7) = 3.56, P = 0.009, d = 1.26 |
| Mean firing rate did not differ for re-fixation / expansion | P = 0.20 (MFC re-fixation); both Ps > 0.05 (distractors) |
| Fast vs slow search, MFC target distance (full space) | t(9) = 2.48, P = 0.035, d = 0.79 |
| Fast vs slow search, MFC orthogonal subspace distance | t(9) = 3.08, P = 0.013, d = 0.97 |
| Fast vs slow search, MFC parallel axis | t(9) = 0.44, P = 0.67, d = 0.14 |
| Fast vs slow search, mean firing rate | t(348) = 1.56, P = 0.12, d = 0.084 |
| Fast vs slow search, MTL | no significant effect (all Ps > 0.05) |
| Cue vs search distance, MTL no-response | t(10) = 3.30, P = 0.0081, d = 0.99 |
| Cue vs search distance, MFC main task | t(9) = 3.64, P = 0.0054, d = 1.15 |
| Orthogonal-subspace distance decrease in search, MFC main task | t(9) = 2.73, P = 0.023, d = 0.86 |
| Task-invariant structure, MFC main vs no-response (orthogonal) | z(11) = 0.88, P = 0.0033 |

Note: the Wilcoxon signed-rank z(11)=0.88 with P=0.0033 is reported verbatim in the PLOS Biology article (Fig 7E). The z and P pair looks inconsistent under a normal approximation; keep the article's numbers verbatim rather than recomputing them.
| Task-invariant structure along parallel axis | not significant (P > 0.05) |

### Authors' stated functional dissociation

MTL maintained stable representations independent of working-memory demands but was modulated by
decision execution; MFC joint category-attention geometry was modulated by working-memory demands.

## 2. You & Zhang 2026 — PLOS Biology Primer

- Citation: You Y-Q, Zhang R-Y. "How does the brain reshape the neural space to find a target?"
  *PLOS Biology* 2026;24(12):e3004122. DOI: 10.1371/journal.pbio.3004122. Published 2026-12-11.
- URL: https://journals.plos.org/plosbiology/article?id=10.1371/journal.pbio.3004122
- Source file: `research/raw/pbio_3004122.html`
- Primer framing: neural manifolds are low-dimensional spatiotemporal response structures; geometry
  (distances and angles among points and subspaces) reveals population organization beyond firing rates.
  The choir metaphor: different voices rise and fall in coordinated ways.

## 3. Park & Zhang 2026 — eLife research article

- Citation: Park H-B, Zhang W. "Working memory guides perceptual decisions through fast capture and
  slow drift." *eLife* 2026;15:RP110055. DOI: 10.7554/eLife.110055. Published 2026-12-08.
  PMCID: PMC13847516.
- URL: https://pmc.ncbi.nlm.nih.gov/articles/PMC13847516/
- Source file: `research/raw/pmc13847516.html`

### Participants and design

- Experiment 1: 33 college students (19 female); Experiment 2: 21 college students (14 female),
  University of California, Riverside; ages 18–24.
- Perceptual estimation task embedded in the delay interval of a working-memory task; mouse trajectories
  recorded during perceptual matching and subsequent WM test; continuous 360° color-wheel report;
  hierarchical Bayesian mixture modeling.

### Key numbers

| Finding | Statistic |
|---|---|
| Overall trajectory deviation toward WM color | AUC 13.8 px [95% CI 10.9, 16.8], t(32) = 9.28, P < 0.001, d = 1.62 |
| Early-onset trials AUC | 24.1 px [95% CI 20.0, 28.2] |
| Late-onset trials AUC | 9.6 px [95% CI 6.8, 12.3]; early vs late t(32) = 8.05, P < 0.001, d = 1.40 |
| Final perceptual error, early vs late onset | 2.32° [1.64, 3.00] vs 1.88° [1.21, 2.55], t(32) = 1.23, P = 0.229, d = 0.21 |
| Attraction toward WM color (CCW − CW contrast) | Δμ = +4.00° (95% HDI +3.37°, +4.59°) |
| Mean circular error, CW | −2.44° [−3.03°, −1.85°] |
| Mean circular error, CCW | +1.89° [+1.09°, +2.68°]; t(32) = −7.31, P < 0.001, d = −1.27 |

### Interpretation stated by the authors

- Two temporally distinct components: an early, endpoint-inconsistent deviation that varies with movement
  onset latency ("capture-like"), and a slower, endpoint-consistent drift that tracks the final report.
- Prospective influence of WM on perception expressed both early deviation and sustained drift;
  retrospective influence of perception on WM primarily involved the sustained component.

Caution on "4.00°": it is the group-level contrast between CCW and CW trial conditions in the Bayesian
model, not a universal threshold and not a per-trial constant.

## 4. Vaswani et al. 2017 — Transformer

- Citation: Vaswani A, Shazeer N, Parmar N, Uszkoreit J, Jones L, Gomez AN, Kaiser Ł, Polosukhin I.
  "Attention Is All You Need." NeurIPS 2017. arXiv:1706.03762.
- URLs: https://arxiv.org/abs/1706.03762 and https://ar5iv.labs.arxiv.org/html/1706.03762
- Source files: `research/raw/arxiv_1706_03762.html`, `research/raw/ar5iv_1706_03762.html`
- Verified architecture facts (base model):
  - Scaled dot-product attention: `Attention(Q,K,V) = softmax(Q K^T / sqrt(d_k)) V`.
  - Multi-head attention uses `h = 8` parallel attention heads; per head `d_k = d_v = d_model / h = 64`.
  - Base model `d_model = 512`.
  - Sinusoidal positional encoding: `PE(pos, 2i) = sin(pos / 10000^(2i/d_model))`,
    `PE(pos, 2i+1) = cos(pos / 10000^(2i/d_model))`; different dimensions have different wavelengths.
  - Table 3 (row E): learned positional embeddings produced nearly identical results; sinusoidal chosen
    partly because it may extrapolate to longer sequences.
- Frame from the abstract: 28.4 BLEU EN-DE; 41.8 BLEU EN-FR after 3.5 days on 8 GPUs; trained on
  WMT 2014 translation tasks.

## 5. Background concepts (not among the four core references)

- Riemann's 1854 habilitation lecture "Über die Hypothesen, welche der Geometrie zu Grunde liegen"
  is the usual origin point for the geometry of curved spaces; from 1854 to 2026 is about 172 years
  (the video rounds to "170 years").
- "Grandmother neuron / grandmother cell" is a thought-experiment caricature (attributed to Jerry
  Lettvin, 1969) used to contrast single-cell selectivity with distributed population codes. It is not
  a claim that brains contain one dedicated cell per familiar object.
- "Attention weights are not explanations": attention maps show where a model allocates weight for a
  given forward pass; they do not by themselves prove causal importance or biological equivalence.
