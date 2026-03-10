# Scalable algorithms for DNA enhancer design beyond ISM

**The computational bottleneck of in silico mutagenesis (ISM) for regulatory sequence design has spawned a rich algorithmic landscape.** Gradient-based methods like FastSeqProp achieve ~100x speedup over ISM by optimizing through differentiable sequence representations. Diffusion models, particularly Dirichlet Flow Matching, offer **1024x acceleration** via one-step distillation for 1kb sequences. Reinforcement learning approaches (TACO, GFlowNets) excel at maintaining sequence diversity while optimizing function. For 500bp-1kb enhancers, the most promising directions combine foundation model priors with efficient optimization--though significant theoretical gaps remain, offering strong opportunities for novel ML contributions.

## Why ISM fails at scale and what replaces it

In silico mutagenesis requires **O(3L)** forward passes to evaluate single-nucleotide effects--3,000 evaluations for a 1kb sequence. Worse, ISM captures only first-order effects; exploring pairwise interactions demands **O(L^2)** evaluations. For long sequences with large models like Borzoi (524kb context), ISM becomes computationally prohibitive.

Three acceleration strategies have emerged. **FastISM** (2022) achieves 10x speedup by exploiting sparse convolution receptive fields. **Taylor ISM** approximates attribution from a single backward pass but sacrifices fidelity (Spearman rho~0.7). These approaches remain fundamentally attribution methods--they explain predictions but don't directly optimize sequences.

The algorithmic shift has been toward **end-to-end optimization** methods that use sequence-to-function models as differentiable oracles. Rather than exhaustively probing every mutation, these approaches follow gradients through relaxed sequence representations, requiring only hundreds of model evaluations instead of thousands.

## Gradient-based methods achieve fast convergence but limited diversity

**FastSeqProp** (Linder & Seelig, 2021) uses straight-through gradient estimation: sequences remain discrete during forward passes while gradients flow through continuous softmax relaxations during backpropagation. This achieves **100x faster convergence** than softmax-based activation maximization. Computational cost is **O(T x batch x forward_pass)** where T~100-500 iterations--dramatically better than ISM's O(3L).

**Ledidi** (Schreiber & Lu, 2020) frames sequence editing as continuous optimization over a weight matrix using Gumbel-softmax reparameterization. A key innovation is the two-term loss function balancing edit count against target prediction, enabling sparse, interpretable modifications. Once the weight matrix converges, diverse edited sequences can be sampled efficiently.

Both methods suffer from critical limitations:

- **No convergence guarantees**: Optimization is heuristic without theoretical bounds
- **Adversarial sequences**: High predicted activity may not translate to biological function
- **Mode collapse**: Entropy regularization helps but doesn't eliminate this problem
- **Model-specific costs**: Enformer's O(L^2) attention and Borzoi's 524kb context create substantial per-evaluation overhead

Demonstrated successes include HepG2-specific enhancer design and Drosophila tissue-specific constructs achieving **78% activity and 68% specificity** (de Almeida et al., 2024). The Gosai et al. (2023) study compared FastSeqProp, simulated annealing, and AdaLead across 776,474 synthetic sequences, establishing important benchmarks.

## Autoregressive models learn regulatory grammar but need guidance

Foundation models like **HyenaDNA** (NeurIPS 2023) handle up to 1M nucleotides with **O(L log L)** complexity via implicit convolutions--bypassing attention's quadratic bottleneck. **Evo** (Science 2024) scales to 7B parameters with 131kb context, demonstrating megabase-scale generation with plausible genomic architecture.

**regLM** (Genome Research 2024) introduces prompt-conditioned generation: prefix tokens encode activity levels or cell types, and the model learns conditional distributions over sequences. This produces diverse outputs--**pairwise distance >130** compared to ~20 for optimization methods--while respecting learned regulatory grammar.

The key challenge is functional steering. Three conditioning mechanisms exist:

| Mechanism | Method | Strength |
|-----------|--------|----------|
| Prompt/prefix | regLM | Fast generation, implicit constraints |
| Classifier-free guidance | DDSM, DFM | Controllable interpolation |
| RL fine-tuning | TACO, Ctrl-DNA | Direct fitness optimization |

**TACO** (ICLR 2025) combines autoregressive generation with RL fine-tuning using Enformer predictions as rewards. Critically, it incorporates TFBS-aware rewards--biologically motivated priors about activator and repressor binding sites--that guide exploration toward plausible regulatory logic. This achieves comparable fitness to optimization methods while maintaining **5-10x higher diversity**.

For 500bp-1kb sequences, HyenaDNA's subquadratic scaling makes autoregressive generation computationally tractable. The bottleneck shifts to reward model evaluation, not sequence generation.

## Diffusion models offer parallel generation and flexible guidance

Discrete diffusion for DNA has evolved rapidly since **DDSM** (ICML 2023) introduced Dirichlet-based continuous-time diffusion on the probability simplex. Key variants include:

**DDSM**: Jacobi diffusion processes converging to Dirichlet stationary distributions, with ~100 sampling steps for 1024bp promoters. Classifier-free guidance enables cell-type conditioning with SP-MSE metrics validating predicted activity.

**D3** (Koo Lab, 2024): Score-entropy discrete diffusion via continuous-time Markov chains, operating directly on discrete tokens. Outperforms DDSM on conditional generation fidelity, particularly for regulatory DNA where functional motifs are sparsely distributed. Tested on **500bp fly brain enhancers**.

**Dirichlet Flow Matching** (ICML 2024): Derives a score-vector field connection enabling principled guidance. The breakthrough is **one-step generation via distillation**--1024x speedup over autoregressive for 1kb sequences. Achieves FBD of 1.9 vs 36.0 for baseline methods on enhancer design.

**DRAKES** (2024): Fine-tunes masked diffusion models using RL-based reward optimization, directly integrating Enformer as a differentiable reward model via Gumbel-softmax. Provides theoretical guarantees connecting to classifier guidance while preserving sequence naturalness through KL regularization.

Computational complexity for diffusion is **O(T x L)** where T~50-100 sampling steps. Distilled DFM reduces this to O(L)--one network evaluation regardless of diffusion steps. For 1kb sequences, this represents orders-of-magnitude improvement over iterative methods.

| Model | Discrete handling | Steps | 1kb feasibility |
|-------|------------------|-------|-----------------|
| DNA-Diffusion | One-hot + Gaussian | ~50 | Limited (200bp training) |
| DDSM | Simplex SDE | ~100 | Yes |
| D3 | CTMC/masking | Variable | Yes |
| DFM (distilled) | Simplex flow | **1** | Optimal |

## RL and GFlowNets provide diversity with theoretical grounding

Standard RL approaches like DyNA-PPO (ICLR 2020) struggle with mode collapse--converging to single high-fitness sequences. **GFlowNets** (ICML 2022) fundamentally address this by sampling proportionally to reward rather than maximizing it.

The theoretical guarantee is powerful: at convergence, **p(x) ~ R(x)**. This ensures diverse high-reward sequences rather than a single mode. On TF-Bind-8 benchmarks, GFlowNets discover **6x more modes** than baselines while maintaining natural sequence diversity (0.937 similarity) without explicit penalties.

Sample efficiency varies significantly:

| Method | Typical budget | Key advantage |
|--------|---------------|---------------|
| GFlowNets | 5K-33K training examples | Off-policy, reuses data |
| DyNA-PPO | Multiple batch rounds | Model-based surrogate |
| TACO | ~50K-100K MPRA sequences | Pretrained LM prior |
| Gradient methods | ~100-500 iterations | Fast convergence |

**Ctrl-DNA** (2025) extends RL with Lagrangian-guided policy optimization for cell-type specificity constraints--maximizing expression in target cells while suppressing off-targets. This constrained formulation outperforms PPO-Lagrangian on multi-cell-type design.

The primary limitation is scalability: GFlowNets have been demonstrated mainly on short sequences (8-237bp). Extending to 500bp-1kb enhancers requires curriculum learning or hierarchical action spaces--an active research direction.

## Hybrid approaches dominate for long sequences

Pure methods have fundamental tradeoffs: gradient optimization converges fast but lacks diversity; evolutionary methods explore broadly but require many oracle calls; generative models produce diverse outputs but may not maximize fitness. **Hybrid approaches combining latent space representations with efficient optimization consistently outperform single methods** for long sequences.

**Latent space optimization** projects sequences to 16-128 dimensional continuous spaces via VAEs, enabling gradient-based optimization independent of sequence length. DiscDiff compresses ~8x from input space, making 1kb optimization tractable. The key insight: optimization complexity becomes **O(T x d)** where d << L.

**Amortized optimization** trains networks to directly predict optimal sequences, reducing online cost to a single forward pass. GFlowNets exemplify this--training is expensive but inference generates diverse high-quality batches instantly.

**BRAID** (NeurIPS 2024) fine-tunes diffusion models via conservative reward optimization, penalizing out-of-distribution predictions to avoid adversarial designs. This addresses a critical failure mode of pure optimization.

**LDE** (NeurIPS 2024) combines VAE latent spaces with gradient-based directed evolution--encoding provides continuity while evolutionary operators maintain diversity.

## Compatibility with Enformer and Borzoi shapes all methods

**Enformer** (196kb context, 128bp resolution) and **Borzoi** (524kb context, 32bp resolution) serve as differentiable oracles for most design methods. Practical integration requires careful consideration:

- **Ensemble stability**: Use 4 model replicates for robust predictions
- **Attribution**: Central bins (positions 447-448) capture TSS activity
- **Context**: 500bp enhancers benefit from surrounding genomic context--most methods pad with flanking sequences
- **Flashzoi**: 3x faster inference with 2.4x reduced memory via FlashAttention-2

The **gReLU framework** (Nature Methods 2025) provides a unified toolkit integrating Enformer, Borzoi, EvoAug augmentation, and multiple design algorithms (directed evolution, simulated annealing, FastSeqProp).

A critical limitation: Enformer/Borzoi predictions show only moderate correlation with experimental eQTL effects (Spearman ~0.3-0.5). This motivates uncertainty-aware design methods and conservative optimization that avoids out-of-distribution predictions.

## Biological realism requires explicit constraints

All methods face the adversarial sequence problem--designs optimized for predicted activity may lack biological function. Several strategies maintain naturalness:

**KL regularization** against pretrained models (TACO, DRAKES) penalizes deviation from learned sequence distributions. This implicitly enforces regulatory grammar.

**TFBS-aware rewards** (TACO) incorporate biological priors about transcription factor binding logic--which factors act as activators vs. repressors in specific contexts.

**Conservative training** (BRAID) explicitly penalizes predictions in low-density regions of the training distribution.

**Motif-based evaluation** using JASPAR scanning quantifies whether generated sequences contain expected regulatory elements. The best methods show JS divergence <0.1 from natural motif distributions.

**Experimental validation** remains the gold standard. DNA-Diffusion validated 5,850 elements via STARR-seq. Taskiran et al. (2024) achieved >75% activity in Drosophila brain cells. De Almeida et al. (2024) demonstrated 78% active enhancers with 68% tissue specificity.

## Computational complexity summary for 500bp-1kb design

| Method class | Per-iteration | Total optimization | 1kb scaling |
|--------------|--------------|-------------------|-------------|
| ISM | O(3L x forward) | O(3L x forward) | Poor (3000 calls) |
| FastSeqProp | O(batch x forward) | O(T x batch x forward) | Good |
| Diffusion | O(steps x L) | O(steps x L) | Moderate |
| DFM distilled | O(L) | O(L) | **Optimal** |
| Autoregressive | O(L^2) or O(L log L) | O(L) generation steps | Good (HyenaDNA) |
| GFlowNets | O(L) | O(episodes x L) | Untested at scale |
| Latent optimization | O(T x d) | O(T x d), d << L | **Optimal** |

The **Enformer/Borzoi forward pass** dominates runtime in optimization loops--each evaluation costs 1-3 GPU-seconds. Batch processing and Flashzoi acceleration are essential.

## Gaps where novel algorithms could make significant contributions

Several underexplored directions offer strong potential for ML conference publications:

**Theoretical foundations**: No convergence guarantees exist for sequence optimization. Developing PAC-style bounds, landscape characterization, or sample complexity analysis would be highly novel. Connecting Bayesian optimization regret theory to sequence design is unexplored.

**Scalable GFlowNets for long sequences**: Current demonstrations are limited to ~100 positions. Extending to 500bp-1kb with curriculum learning or hierarchical action spaces (motif-level insertions) could enable diversity-preserving design at scale.

**Multi-objective constrained design**: Most methods optimize single cell-type activity. Constrained diffusion or RL for simultaneous specificity (maximize in target, minimize in off-targets) across multiple cell types is largely unexplored.

**Uncertainty-aware optimization**: Enformer/Borzoi predictions are uncertain. Robust optimization against model misspecification, ensemble methods with formal uncertainty quantification, or distributionally robust formulations could improve real-world success rates.

**Efficient second-order methods**: All current approaches use first-order optimization. Quasi-Newton methods adapted for discrete sequences could accelerate convergence--unexplored territory.

**Hierarchical/compositional generation**: Learning motif-level grammar and composing elements into full sequences could improve both efficiency and interpretability. Formal analysis of compositional generalization in regulatory contexts is missing.

**Few-shot adaptation**: Current methods require large MPRA datasets. Meta-learning approaches that generalize across cell types with few examples would dramatically expand applicability.

## Conclusion

The algorithmic landscape for enhancer design has evolved rapidly, with **Dirichlet Flow Matching providing the best computational efficiency** (one-step generation), **GFlowNets offering superior diversity guarantees**, and **RL fine-tuning of foundation models (TACO) achieving the best balance of fitness and biological realism**. For 500bp-1kb sequences, hybrid approaches combining latent representations with gradient optimization show the most promise.

The field is mature enough for rigorous ML contributions but retains significant theoretical gaps. The most impactful directions would combine biological insight (regulatory grammar, TFBS logic) with novel algorithmic frameworks having provable properties--convergence bounds, sample complexity analysis, or formal diversity guarantees. Standard benchmarks exist (Gosai et al. HepG2/K562/SK-N-SH MPRA data, EPD-GenDNA), enabling direct comparison against DDSM, DFM, regLM, and TACO baselines.

---

## Context: Our Prior Work

### ISM (Current Approach)
- Greedy single-nucleotide ISM in `src/agenticcre/tools/zebrafish_decima_tools.py`
- 9 objective modes benchmarked; **log_gap** is best for specificity
- See `docs/design/MHB_objective_function_benchmark.md`

### Ledidi (Attempted, Feb 2026)
- Implemented in `tools-expand` branch (`src/agenticcre/sdk/tools/ledidi_tools.py`)
- **Result: ISM achieved ~4x better specificity scores** despite being ~42x slower
- Root cause: Gumbel-Softmax incompatible with Decima's 524kb mask-based context
- Gradients through huge context were tiny, requiring extreme LR (100.0)
- See branch `tools-expand` for full implementation

### Implications for Next Steps
The Ledidi failure with Decima suggests:
1. **FastSeqProp's straight-through estimator** may handle the discrete/large-context issue better than Gumbel-Softmax
2. **Non-gradient methods** (beam search, evolutionary) avoid the differentiability problem entirely
3. **CODA/Malinois** (200bp input, no mask) would be a more natural testbed for gradient methods
4. The 524kb context is the key challenge -- methods need to handle sparse gradients through very large inputs
