# Analysis protocol and evidence gates

Run this protocol whenever you analyze population geometry or review someone else's "neural manifold"
claim. It is the operational core that `scripts/manifold.py` and `scripts/check_spec.py` enforce.

## Step 0 — Write the claim boundary first

Before touching data, write down:

- the dataset, sessions, regions, simultaneously recorded neurons, and preprocessing;
- the condition table (cue/target/distractor, fixation order, fast/slow split, task variant);
- the contrasts you will run and the **expected direction** of each (at least one `ne` negative control);
- what you will **not** claim (causal, clinical, universal, or "the brain is a Transformer");
- claims with `claim_type`: `geometry_change` claims must reference contrasts covering `full`,
  `orth` and `parallel` that share the same type/filter/split_field/a/b/metric (only space may differ);
  `single_contrast` claims reference at least one contrast;
- `permutations >= 99` (per contrast override also >= 99) and an integer `seed`.

`check_spec.py` treats a missing negative control, low permutations, missing `claim_type` and any causal
vocabulary in claim text (even inside a negation) as errors: reword observationally without causal words and
put disclaimers in `boundary`.

Put them in a spec JSON (template: `templates/analysis-spec.json`) and run:

    python scripts/check_spec.py my-spec.json

Exit 0 = valid; exit 1 = design violations (listed); exit 2 = unreadable JSON.

## Step 1 — Format the data

CSV with one row per condition per session. Metadata columns are declared in `meta_columns` in the spec;
required among them: `session` and `condition`. Every other column is a neuron value (finite float).
Example header:

    session,condition,region,stage,role,fixation,rt_group,category,stimulus,n1,...,n12

Note: one CSV uses one neuron column set shared by all sessions; sessions with different electrode
sets must be aligned to the union/subset first (empty neuron cells are rejected).

Do not put condition-level aggregates (mean firing rate, RT) in neuron columns: they would become extra
"neurons" and distort the average-firing-rate axis.

## Step 2 — Decompose each session

For every session (rows sharing `session`):

1. Compute the mean response vector `r_pop` (mean across the session's conditions).
2. `u = r_pop / ||r_pop||`; if its norm is zero, the average-firing-rate axis is undefined (exit 3 for a
   fully degenerate dataset; skipped and recorded for a partial one).
3. Parallel component `p_i = r_i · u`; orthogonal component `o_i = r_i − p_i u`.
4. Check `p_i² + ||o_i||² = ||r_i||²` (the script's self-test asserts this).

Spaces understood by every contrast: `full` (raw vectors), `orth` (orthogonal subspace), `parallel`
(1D scalar projection).

## Step 3 — Choose geometry metrics that match the question

- **Dispersion** (within a group of conditions): mean pairwise Euclidean distance, or mean pairwise angle
  in degrees. The paper's compression/expansion/dispersion statements are about how spread out a set of
  stimulus vectors is.
- **Separation** (between two groups A and B): `||centroid(A) − centroid(B)|| / RMS radius` where the RMS
  radius is computed around each group's own centroid. A ratio around 1 means the centroids are about one
  within-group radius apart.
- **Ratio contrast** (`dispersion_ratio`): compares dispersion of level `b` to level `a` within each
  session (`ratio = metric_b / metric_a`), with signed difference `metric_b − metric_a` as the test
  statistic. Ratio < 1 = compression; ratio > 1 = expansion.
- **Effective rank** (attention tool): participation ratio (sum of eigenvalues)^2 / sum of squared
  eigenvalues over the positive eigenvalues of Q Q^T (or K K^T); 1 means all energy in one direction.
- **Permutation p-value**: labels are shuffled within each session (preserving group sizes) across the
  pooled valid sessions; for `lt` / `gt` the tail is p = (1 + count(null at least as extreme)) /
  (1 + valid permutations); for `ne` the script reports min(1, 2*min(p_lt, p_gt)). Comparisons use a
  1e-6 tie tolerance so CSV rounding does not turn an exactly zero difference into a false signal.
  With B permutations the single-tail floor is 1/(B+1) and the two-sided `ne` floor is 2/(B+1).
  `expected: "ne"` contrasts report `direction_match: null` and `null_consistent` (p >= 0.05), which is
  absence of evidence against the null, not proof of equivalence. It tests label exchangeability, not
  causation and not measurement error. Angle dispersion returns null (session skipped) if any selected
  vector has zero norm.

## Step 4 — Standard contrasts

| Contrast | Filter | split_field | a → b | space | Expected |
|---|---|---|---|---|---|
| Target compression | search, target | fixation | first → refixation | full | lt |
| Distractor expansion | search, distractor | fixation | before_target → after_target | full | gt |
| Cue-to-search compaction | role cue/target, fixation cue/first | stage | cue → search | full | lt |
| Fast-search orthogonal gain | search, target | rt_group | slow → fast | orth | gt |
| Parallel-axis null control | search, target | rt_group | slow → fast | parallel | ne |
| Region negative control | region MTL, search, target | rt_group | slow → fast | orth | ne |
| Target/distractor separation | search, fixation first/before_target | role | distractor → target | orth | gt |

## Step 5 — Run and read the report

    python scripts/manifold.py analyze --data population.csv --spec my-spec.json --out report.json --md report.md

Exit codes: 0 = at least one contrast evaluable; 2 = input/spec error; 3 = degenerate data or no
evaluable contrast. Read every contrast field:

- `status`: `ok` or `not_evaluable` (with `sessions_skipped` reasons);
- `observed_mean`: mean signed statistic across valid sessions;
- `mean_ratio`: mean `b/a` ratio for dispersion contrasts (null when the baseline is within 1e-6 of zero);
- `permutation_p` (raw, uncorrected) and `p_holm` (Holm-adjusted across contrasts with a permutation p): single-tail floor `1/(B+1)`, two-sided `ne` floor `2/(B+1)`; at B=400 that is 0.0025 / 0.0050;
- `direction_match`: sign agreement for `lt` / `gt`; `null` for `ne`;
- `null_consistent`: for `ne` contrasts, `p >= 0.05`;
- `n_sessions`: how many sessions contributed — report it; six synthetic sessions are not a cohort.

The report also carries `boundary` and `claims` verbatim, and embeddings per session by default
(`embedding.scope: "session"`). `embedding.scope: "pooled"` produces a `pooled_embedding` with a warning
that it is a descriptive visualization only, not the paper's session-wise PCA.

## Step 6 — Report claims against gates

A claim is acceptable only if it:

1. names one or more contrast ids (`geometry_change` claims cover `full`, `orth`, `parallel`) and the
   region/session subset it comes from;
2. states the direction and whether the permutation test supports it;
3. labels its strength (`descriptive`, `associative`, or `exploratory`) — never "causal";
4. acknowledges the negative controls that were run;
5. keeps the boundary statements from the spec in the report.

Reject these red flags in review:

- "mean firing rate changed, therefore the manifold changed" (the whole point is to check the orthogonal
  subspace separately);
- single-neuron selectivity used as proof of manifold structure;
- PCA plots shown as proof without distances/angles/statistics;
- "the animation shows..." used as evidence;
- "8 heads = 8 brain regions" or "attention weights explain the brain";
- `4.00°` treated as a universal threshold or `360°` treated as a neural ring;
- a global axis pooled across sessions with different neurons.

## Step 7 — Transformer geometry check

    python scripts/attention_manifold.py analyze --input attention.json --out attention-report.json

Use it to show what multi-head splitting actually is: per-head attention rows (softmax sums to 1), row
entropy, effective rank of Q/K, q_rank/same_rank and principal angles between head Q-subspaces
(min(rankA, rankB) angles; equal ranks plus all 0° = same subspace; one 0° = at least one shared
direction; all 90° = orthogonal), and the sinusoidal positional
wavelength ladder with all adjacent-position cosines when positions/d_model are supplied.
