#!/usr/bin/env python3
"""
Design a muscle enhancer for 14-19 hpf using the DesignAgent.

Target: Activate muscle (myotome, somite, adaxial cells) at 14-19 hpf
Off-targets: Minimize activity in brain, heart, neural tissues
"""

import sys
from pathlib import Path

# Add src to path
repo_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
from agenticcre.agents import DesignAgent

print("=" * 70)
print("MUSCLE ENHANCER DESIGN FOR 14-19 HPF")
print("=" * 70)
print()

# Task mapping based on Decima model inspection
# These are the row indices in the Decima prediction output (304 tasks)
task_indices = {
    # === MUSCLE-RELATED TISSUES (14-19 hpf) ===
    # 16 hpf
    'myotome_16hpf': 72,              # PRIMARY TARGET: Muscle tissue at 16 hpf
    'adaxial_cell_16hpf': 60,         # Muscle progenitor cells
    'somite_16hpf': 81,               # Somite (gives rise to muscle)

    # 14 hpf
    'somite_14hpf': 58,               # Somite at 14 hpf
    'paraxial_mesoderm_14hpf': 48,   # Paraxial mesoderm (gives rise to somite)
    'paraxial_mesoderm_16hpf': 78,   # Paraxial mesoderm at 16 hpf

    # === OFF-TARGET TISSUES (same time window) ===
    # Neural tissues
    'brain_16hpf': 61,
    'neural_tube_16hpf': 74,
    'spinal_cord_16hpf': 82,
    'neural_crest_14hpf': 43,
    'neural_crest_16hpf': 73,

    # Other organs
    'heart_16hpf': 67,
    'notochord_14hpf': 45,
    'notochord_16hpf': 75,

    # Epithelial tissues
    'ectodermal_cell_14hpf': 36,
    'ectodermal_cell_16hpf': 63,
}

print("Task mapping:")
print("  Muscle targets:")
for name, idx in task_indices.items():
    if 'myotome' in name or 'somite' in name or 'adaxial' in name or 'paraxial' in name:
        print(f"    {name:30s}: task {idx}")
print()
print("  Off-target tissues:")
for name, idx in task_indices.items():
    if 'myotome' not in name and 'somite' not in name and 'adaxial' not in name and 'paraxial' not in name:
        print(f"    {name:30s}: task {idx}")
print()

# Define target and off-target indices
# Strategy: Maximize muscle-specific tissues, minimize everything else

# PRIMARY TARGET: myotome (actual muscle tissue)
primary_target_indices = [
    task_indices['myotome_16hpf'],
]

# SECONDARY TARGETS: muscle progenitors and somites
# (Optional: include these if you want to also activate muscle progenitors)
secondary_target_indices = [
    task_indices['somite_16hpf'],
    task_indices['adaxial_cell_16hpf'],
]

# Combine for full target list
target_indices = primary_target_indices + secondary_target_indices

# OFF-TARGETS: All other tissues in 14-19 hpf window
# Select key off-targets to minimize
offtarget_indices = [
    task_indices['brain_16hpf'],
    task_indices['heart_16hpf'],
    task_indices['neural_tube_16hpf'],
    task_indices['neural_crest_16hpf'],
    task_indices['notochord_16hpf'],
]

print(f"Target task indices: {target_indices}")
print(f"Off-target task indices: {offtarget_indices}")
print()

# Create start sequence
# Option 1: Semi-random sequence with TATA box
def create_start_sequence(length: int = 200, seed: int = 42) -> str:
    """Create semi-random start sequence with TATA box."""
    np.random.seed(seed)
    nucs = ['A', 'T', 'C', 'G']
    seq_list = list(np.random.choice(nucs, size=length))

    # Insert TATA box at position 30
    tata_box = list('TATAAA')
    for i, nuc in enumerate(tata_box):
        if 30 + i < length:
            seq_list[30 + i] = nuc

    return ''.join(seq_list)

start_sequence = create_start_sequence(length=200, seed=42)

print(f"Start sequence: {len(start_sequence)} bp")
print(f"  First 60 bp: {start_sequence[:60]}")
print()

# Initialize agent
#
# IMPORTANT NOTE ON ORGANISM:
# ==========================
# organism='human' refers to the checkpoint name (Human_Decima_0), but this
# is actually a ZEBRAFISH model! The checkpoint was pretrained on human data,
# then fine-tuned on zebrafish single-cell atlas.
#
# What this means:
# - All 304 output tasks are ZEBRAFISH tissues (myotome, brain, heart, etc.)
# - Timepoints are ZEBRAFISH developmental stages (14hpf, 16hpf, 19hpf, etc.)
# - Designed sequences are for the ZEBRAFISH genome
# - Experimental validation should be done in ZEBRAFISH embryos
#
# Target organism: Zebrafish (Danio rerio) 🐟
# See _archive/docs-2026-12/reference/ORGANISM_NAMING_CLARIFICATION.md for full explanation.
#
print("Initializing DesignAgent...")
print("(Loading Decima model, this may take 30-60 seconds)")
print()

agent = DesignAgent(
    organism='human',  # Checkpoint selector (loads zebrafish-fine-tuned model)
    model='claude-sonnet-4'
)

print("✓ Agent initialized")
print(f"  Checkpoint: Human_Decima_0 (zebrafish-fine-tuned)")
print(f"  Target organism: Zebrafish (Danio rerio)")
print(f"  Output tasks: 304 zebrafish tissues at developmental stages")
print()

# Design enhancer using direct index-based loss
# We'll use the SimpleLoss class directly with indices
from agenticcre.design import SimpleLoss

print("Creating loss function...")
loss_fn = SimpleLoss(
    target_task_indices=target_indices,
    offtarget_task_indices=offtarget_indices,
    lambda_offtarget=0.5  # Weight for off-target penalty
)

print(f"✓ Loss function: {loss_fn}")
print()

# Predict baseline activity
print("Predicting baseline activity...")
baseline_predictions = agent.grelu_tools.predict_activity(start_sequence)
baseline_score = loss_fn(baseline_predictions)

print(f"✓ Baseline score: {baseline_score:.4f}")
print(f"  Target activities:")
for idx in target_indices:
    val = baseline_predictions[idx] if baseline_predictions.ndim == 1 else baseline_predictions[idx].mean()
    print(f"    Task {idx}: {val:.4f}")
print()

# Run optimization
print("=" * 70)
print("STARTING OPTIMIZATION")
print("=" * 70)
print()

print("Parameters:")
print(f"  Max iterations: 20")
print(f"  Method: ISM (in silico mutagenesis)")
print(f"  Off-target penalty: 0.5")
print()

print("This will take approximately 5-10 minutes...")
print()

optimization_result = agent.grelu_tools.optimize_sequence(
    start_sequence=start_sequence,
    objective_fn=loss_fn,
    max_iterations=20,  # Increase for production (50-100)
    verbose=True
)

designed_sequence = optimization_result['best_sequence']
optimized_score = optimization_result['best_score']

print()
print("=" * 70)
print("OPTIMIZATION COMPLETE")
print("=" * 70)
print()

# Validate designed sequence
print("Validating designed sequence...")
optimized_predictions = agent.grelu_tools.predict_activity(designed_sequence)
verified_score = loss_fn(optimized_predictions)

print(f"✓ Designed sequence validated")
print()

# Display results
print("=" * 70)
print("RESULTS")
print("=" * 70)
print()

print(f"Score improvement: {optimized_score - baseline_score:.4f}")
print(f"  Baseline:  {baseline_score:.4f}")
print(f"  Optimized: {optimized_score:.4f}")
print()

print("Target tissue activities:")
print(f"  {'Tissue':<30s} {'Baseline':>10s} {'Optimized':>10s} {'Change':>10s}")
print("  " + "-" * 65)

# Map indices back to names for display
index_to_name = {v: k for k, v in task_indices.items()}

for idx in target_indices:
    baseline_val = baseline_predictions[idx] if baseline_predictions.ndim == 1 else baseline_predictions[idx].mean()
    optimized_val = optimized_predictions[idx] if optimized_predictions.ndim == 1 else optimized_predictions[idx].mean()
    change = optimized_val - baseline_val

    tissue_name = index_to_name.get(idx, f"Task {idx}")
    print(f"  {tissue_name:<30s} {baseline_val:>10.4f} {optimized_val:>10.4f} {change:>+10.4f}")

print()
print("Off-target tissue activities:")
print(f"  {'Tissue':<30s} {'Baseline':>10s} {'Optimized':>10s} {'Change':>10s}")
print("  " + "-" * 65)

for idx in offtarget_indices:
    baseline_val = baseline_predictions[idx] if baseline_predictions.ndim == 1 else baseline_predictions[idx].mean()
    optimized_val = optimized_predictions[idx] if optimized_predictions.ndim == 1 else optimized_predictions[idx].mean()
    change = optimized_val - baseline_val

    tissue_name = index_to_name.get(idx, f"Task {idx}")
    print(f"  {tissue_name:<30s} {baseline_val:>10.4f} {optimized_val:>10.4f} {change:>+10.4f}")

print()

# Sequence changes
n_mutations = sum(s != d for s, d in zip(start_sequence, designed_sequence))
print(f"Sequence changes: {n_mutations} / {len(start_sequence)} bp ({n_mutations/len(start_sequence):.1%})")
print()

# Save results
output_dir = repo_root / "reports" / "muscle_promoters_gReLu"
output_dir.mkdir(exist_ok=True, parents=True)

# Save as FASTA
fasta_path = output_dir / "muscle_enhancer_14_19hpf.fasta"
with open(fasta_path, 'w') as f:
    f.write(">muscle_enhancer_14-19hpf_myotome\n")
    f.write(f"{designed_sequence}\n")
    f.write("\n")
    f.write(">start_sequence\n")
    f.write(f"{start_sequence}\n")

print(f"✓ Sequences saved to: {fasta_path}")

# Save detailed results
results_path = output_dir / "muscle_enhancer_results.txt"
with open(results_path, 'w') as f:
    f.write("MUSCLE ENHANCER DESIGN RESULTS\n")
    f.write("=" * 70 + "\n\n")

    f.write("Target: Muscle (myotome, somite, adaxial cells) at 14-19 hpf\n\n")

    f.write(f"Score improvement: {optimized_score - baseline_score:.4f}\n")
    f.write(f"  Baseline:  {baseline_score:.4f}\n")
    f.write(f"  Optimized: {optimized_score:.4f}\n\n")

    f.write(f"Mutations: {n_mutations} / {len(start_sequence)} bp\n\n")

    f.write("Target tissues:\n")
    for idx in target_indices:
        tissue_name = index_to_name.get(idx, f"Task {idx}")
        baseline_val = baseline_predictions[idx] if baseline_predictions.ndim == 1 else baseline_predictions[idx].mean()
        optimized_val = optimized_predictions[idx] if optimized_predictions.ndim == 1 else optimized_predictions[idx].mean()
        f.write(f"  {tissue_name}: {baseline_val:.4f} → {optimized_val:.4f}\n")

    f.write("\nOff-target tissues:\n")
    for idx in offtarget_indices:
        tissue_name = index_to_name.get(idx, f"Task {idx}")
        baseline_val = baseline_predictions[idx] if baseline_predictions.ndim == 1 else baseline_predictions[idx].mean()
        optimized_val = optimized_predictions[idx] if optimized_predictions.ndim == 1 else optimized_predictions[idx].mean()
        f.write(f"  {tissue_name}: {baseline_val:.4f} → {optimized_val:.4f}\n")

print(f"✓ Results saved to: {results_path}")

print()
print("=" * 70)
print("DESIGN COMPLETE!")
print("=" * 70)
print()
print("Next steps:")
print("1. Review the designed sequence in:", fasta_path)
print("2. Check detailed results in:", results_path)
print("3. Validate experimentally (e.g., reporter assay in zebrafish)")
print("4. Iterate with different parameters if needed")
