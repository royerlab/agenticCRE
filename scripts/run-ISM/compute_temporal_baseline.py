#!/usr/bin/env python3
"""
Compute the model's null temporal baseline for MHB expression.

Predicts MHB expression across all timepoints for N uniformly random
sequences, producing a baseline profile B(tp) that captures the
model's inherent temporal bias from training data cell abundance.

Output: baseline_mhb_temporal.json with mean/std MHB expression per timepoint.
The JSON key n_shuffles counts these random sequences. No sequence is
shuffled; the key keeps its old name for existing readers.
Requires GPU.
"""

import json, sys, time
import numpy as np
from pathlib import Path

repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

RESULTS = Path("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell")

DANIOCELL_CHECKPOINT_DIR = (
    "/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/"
    "daniocell_experiments_20260406_114453/"
    "pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
)

EBFP_SEQ = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAAC'
    'GGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCT'
    'GCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAG'
    'CCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGC'
    'ACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGA'
    'ACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTT'
    'CAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACA'
    'ATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTG'
    'CTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGT'
    'CCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

N_RANDOM = 20


def main():
    print("=" * 80)
    print("COMPUTING NULL TEMPORAL BASELINE FOR MHB")
    print("=" * 80)

    # Generate uniformly random sequences
    import grelu.sequence.utils
    print(f"\nGenerating {N_RANDOM} uniformly random sequences...", flush=True)
    random_seqs = []
    for i in range(N_RANDOM):
        seq = grelu.sequence.utils.generate_random_sequences(200, seed=i, output_format="strings")[0]
        random_seqs.append(seq)

    # Load model
    print("Loading DanioCell model...", flush=True)
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    tools = ZebrafishDecimaTools(
        checkpoint_dir=DANIOCELL_CHECKPOINT_DIR,
        genome='GRCz11',
        tss_location=("4", 29480218),
        window_size=524288, tss_offset=163840, device='cuda'
    )

    tools._load_model()
    task_df = tools.task_df
    ct_col = 'identity.super' if 'identity.super' in task_df.columns else 'cell_type'
    tp_col = 'stage.group' if 'stage.group' in task_df.columns else 'timepoint'

    all_tps = sorted(task_df[tp_col].unique(),
                     key=lambda s: float(s.split('-')[0]))

    # Predict all random sequences
    print(f"\nRunning {N_RANDOM} forward passes...", flush=True)
    all_preds = []
    for i, seq in enumerate(random_seqs):
        t0 = time.time()
        preds = tools.predict_activity(seq, cargo_seq=EBFP_SEQ)
        all_preds.append(preds)
        if i == 0:
            print(f"  Prediction shape: {preds.shape}, time: {time.time()-t0:.1f}s")
    all_preds = np.array(all_preds)  # (N_RANDOM, 1047)
    print(f"  All predictions: {all_preds.shape}")

    # Extract MHB expression at each timepoint
    baseline = {}
    print(f"\n{'Timepoint':>10s}  {'Mean MHB':>10s}  {'Std MHB':>10s}  {'Mean BG':>10s}  {'n_cells':>8s}")
    print("-" * 60)

    for tp in all_tps:
        mhb_mask = (task_df[ct_col] == 'midbrain-hindbrain boundary') & (task_df[tp_col] == tp)
        bg_mask = (task_df[ct_col] != 'midbrain-hindbrain boundary') & (task_df[tp_col] == tp)

        mhb_indices = task_df[mhb_mask].index.values
        bg_indices = task_df[bg_mask].index.values

        if len(mhb_indices) == 0:
            continue

        mhb_vals = all_preds[:, mhb_indices].mean(axis=1)  # (N_RANDOM,)
        bg_vals = all_preds[:, bg_indices].mean(axis=1)

        mhb_cells = int(task_df.loc[mhb_mask, 'n_cells'].values[0])

        baseline[tp] = {
            'mhb_mean': float(np.mean(mhb_vals)),
            'mhb_std': float(np.std(mhb_vals)),
            'bg_mean': float(np.mean(bg_vals)),
            'bg_std': float(np.std(bg_vals)),
            'n_cells': mhb_cells,
            'mhb_index': int(mhb_indices[0]),
        }

        print(f"{tp:>10s}  {np.mean(mhb_vals):>10.4f}  {np.std(mhb_vals):>10.4f}  "
              f"{np.mean(bg_vals):>10.4f}  {mhb_cells:>8d}")

    # Save
    output = {
        'n_shuffles': N_RANDOM,  # key kept for readers of the JSON
        'checkpoint': DANIOCELL_CHECKPOINT_DIR,
        'baseline_by_timepoint': baseline,
        'all_timepoints': all_tps,
    }

    out_path = RESULTS / "baseline_mhb_temporal.json"
    with open(out_path, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
