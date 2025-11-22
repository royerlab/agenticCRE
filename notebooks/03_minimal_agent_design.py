# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.16.1
#   kernelspec:
#     display_name: Python 3 (ipykernel)
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Minimal Agent for Regulatory Sequence Design
#
# **Goal:** Demonstrate autonomous agent designing a regulatory sequence
#
# **What this notebook does:**
# 1. Creates a DesignAgent with access to gReLU/Decima tools
# 2. Agent autonomously optimizes a sequence to activate target cell types
# 3. Records reasoning trace showing agent's decision-making process
# 4. Validates that the designed sequence improves on baseline
#
# **Key features:**
# - Agent uses Claude for reasoning about tool selection
# - gReLU Decima model for predictions
# - ISM-based directed evolution for optimization
# - Complete transparency via reasoning traces
#
# **Status:** Minimal working version (MVP)
# - Simple loss function (no similarity weighting yet)
# - Single target cell type
# - ISM optimization only
#
# **Future work (Priority 3.5):**
# - Add similarity-based spatiotemporal loss
# - Multi-target design
# - MCTS optimization
# - Motif interpretation

# %% [markdown]
# ## Setup

# %%
import sys
from pathlib import Path

# Add src to path
repo_root = Path.cwd().parent
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from agenticcre.agents.design_agent import DesignAgent

# Set plotting style
sns.set_style("whitegrid")
plt.rcParams["figure.figsize"] = (12, 6)

print("✓ Imports successful")
print(f"  Repository root: {repo_root}")

# %% [markdown]
# ## Define the Design Problem
#
# **Scenario:** Design an enhancer that activates muscle cells while minimizing
# activity in neurons and blood cells.
#
# **Why this matters:** Precise spatiotemporal control is critical for:
# - Developmental biology: Ensure genes turn on in right place/time
# - Gene therapy: Target specific cell types
# - Synthetic biology: Build programmable regulatory circuits
#
# **Task mapping:** Decima predicts 304 tasks/tracks. We need to map cell types
# to task indices. For this demo, we'll use placeholder indices - you should
# replace these with the actual task mapping from your Decima model.

# %%
# IMPORTANT: Replace these with your actual Decima task mapping!
# To find the correct mapping:
# 1. Check Decima model documentation
# 2. Look at training data metadata
# 3. Inspect model.task_names if available
#
# For this demo, we'll use hypothetical indices:
task_name_to_idx = {
    # Target cell type (we want to activate this)
    'muscle': 0,

    # Off-target cell types (we want to minimize these)
    'neuron': 1,
    'blood': 2,

    # Add more cell types from your Decima model here
    # 'liver': 3,
    # 'skin': 4,
    # ...
}

# Design parameters
target_cell_type = 'muscle'
offtarget_cell_types = ['neuron', 'blood']

print("Design problem:")
print(f"  Target: {target_cell_type}")
print(f"  Off-targets: {offtarget_cell_types}")
print(f"  Task mapping: {task_name_to_idx}")

# %% [markdown]
# ## Create Start Sequence
#
# **Options for start sequence:**
# 1. Random sequence - Quick test, no biological meaning
# 2. Natural promoter - Extract from genome (e.g., TATA box + upstream)
# 3. Known enhancer - Start from characterized enhancer
#
# **For MVP:** We'll use a semi-random sequence with some biological features:
# - Include TATA box motif (TATAAA)
# - Add some CpG islands (GC-rich regions)
# - Length: 200 bp (typical enhancer size)

# %%
def create_start_sequence(length: int = 200, seed: int = 42) -> str:
    """
    Create semi-random start sequence with biological features.

    Includes:
    - TATA box motif (TATAAA)
    - Some GC-rich regions
    - Random background

    Args:
        length: Sequence length in bp (default: 200)
        seed: Random seed for reproducibility

    Returns:
        DNA sequence string
    """
    np.random.seed(seed)

    # Start with random sequence
    nucs = ['A', 'T', 'C', 'G']
    seq_list = list(np.random.choice(nucs, size=length))

    # Insert TATA box at position 30
    tata_box = list('TATAAA')
    for i, nuc in enumerate(tata_box):
        if 30 + i < length:
            seq_list[30 + i] = nuc

    # Add GC-rich region (positions 100-120)
    gc_nucs = ['G', 'C']
    for i in range(100, min(120, length)):
        if np.random.random() < 0.7:  # 70% GC
            seq_list[i] = np.random.choice(gc_nucs)

    return ''.join(seq_list)


# Create start sequence
start_sequence = create_start_sequence(length=200, seed=42)

print(f"Start sequence: {len(start_sequence)} bp")
print(f"  First 60 bp: {start_sequence[:60]}")
print(f"  GC content: {(start_sequence.count('G') + start_sequence.count('C')) / len(start_sequence):.1%}")

# %% [markdown]
# ## Initialize Design Agent
#
# **What the agent does:**
# 1. Loads Decima model for predictions
# 2. Registers gReLU tools (predict_activity, optimize_sequence)
# 3. Uses Claude for reasoning about tool selection
# 4. Records all decisions in reasoning trace
#
# **Agent configuration:**
# - Organism: human (uses Human_Decima_0 checkpoint)
# - LLM: claude-sonnet-4 for reasoning
# - Tools: predict_activity, optimize_sequence

# %%
print("Initializing Design Agent...")
print("(This may take 30-60 seconds to load Decima model)")
print()

agent = DesignAgent(
    organism='human',
    model='claude-sonnet-4'
)

print("✓ Agent initialized successfully!")
print(f"  Title: {agent.title}")
print(f"  Organism: {agent.organism}")
print(f"  LLM: {agent.model}")
print(f"  Available tools: {list(agent.tools.keys())}")

# %% [markdown]
# ## Run Agent Design
#
# **What happens during design:**
# 1. Agent validates inputs
# 2. Creates objective function (maximize target, minimize off-targets)
# 3. Predicts baseline activity of start sequence
# 4. Runs ISM-based optimization for max_iterations
# 5. Validates designed sequence
# 6. Returns complete results + reasoning trace
#
# **Parameters:**
# - max_iterations: 10 (quick test, increase for production)
# - lambda_offtarget: 0.5 (off-target penalty weight)
# - verbose: True (show progress)

# %%
print("=" * 70)
print("STARTING AGENT DESIGN")
print("=" * 70)
print()

# Run design
result = agent.design_enhancer(
    target_task_names=[target_cell_type],
    offtarget_task_names=offtarget_cell_types,
    task_name_to_idx=task_name_to_idx,
    start_sequence=start_sequence,
    max_iterations=10,  # Increase for production (50-100)
    lambda_offtarget=0.5,
    verbose=True
)

print("✓ Design complete!")

# %% [markdown]
# ## Examine Results
#
# **Key metrics:**
# - Score improvement: How much did optimization improve the objective?
# - Target activity change: Did target cell type increase?
# - Off-target activity change: Did off-targets decrease?
# - Sequence similarity: How different is designed vs. start sequence?

# %%
print("=" * 70)
print("DESIGN RESULTS")
print("=" * 70)
print()

# Score improvement
print(f"Score improvement: {result['score_improvement']:.4f}")
print(f"  Baseline score: {result['baseline_score']:.4f}")
print(f"  Optimized score: {result['optimized_score']:.4f}")
print()

# Activity changes
baseline_preds = result['baseline_predictions']
optimized_preds = result['optimized_predictions']

print("Activity changes by cell type:")
for task_name in [target_cell_type] + offtarget_cell_types:
    idx = task_name_to_idx[task_name]
    baseline_val = baseline_preds[idx] if baseline_preds.ndim == 1 else baseline_preds[idx].mean()
    optimized_val = optimized_preds[idx] if optimized_preds.ndim == 1 else optimized_preds[idx].mean()
    change = optimized_val - baseline_val
    change_pct = (change / baseline_val * 100) if baseline_val != 0 else 0

    print(f"  {task_name:12s}: {baseline_val:.4f} → {optimized_val:.4f} ({change:+.4f}, {change_pct:+.1f}%)")
print()

# Sequence similarity
start_seq = result['start_sequence']
designed_seq = result['designed_sequence']

# Count differences
n_differences = sum(s != d for s, d in zip(start_seq, designed_seq))
similarity = 1 - (n_differences / len(start_seq))

print(f"Sequence changes:")
print(f"  Length: {len(designed_seq)} bp")
print(f"  Mutations: {n_differences} / {len(start_seq)} bp")
print(f"  Similarity: {similarity:.1%}")
print()

# Show first 100 bp comparison
print("First 100 bp comparison:")
print(f"  Start:    {start_seq[:100]}")
print(f"  Designed: {designed_seq[:100]}")
print(f"            {''.join(['^' if s != d else ' ' for s, d in zip(start_seq[:100], designed_seq[:100])])}")

# %% [markdown]
# ## Reasoning Trace
#
# **Why reasoning traces matter:**
# - Transparency: See exactly what agent decided and why
# - Debugging: Identify where things went wrong
# - Reproducibility: Recreate agent's decision-making
# - Methods paper: Document agent's reasoning process
#
# **What's in the trace:**
# - Input validation
# - Objective function creation
# - Baseline prediction
# - Optimization progress
# - Result validation

# %%
print("=" * 70)
print("AGENT REASONING TRACE")
print("=" * 70)
print()

reasoning_trace = result['reasoning_trace']

print(f"Total reasoning steps: {len(reasoning_trace)}")
print()

for i, step in enumerate(reasoning_trace, 1):
    print(f"{i:2d}. {step}")

# %% [markdown]
# ## Optimization History
#
# **Visualize optimization progress:**
# - How did score improve over iterations?
# - Did optimization converge?
# - How many iterations were needed?

# %%
# Extract optimization history
history = result['optimization_history']

# Plot score over iterations
fig, ax = plt.subplots(figsize=(10, 6))

if 'prediction_score' in history.columns:
    scores = history['prediction_score']
    iterations = range(len(scores))

    ax.plot(iterations, scores, marker='o', linewidth=2, markersize=6)
    ax.axhline(result['baseline_score'], color='red', linestyle='--',
               linewidth=2, label='Baseline')

    ax.set_xlabel('Iteration', fontsize=12)
    ax.set_ylabel('Objective Score', fontsize=12)
    ax.set_title('Optimization Progress', fontsize=14, fontweight='bold')
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.show()

    print(f"✓ Optimization converged in {len(scores)} iterations")
    print(f"  Final score: {scores.iloc[-1]:.4f}")
    print(f"  Max score: {scores.max():.4f}")
else:
    print("Optimization history format not as expected")
    print(f"Available columns: {history.columns.tolist()}")

# %% [markdown]
# ## Activity Comparison
#
# **Compare predicted activities:**
# - Baseline (start sequence)
# - Optimized (designed sequence)
#
# **Goal:** Target cell type should increase, off-targets should decrease

# %%
# Prepare data for plotting
cell_types = [target_cell_type] + offtarget_cell_types
indices = [task_name_to_idx[ct] for ct in cell_types]

# Extract activities (handle both 1D and 2D predictions)
baseline_activities = []
optimized_activities = []

for idx in indices:
    if baseline_preds.ndim == 1:
        baseline_activities.append(baseline_preds[idx])
        optimized_activities.append(optimized_preds[idx])
    else:
        # Average across bins if 2D
        baseline_activities.append(baseline_preds[idx].mean())
        optimized_activities.append(optimized_preds[idx].mean())

# Create comparison plot
fig, ax = plt.subplots(figsize=(10, 6))

x = np.arange(len(cell_types))
width = 0.35

bars1 = ax.bar(x - width/2, baseline_activities, width, label='Baseline', alpha=0.8)
bars2 = ax.bar(x + width/2, optimized_activities, width, label='Optimized', alpha=0.8)

# Add value labels on bars
for bars in [bars1, bars2]:
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
                f'{height:.3f}',
                ha='center', va='bottom', fontsize=9)

ax.set_xlabel('Cell Type', fontsize=12)
ax.set_ylabel('Predicted Activity', fontsize=12)
ax.set_title('Activity Comparison: Baseline vs. Optimized', fontsize=14, fontweight='bold')
ax.set_xticks(x)
ax.set_xticklabels(cell_types)
ax.legend(fontsize=11)
ax.grid(True, alpha=0.3, axis='y')

plt.tight_layout()
plt.show()

print("✓ Activity comparison plot complete")

# %% [markdown]
# ## Validation Checks
#
# **Quality checks for designed sequence:**
# 1. Score improved from baseline?
# 2. Target activity increased?
# 3. Off-target activities decreased?
# 4. Sequence is valid DNA?
# 5. Sequence length preserved?

# %%
print("=" * 70)
print("VALIDATION CHECKS")
print("=" * 70)
print()

checks = []

# Check 1: Score improvement
score_improved = result['score_improvement'] > 0
checks.append(('Score improved', score_improved))

# Check 2: Target activity increased
target_idx = task_name_to_idx[target_cell_type]
target_baseline = baseline_preds[target_idx] if baseline_preds.ndim == 1 else baseline_preds[target_idx].mean()
target_optimized = optimized_preds[target_idx] if optimized_preds.ndim == 1 else optimized_preds[target_idx].mean()
target_increased = target_optimized > target_baseline
checks.append(('Target activity increased', target_increased))

# Check 3: Off-targets decreased (on average)
offtarget_baseline_avg = np.mean([
    baseline_preds[task_name_to_idx[ct]] if baseline_preds.ndim == 1
    else baseline_preds[task_name_to_idx[ct]].mean()
    for ct in offtarget_cell_types
])
offtarget_optimized_avg = np.mean([
    optimized_preds[task_name_to_idx[ct]] if optimized_preds.ndim == 1
    else optimized_preds[task_name_to_idx[ct]].mean()
    for ct in offtarget_cell_types
])
offtargets_decreased = offtarget_optimized_avg < offtarget_baseline_avg
checks.append(('Off-target activity decreased', offtargets_decreased))

# Check 4: Valid DNA sequence
valid_nucs = set('ATCG')
is_valid_dna = set(designed_seq.upper()).issubset(valid_nucs)
checks.append(('Valid DNA sequence', is_valid_dna))

# Check 5: Length preserved
length_preserved = len(designed_seq) == len(start_seq)
checks.append(('Length preserved', length_preserved))

# Print results
for check_name, passed in checks:
    status = '✓' if passed else '✗'
    print(f"  {status} {check_name}")

all_passed = all(passed for _, passed in checks)
print()
if all_passed:
    print("✓ All validation checks passed!")
else:
    print("⚠ Some validation checks failed - review results")

# %% [markdown]
# ## Summary Statistics

# %%
summary = pd.DataFrame({
    'Metric': [
        'Start sequence length (bp)',
        'Designed sequence length (bp)',
        'Baseline score',
        'Optimized score',
        'Score improvement',
        'Mutations',
        'Sequence similarity',
        'Optimization iterations',
        'Reasoning steps',
        'Target activity change',
        'Off-target activity change',
    ],
    'Value': [
        len(start_seq),
        len(designed_seq),
        f"{result['baseline_score']:.4f}",
        f"{result['optimized_score']:.4f}",
        f"{result['score_improvement']:.4f}",
        n_differences,
        f"{similarity:.1%}",
        result['num_iterations'],
        len(reasoning_trace),
        f"{(target_optimized - target_baseline):.4f}",
        f"{(offtarget_optimized_avg - offtarget_baseline_avg):.4f}",
    ]
})

print("=" * 70)
print("SUMMARY STATISTICS")
print("=" * 70)
print()
print(summary.to_string(index=False))

# %% [markdown]
# ## Next Steps
#
# **What we've accomplished:**
# - ✅ Minimal working agent that designs regulatory sequences
# - ✅ Complete reasoning trace for transparency
# - ✅ Integration with gReLU/Decima for predictions
# - ✅ ISM-based optimization
# - ✅ Validation and quality checks
#
# **Future enhancements (Priority 3.5):**
#
# ### 1. Sophisticated Loss Functions
# - Add similarity-based spatiotemporal weighting
# - Incorporate cell type relationships
# - Add temporal dynamics constraints
# - Multi-objective optimization
#
# ### 2. Advanced Optimization
# - MCTS for larger sequence search space
# - Multi-round directed evolution
# - Ensemble predictions
# - Constrained optimization (preserve motifs)
#
# ### 3. Interpretation
# - TF-MoDISco for motif discovery
# - Attribution analysis (what changed and why)
# - Saturation mutagenesis
# - Motif insertion/deletion
#
# ### 4. Multi-Agent System
# - Specialist agents for different tasks
# - Coordinator agent for complex workflows
# - Critic agent for validation
# - Explainer agent for interpretation
#
# ### 5. Production Features
# - Batch processing multiple sequences
# - GPU acceleration
# - Checkpoint saving/loading
# - Web API for agent access
# - Integration with lab automation
#
# **For methods paper:**
# - Document agent architecture
# - Compare to non-agentic baseline
# - Analyze reasoning traces
# - Benchmark on multiple cell types
# - Validate designs experimentally

# %% [markdown]
# ## Export Results

# %%
# Save designed sequence
output_dir = repo_root / "reports"
output_dir.mkdir(exist_ok=True)

# Save as FASTA
fasta_path = output_dir / "designed_sequence.fasta"
with open(fasta_path, 'w') as f:
    f.write(f">designed_enhancer_{target_cell_type}\n")
    f.write(f"{designed_seq}\n")

print(f"✓ Designed sequence saved to: {fasta_path}")

# Save reasoning trace
reasoning_path = output_dir / "reasoning_trace.txt"
with open(reasoning_path, 'w') as f:
    f.write("AGENT REASONING TRACE\n")
    f.write("=" * 70 + "\n\n")
    for i, step in enumerate(reasoning_trace, 1):
        f.write(f"{i:2d}. {step}\n")

print(f"✓ Reasoning trace saved to: {reasoning_path}")

# Save summary statistics
summary_path = output_dir / "design_summary.csv"
summary.to_csv(summary_path, index=False)

print(f"✓ Summary statistics saved to: {summary_path}")
print()
print("All results exported!")

# %% [markdown]
# ## Conclusion
#
# This notebook demonstrates a **minimal working agent** for regulatory sequence design.
#
# **Key achievements:**
# 1. Agent autonomously selects and applies optimization tools
# 2. Complete transparency via reasoning traces
# 3. Integration with state-of-the-art genomic models (Decima)
# 4. Validation that designed sequences improve on baseline
#
# **Next steps:**
# 1. Add sophisticated spatiotemporal loss functions (Priority 3.5)
# 2. Expand to multi-agent systems
# 3. Validate designs experimentally
# 4. Write methods paper documenting agent architecture
#
# **Questions? Issues?**
# - Check documentation in `docs/`
# - Review code in `src/agenticcre/`
# - See architecture design in `core_architecture_design.md`
