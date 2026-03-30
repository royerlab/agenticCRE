# Mathematical Rationale: Why Log-Gap Wins

> Deep dive into the gradient structure and failure modes of each objective function family.
> Companion to `OBJECTIVE_FUNCTION_REFERENCE.md`.

---

## Why Similarity-Weighted Performs *Worse* Than Simple

This is counterintuitive until you look at the gradient structure. Consider how the optimizer "sees" each off-target:

**Simple gap** -- equal penalty per off-target:
```
score = T - (1/24) * Sigma BG_i

Gradient contribution from neural tube = (1/24) * d(BG_neural_tube)/d(seq)
                                       = 4.2% of penalty signal
```

**Similarity-weighted** -- penalty proportional to dissimilarity:
```
score = T - Sigma(w_i * BG_i) / Sigma(w_i)

For MHB, neural tube has similarity ~0.95 -> weight = (1-0.95)^2 = 0.0025
Sum of all weights ~ 5.0

Gradient contribution from neural tube = 0.0025/5.0 * d(BG_neural_tube)/d(seq)
                                       = 0.05% of penalty signal
```

The neural tube's contribution to the penalty dropped **84-fold** (from 4.2% to 0.05%). The optimizer literally cannot "feel" the neural tube rising -- it's a **gradient blind spot**.

Meanwhile, what dominates the penalty? The dissimilar celltypes:
```
hematopoietic (sim=0.20): weight = 0.64  ->  12.8% of penalty
heart         (sim=0.15): weight = 0.72  ->  14.4% of penalty
```

But here's the cruel irony: **these celltypes are already naturally low for a neural enhancer**. Hematopoietic cells don't express neural TFs, so they were at ~0.1 and staying there. The optimizer wastes its mutation budget suppressing already-quiet celltypes while neural neighbors climb unchecked.

This is visible in the Figure 3 strip plot -- similarity-weighted has the most dispersed off-target cloud, with neural neighbors at the top:

```
Simple:              neural tube gets 1/24 penalty  ->  optimizer fights it
Similarity-weighted: neural tube gets ~0 penalty    ->  optimizer ignores it

Result: 8/24 above 50% (simple) vs 16/24 above 50% (similarity-weighted)
```

### The Streetlight Effect

The biological intuition ("similar celltypes are expected to be co-expressed, so penalize them less") is correct as a **descriptive model** but backwards for **optimization**. For optimization, you want to penalize exactly the celltypes that are rising -- which for neural targets are the neural neighbors.

This is a form of the "streetlight effect" -- the objective looks where the weights are (dissimilar celltypes), not where the problem is (similar celltypes).

### When Similarity-Weighting Would Work

The approach would succeed when:
- The target celltype is dissimilar to most off-targets (e.g., liver target with neural/blood off-targets)
- The "rising neighbors" problem doesn't apply because the target has few close neighbors
- The goal is to validate biological mechanism (co-expression with similar types is expected and acceptable)

---

## Why Bent Functions? The CODA Rationale

The bending function `g(x) = x - exp(-x) + 1` creates an **asymmetric gradient**:

```
g'(x) = 1 + exp(-x)

g'(0)   = 2.0   <-- double gradient near zero
g'(1)   = 1.37
g'(3)   = 1.05
g'(inf) -> 1.0  <-- normal gradient at high values
```

The CODA paper's reasoning (Gosai et al., Nature 2024):

1. **Biological motivation**: In MPRA, the difference between 0 and 0.5 expression matters more than between 5.0 and 5.5. The bending function captures this -- it amplifies gradients near zero.

2. **Optimization motivation**: In the objective `score = g(T) - g(BG)`, when an off-target is near zero:
   - `d(g(BG))/d(BG) = g'(0) = 2` -- the optimizer gets **2x reward** for pushing it even lower
   - This is a "finishing move" -- once you've partially suppressed an off-target, the bending incentivizes completing the suppression

3. **CODA's setting was ideal**: 3 cell types (K562, HepG2, SKNSH). With only 2 off-targets:
   - The worst off-target is **stable** (it's always one of 2 known celltypes)
   - The bending function amplifies a **clean signal**
   - The landscape is smooth -- bending helps convergence

### Why Bending Fails With 24 Off-Targets

The problem is `bent_min_gap`: `score = g(T) - g(max_k(BG))`

With 24 off-targets, the identity of `max(BG)` changes from round to round (round 1: neural tube is worst; round 2: after mutation, telencephalon is worst; round 3: spinal cord...). This is already noisy for unbent `min_gap`. The bending function then **amplifies the noise by 2x** near zero:

```
Without bending:  noisy gradient         <-- already problematic
With bending:     2 x noisy gradient     <-- catastrophically unstable
```

The optimizer alternates between suppressing whichever off-target is currently worst, and the doubled gradient near zero pulls everything toward zero simultaneously -- including the target.

### Why Bent Mean-Gap Builds a Generic Enhancer

`bent_mean_gap` avoids the worst-case instability (mean is stable), but has a different problem. The bending is **symmetric** -- it bends both target and background equally. For MHB, this means the objective doesn't distinguish between "MHB goes up" and "all neural celltypes go up together," since both increase `g(T) - g(BG_mean)` when the mean background is dominated by non-neural celltypes (which stay low).

Result: neural tube at 4.23 > MHB target at 3.97. The objective was satisfied -- gap was large -- but the wrong celltype won.

---

## Why Log-Gap Works

```
score = log(T + e) - log(BG_mean + e)
```

Log-gap achieves what bent functions, similarity-weighting, and ratio objectives were all trying to do, but with better mathematical properties:

### Property 1: Concave Compression (like bending, but stable)

```
d/dT [log(T + e)] = 1/(T + e)

At T = 0.1:  gradient = 5.0   (strong push to grow)
At T = 1.0:  gradient = 0.91
At T = 5.0:  gradient = 0.20  (diminishing returns -- stops "general uplift")
```

This is the same biological insight as bending (near-zero matters more), but applied symmetrically and smoothly. No discontinuities, no amplification of noise.

### Property 2: Scale-Invariant (like ratio, without the trap)

```
log(T + e) - log(BG + e) = log((T + e) / (BG + e))
```

Mathematically equivalent to log fold-change. But unlike the raw ratio `T/(BG+e)`:

- **Ratio objective** `T/(BG+e)`: gradient w.r.t. T is `1/(BG+e)`, constant regardless of T. At low T, the optimizer has no extra incentive to grow -- it's just as easy to shrink BG. This creates the low-expression trap.
- **Log-gap**: gradient w.r.t. T is `1/(T+e)` -- **strongest at low T**. The optimizer is actively pushed to grow target expression early, then naturally pivots to specificity as T increases.

### Property 3: Mean-Based (unlike min_gap/bent variants)

Operates on stable mean background, not noisy worst-case. No identity-switching problem.

### Property 4: Automatic Phase Transition

The concavity of log creates an implicit two-phase behavior without an explicit switch:
- Early rounds (T small): `1/(T+e)` is large -- gradient strongly favors growing T
- Later rounds (T large): `1/(T+e)` is small -- marginal value of T decreases, optimizer naturally "pivots" to maintaining specificity

This is what `two_phase` tries to do with an explicit round cutoff, but log-gap achieves it continuously and without hyperparameter tuning.

### Summary: Log-Gap Solves Three Problems Simultaneously

| Problem | Failed Approach | How Log-Gap Solves It |
|---------|----------------|----------------------|
| Near-zero gradient amplification | Bent functions (g'(0)=2) | `1/(T+e)` is naturally steep near zero |
| Scale invariance | Ratio `T/(BG+e)` (low-expression trap) | Log difference = log ratio, with concave T gradient |
| Expression-then-specificity | Two-phase (explicit switch at round 50) | Concavity creates automatic, continuous phase transition |

---

## Gradient Comparison Table

For a mutation that increases target by `dT` and increases neural tube (worst off-target) by `dBG`:

| Objective | Score Change | Net Incentive |
|-----------|-------------|---------------|
| Simple | `dT - (1/24)*dBG` | Accepts any mutation where `dT > dBG/24` |
| Similarity-weighted | `dT - 0.0005*dBG` | Accepts mutations where `dT > 0.0005*dBG` (nearly any) |
| Ratio | `dT/(BG+e) - T*dBG/(BG+e)^2` | Complex; flat at low T |
| Log-gap | `dT/(T+e) - (1/24)*dBG/(BG+e)` | Favors mutations that grow small T; penalizes BG proportionally |
| Min-gap | `dT - dBG` (if neural tube is worst) | Rejects mutation unless `dT > dBG` (very restrictive) |

This explains the outcomes:
- **Similarity-weighted**: accepts almost any mutation that touches neural tube -- hence 16/24 off-targets above 50%
- **Min-gap**: rejects almost every mutation -- hence collapse to 0.43
- **Log-gap**: balanced -- accepts mutations proportionally, with concave bias toward growing small T

---

## Implications for Future Objective Design

1. **Inverse similarity weighting**: For neural targets, consider *inverting* the weights -- penalize similar celltypes MORE, since they're the ones that will rise. This is biologically "wrong" but optimization-correct.

2. **Adaptive bending**: Instead of fixed bending factor, adjust based on number of off-targets. With 24 off-targets, `bending_factor` should be much smaller (~0.1) to avoid noise amplification.

3. **Constrained formulation**: The most principled approach (Ctrl-DNA, Linder & Seelig 2024): `max E[target] subject to E[offtarget_i] <= delta for all i`. This sidesteps the entire reward-shaping problem by treating off-targets as constraints rather than penalties.

4. **Log-gap with floor**: `score = log(T+e) - log(BG+e) + lambda * max(0, threshold - T)`. Adds explicit penalty when target drops below detection threshold, addressing log-gap's main weakness (moderate absolute expression).

---

## Appendix: Case Study — Muscle Enhancer (Simple Gap Failure)

During muscle enhancer optimization (myotome @ 16hpf), both target AND background activity increased together, resulting in low absolute specificity despite 4.1x improvement from baseline:

| Metric | Initial | Final | Change |
|--------|---------|-------|--------|
| Specificity | 0.010 | 0.040 | 4.1x |
| Target (myotome) | 0.063 | 0.210 | 3.3x |
| Background | 0.053 | 0.170 | 3.1x |

**Root cause**: The simple `target_mean - background_mean` loss allows both values to increase as long as target increases slightly more. The optimizer finds mutations that make the sequence a generally stronger enhancer rather than a cell-type-specific one. This motivated the 8-way objective function benchmark (see `../MHB-benchmark.md`) which identified log-gap as the best alternative.

---

## Related Documents

| Document | Content |
|----------|---------|
| `OBJECTIVE_FUNCTION_REFERENCE.md` | All 9 modes: formulas, parameters, when to use |
| `../MHB-benchmark.md` | Full 8-way comparison with trajectory plots |
| `../../lessons/objective-function-evaluation-protocol.md` | Mandatory per-celltype evaluation protocol |
| `../objective-function-lit-search.md` | Literature review (13 papers) |
