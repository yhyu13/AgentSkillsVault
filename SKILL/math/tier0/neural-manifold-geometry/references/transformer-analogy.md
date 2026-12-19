# Brain subspace geometry vs Transformer multi-head attention

A bridge reference: what maps cleanly, what is only a metaphor, and what fails inspection.

## 1. The shared geometric language

| Brain side (Zhang & Wang 2026) | Transformer side (Vaswani et al. 2017) |
|---|---|
| Population vector in R^N (N recorded neurons) | Token representation in R^d_model (base model 512) |
| Average-firing-rate axis `u` and orthogonal subspace `Q = Null(u^T)` | Head projections into `d_k = d_v = 64` subspaces |
| Target/distractor separation, distances and angles between population vectors | Attention scores `Q K^T / sqrt(d_k)`, softmax mixing weights |
| Orthogonal subspace carries task-relevant structure independent of global rate | Different heads carry different attention patterns / subspaces |
| Dynamic reshaping across fixations | Attention re-weights context for each query token |
| Multi-frequency coding in sensory/memory systems (conceptual background) | Sinusoidal positional encoding with wavelengths `2π·10000^(2i/d_model)` |

## 2. What the Transformer actually computes

- For one head `h`: `Q_h = X W_q^h`, `K_h = X W_k^h`, `V_h = X W_v^h`.
- Scores `S_h = Q_h K_h^T / sqrt(d_k)`; rows of `softmax(S_h)` sum to 1 and weight the value vectors.
- Base model: `h = 8`, `d_k = d_v = 64`, `d_model = 512`; multi-head outputs are concatenated and
  linearly mixed.
- Positional encoding adds sine/cosine waves of geometrically spaced wavelengths to token embeddings;
  the paper reports learned positional embeddings gave nearly identical results and chose sinusoidal
  partly for length extrapolation.

The geometry tool `scripts/attention_manifold.py` reports, per head: attention rows, mean entropy,
normalized entropy, effective rank of Q and K, and principal angles between heads' Q-subspaces. Principal angles describe the subspaces spanned by the two heads' Q columns (min(rankA, rankB) angles;
ranks are reported as q_rank/same_rank): if ranks are equal and all angles are 0°, the subspaces coincide;
a single 0° with lower rank means containment or a shared direction; all angles 90° means orthogonal.

## 3. Valid analogies

1. **Distributed subspace coding beats one scalar**: both systems represent information across
   coordinated dimensions rather than a single "grandmother" unit.
2. **Geometry carries meaning**: relative distances/angles between states can separate conditions even
   when the mean activation does not.
3. **Multiple subspaces / heads can carry different signals simultaneously**; measuring only the mean
   can miss the signal.
4. **Position / temporal order** can be encoded through structured multi-frequency patterns rather than a
   single clock variable.

## 4. Invalid or overstated analogies (reject in review)

- "The brain has 8 attention heads" — brain regions are not hard-wired heads; `h=8` is a design choice
  of one 2017 model.
- "Attention weights explain the brain" — attention weights are forward-pass compatibility weights; they
  are neither causal explanations nor biological measurements.
- "Orthogonal subspace = multi-head attention" — one is a derived null-space decomposition of recorded
  population activity; the other is a learned projection of token embeddings. They share geometry
  vocabulary, not mechanism.
- "The brain computes softmax / QK^T" — no evidence in the four papers.
- "Transformer is a neural manifold model of the brain" — analogy only; no equivalence claim.
- "PCA axes are the manifold's true axes" — PCA is a linear projection with rotation/sign ambiguity; the
  paper's claims use distances/angles plus statistics, not visual clusters alone.

## 5. How to use the analogy responsibly

- Use it to **ask better questions** (e.g., does an effect survive in the orthogonal subspace? do
  different heads/regions specialize?), not to assert identity.
- In a report, label the brain–Transformer paragraph explicitly as "analogy / geometric comparison" and
  cite `references/sources.md` for the Transformer numbers.
- Never let the analogy substitute for a negative control or a permutation test.
