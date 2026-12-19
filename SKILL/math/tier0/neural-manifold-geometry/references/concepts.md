# Concepts: the neural-manifold lens

## 1. The question the video starts from

A supermarket fridge holds hundreds of bottles; you glance twice and pick the strawberry yogurt.
Does the brain turn up the volume of one "yogurt neuron"? The grandmother-neuron caricature is a useful
straw man, but the four papers in this video tell a different story: information lives in the **geometry of
population activity** — which population states are near, which are far, and how that arrangement changes
with the task.

## 2. State space, manifold, and the two axes

- **Neural state space (R^N)**: one axis per recorded neuron; one population vector `r` is one point
  (a stimulus, a condition, a time bin).
- **Neural manifold**: the low-dimensional structure traced by population states across conditions or
  time. PCA is used to visualize it; the manifold is a property of the data, not a claim that the brain
  literally lives in a low-dimensional Euclidean box.
- **Average-firing-rate axis (parallel axis)**:
  `u = r_pop / ||r_pop||`, where `r_pop` is the vector of each neuron's mean response. Projection
  `p = r · u` captures the common-mode / global-gain component.
- **Orthogonal subspace**: `Q = Null(u^T)`; projection `r_perp = Q^T r`, or equivalently
  `r_perp = r − p·u`. It has dimension `N − 1` and removes the component along the session's mean firing-rate axis.
  It is not invariant to an overall multiplicative gain: scaling every neuron scales orth distances too.
  Use it to separate common-mode change from other structure, not as a gain-invariant metric.
- **Reconstruction identity**: `||r||² = p² + ||r_perp||²`. If a geometric effect survives in
  `r_perp`, it is not merely a global firing-rate change.
- **Session-wise computation**: the paper computes `u` and `Q` separately for each session from the
  simultaneously recorded neurons. A pooled axis over sessions with different electrode sets is a
  different analysis; do not mix them.

## 3. Dynamic reshaping during visual search (Zhang & Wang 2026)

- **Target compression**: when the eyes return to a target, target population vectors become closer and
  their angle shrinks (MFC distance t(9)=2.77, P=0.022; angle t(9)=3.89, P=0.0037), while mean firing
  rate does not significantly change (P=0.20).
- **Distractor expansion**: after the first fixation on the target, distractor representations become
  more dispersed (MTL angle t(10)=3.24, P=0.009; MFC distance t(7)=3.56, P=0.009), again without overall
  firing-rate changes (Ps > 0.05).
- **Cue → search compaction**: stimulus representations are more spread out during the cue period than
  during search (e.g. MFC distance t(9)=3.64, P=0.0054), and dispersion in the orthogonal subspace
  decreases from cue to search.
- **Search efficiency**: faster searches are associated with larger distances between target stimuli in
  MFC (full t(9)=2.48, P=0.035) — driven by the orthogonal subspace (t(9)=3.08, P=0.013), not the
  average-firing-rate axis (t(9)=0.44, P=0.67) and not mean firing rate (P=0.12). No such relation was
  found in MTL.
- **Functional dissociation**: MTL kept task-invariant geometry across working-memory variants, while
  MFC joint category–attention geometry changed with working-memory demands; the task-invariant part
  mainly lived in the orthogonal subspace.

## 4. Fast capture and slow drift (Park & Zhang 2026)

- A working-memory color biases perceptual matching toward the remembered color ("tinted lens").
- Mouse trajectories split the bias into two temporal components:
  1. **Fast capture**: an early, endpoint-inconsistent deviation toward the memory color that is
     stronger when movement starts early (AUC 24.1 px vs 9.6 px; t(32)=8.05, P<0.001, d=1.40) and does
     not predict the final error (2.32° vs 1.88°, P=0.229).
  2. **Slow drift**: a sustained, endpoint-consistent drift that tracks the final bias; the group-level
     attraction contrast is Δμ = +4.00° (95% HDI +3.37° to +4.59°).
- Prospective (WM → perception) influence shows both components; retrospective (perception → WM)
  influence is mainly the sustained one.
- The 360° color wheel is the continuous response scale, not a neural ring in the brain; 4.00° is a
  group-level contrast, not a fixed threshold.

## 5. The Transformer analogy (Vaswani et al. 2017)

- Multi-head attention: `h = 8` parallel heads, each with `d_k = d_v = 64` in the base model; each head
  computes `softmax(Q K^T / sqrt(d_k)) V`, so each head projects the same token stream into its own
  subspace and produces its own attention-weighted readout.
- The parallel with the brain is at the level of **distributed subspace coding**: information is
  organized across multiple subspaces / heads rather than a single scalar activation.
- Positional encoding uses sinusoidal functions with different wavelengths
  (`10000^(2i/d_model)`), giving each position a multi-frequency signature; the paper reports learned
  positional embeddings gave nearly identical results and chose sinusoidal partly for extrapolation.
- **Where the analogy breaks**:
  - Heads are learned in artificial networks; brain regions are not hard-wired heads.
  - Attention weights are data-dependent compatibility scores, not proof of causal influence.
  - The video's juxtaposition is a geometric lens for comparison, not a claim that Transformers are
    brain models or that the brain runs softmax.

## 6. Riemannian unification and scientific boundaries

- Riemann's 1854 lecture (about 170 years before 2026) introduced curved-space geometry. Modern neural
  manifold analysis borrows the vocabulary of distance, angle, curvature, and subspace — but computing
  Euclidean distances in PCA space is not yet a full Riemannian curvature analysis.
- Boundaries to keep explicit:
  - Human intracranial recordings come from neurosurgical patients with epilepsy; electrode placement
    and sample size limit generalization.
  - These are observational correlations with behavior (reaction time, task variant); they do not
    establish causation.
  - Geometric effects depend on the condition set and the session-wise axis definition.
  - The video's animations illustrate concepts; they are not measured data.
