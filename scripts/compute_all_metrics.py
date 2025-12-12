#!/usr/bin/env python3
"""
Compute specificity metrics for all 25 celltypes.

For each celltype, computes 5 metrics comparing simple vs similarity-weighted approaches:
1. Selectivity Index (SI): target_final / mean(offtarget_finals)
2. Fold-Change Selectivity (FCS): target_FC / mean(offtarget_FCs)
3. Similarity-Weighted Specificity Score (SWSS): target - weighted_mean(offtargets)
4. Similarity-Activity Correlation (r): pearson(similarity, activity)
5. Dissimilar Suppression Ratio: most_dissimilar_activity(weighted) / most_dissimilar_activity(simple)

Usage:
    python scripts/compute_all_metrics.py
"""

import sys
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
import pandas as pd
from scipy.stats import pearsonr
from typing import Dict, List, Tuple

# Configuration
OUTPUT_BASE = repo_root / "results" / "directed_evo_celltypes_16hpf"
SIMILARITY_MATRIX_FILE = repo_root / "data" / "similarities" / "expression_pearson.csv"

# All celltypes at 16hpf
CELLTYPES = [
    "adaxial cell", "brain", "common myeloid progenitor", "ectodermal cell",
    "floor plate", "hatching gland cell", "head mesenchyme", "heart",
    "hematopoietic system", "lateral mesoderm", "lens placode",
    "midbrain hindbrain boundary", "myotome", "neural crest", "neural tube",
    "notochord", "optic vesicle", "otic placode", "paraxial mesoderm",
    "periderm", "pronephros", "somite", "spinal cord neural tube",
    "telencephalon", "trigeminal placode"
]

# Celltype name mappings for similarity matrix
CELLTYPE_NAME_MAPPING = {
    "adaxial cell": "Adaxial_Cells",
    "brain": "Neural_Anterior",
    "somite": "Somites",
    "myotome": "Muscle",
    "paraxial mesoderm": "PSM",
    "lateral mesoderm": "Lateral_Mesoderm",
    "neural crest": "Neural_Crest",
    "notochord": "Notochord",
}

SIMILARITY_POWER = 2.0  # Same as used in loss function


def sanitize_celltype(celltype: str) -> str:
    """Convert celltype to filesystem-safe name."""
    return celltype.replace(" ", "_").replace("/", "_")


def load_data():
    """Load consolidated results and similarity matrix."""
    simple_file = OUTPUT_BASE / "all_celltypes_simple_results.csv"
    weighted_file = OUTPUT_BASE / "all_celltypes_weighted_results.csv"
    trajectories_file = OUTPUT_BASE / "all_celltypes_trajectories.csv"

    simple_df = pd.read_csv(simple_file)
    weighted_df = pd.read_csv(weighted_file)
    traj_df = pd.read_csv(trajectories_file)

    # Load similarity matrix
    try:
        sim_matrix = pd.read_csv(SIMILARITY_MATRIX_FILE, index_col=0)
    except:
        sim_matrix = None

    return simple_df, weighted_df, traj_df, sim_matrix


def get_final_activities(df: pd.DataFrame, target_celltype: str, all_celltypes: List[str]) -> Dict[str, float]:
    """Extract final activities for all celltypes from results dataframe."""
    row = df[df['target_celltype'] == target_celltype]
    if len(row) == 0:
        return {}

    activities = {}
    for ct in all_celltypes:
        col_name = f"activity_{sanitize_celltype(ct)}_final"
        if col_name in row.columns:
            activities[ct] = row[col_name].values[0]

    return activities


def get_initial_and_final_activities(
    traj_df: pd.DataFrame,
    target_celltype: str,
    approach: str,
    all_celltypes: List[str]
) -> Tuple[Dict[str, float], Dict[str, float]]:
    """Extract initial and final activities from trajectories."""
    subset = traj_df[
        (traj_df['target_celltype'] == target_celltype) &
        (traj_df['approach'] == approach)
    ]

    if len(subset) == 0:
        return {}, {}

    # Get first and last rounds
    initial_row = subset[subset['round'] == 0]
    final_row = subset[subset['round'] == subset['round'].max()]

    initial_activities = {}
    final_activities = {}

    for ct in all_celltypes:
        if ct in initial_row.columns:
            initial_activities[ct] = initial_row[ct].values[0]
        if ct in final_row.columns:
            final_activities[ct] = final_row[ct].values[0]

    return initial_activities, final_activities


def compute_selectivity_index(
    target_activity: float,
    offtarget_activities: List[float]
) -> float:
    """Metric 1: Selectivity Index (SI)."""
    if len(offtarget_activities) == 0:
        return np.nan
    mean_offtarget = np.mean(offtarget_activities)
    if mean_offtarget == 0:
        return np.nan
    return target_activity / mean_offtarget


def compute_fold_change_selectivity(
    target_initial: float,
    target_final: float,
    offtarget_initials: List[float],
    offtarget_finals: List[float]
) -> float:
    """Metric 2: Fold-Change Selectivity (FCS)."""
    if target_initial == 0 or len(offtarget_initials) == 0:
        return np.nan

    target_fc = target_final / target_initial

    offtarget_fcs = []
    for init, final in zip(offtarget_initials, offtarget_finals):
        if init > 0:
            offtarget_fcs.append(final / init)

    if len(offtarget_fcs) == 0:
        return np.nan

    mean_offtarget_fc = np.mean(offtarget_fcs)
    if mean_offtarget_fc == 0:
        return np.nan

    return target_fc / mean_offtarget_fc


def compute_similarity_weighted_score(
    target_activity: float,
    offtarget_activities: Dict[str, float],
    target_celltype: str,
    sim_matrix: pd.DataFrame,
    power: float = 2.0
) -> float:
    """Metric 3: Similarity-Weighted Specificity Score (SWSS)."""
    if sim_matrix is None:
        return np.nan

    target_mapped = CELLTYPE_NAME_MAPPING.get(target_celltype)
    if target_mapped is None or target_mapped not in sim_matrix.index:
        return np.nan

    # Compute weights
    weighted_sum = 0.0
    weight_total = 0.0

    for ct, activity in offtarget_activities.items():
        ct_mapped = CELLTYPE_NAME_MAPPING.get(ct)
        if ct_mapped and ct_mapped in sim_matrix.columns:
            similarity = sim_matrix.loc[target_mapped, ct_mapped]
            dissimilarity = 1.0 - similarity
            weight = dissimilarity ** power

            weighted_sum += weight * activity
            weight_total += weight

    if weight_total == 0:
        return np.nan

    weighted_mean = weighted_sum / weight_total
    return target_activity - weighted_mean


def compute_similarity_activity_correlation(
    final_activities: Dict[str, float],
    target_celltype: str,
    sim_matrix: pd.DataFrame
) -> Tuple[float, float]:
    """Metric 4: Similarity-Activity Correlation."""
    if sim_matrix is None:
        return np.nan, np.nan

    target_mapped = CELLTYPE_NAME_MAPPING.get(target_celltype)
    if target_mapped is None or target_mapped not in sim_matrix.index:
        return np.nan, np.nan

    similarities = []
    activities = []

    for ct, activity in final_activities.items():
        if ct == target_celltype:
            continue
        ct_mapped = CELLTYPE_NAME_MAPPING.get(ct)
        if ct_mapped and ct_mapped in sim_matrix.columns:
            similarity = sim_matrix.loc[target_mapped, ct_mapped]
            similarities.append(similarity)
            activities.append(activity)

    if len(similarities) < 3:  # Need at least 3 points
        return np.nan, np.nan

    try:
        r, p = pearsonr(similarities, activities)
        return r, p
    except:
        return np.nan, np.nan


def find_most_dissimilar_celltype(
    target_celltype: str,
    all_celltypes: List[str],
    sim_matrix: pd.DataFrame
) -> str:
    """Find most dissimilar off-target celltype."""
    if sim_matrix is None:
        # Default: brain for muscle, myotome for brain
        if target_celltype == "myotome":
            return "brain"
        else:
            return "myotome"

    target_mapped = CELLTYPE_NAME_MAPPING.get(target_celltype)
    if target_mapped is None or target_mapped not in sim_matrix.index:
        return "brain"  # Default

    min_similarity = 1.0
    most_dissimilar = None

    for ct in all_celltypes:
        if ct == target_celltype:
            continue
        ct_mapped = CELLTYPE_NAME_MAPPING.get(ct)
        if ct_mapped and ct_mapped in sim_matrix.columns:
            similarity = sim_matrix.loc[target_mapped, ct_mapped]
            if similarity < min_similarity:
                min_similarity = similarity
                most_dissimilar = ct

    return most_dissimilar if most_dissimilar else "brain"


def compute_dissimilar_suppression_ratio(
    simple_activities: Dict[str, float],
    weighted_activities: Dict[str, float],
    target_celltype: str,
    sim_matrix: pd.DataFrame
) -> Tuple[float, str]:
    """Metric 5: Dissimilar Off-Target Suppression Ratio."""
    # Find most dissimilar celltype
    dissimilar_ct = find_most_dissimilar_celltype(
        target_celltype,
        list(simple_activities.keys()),
        sim_matrix
    )

    simple_activity = simple_activities.get(dissimilar_ct, np.nan)
    weighted_activity = weighted_activities.get(dissimilar_ct, np.nan)

    if np.isnan(simple_activity) or simple_activity == 0:
        return np.nan, dissimilar_ct

    ratio = weighted_activity / simple_activity
    return ratio, dissimilar_ct


def compute_metrics_for_celltype(
    target_celltype: str,
    simple_df: pd.DataFrame,
    weighted_df: pd.DataFrame,
    traj_df: pd.DataFrame,
    sim_matrix: pd.DataFrame
) -> Dict:
    """Compute all metrics for one celltype."""

    print(f"  Computing {target_celltype}...")

    result = {"target_celltype": target_celltype}

    # Get initial and final activities
    simple_initial, simple_final = get_initial_and_final_activities(
        traj_df, target_celltype, "simple", CELLTYPES
    )
    weighted_initial, weighted_final = get_initial_and_final_activities(
        traj_df, target_celltype, "weighted", CELLTYPES
    )

    # Separate target from off-targets
    simple_target_initial = simple_initial.get(target_celltype, np.nan)
    simple_target_final = simple_final.get(target_celltype, np.nan)
    weighted_target_initial = weighted_initial.get(target_celltype, np.nan)
    weighted_target_final = weighted_final.get(target_celltype, np.nan)

    simple_offtarget_initials = [v for k, v in simple_initial.items() if k != target_celltype]
    simple_offtarget_finals = [v for k, v in simple_final.items() if k != target_celltype]
    weighted_offtarget_initials = [v for k, v in weighted_initial.items() if k != target_celltype]
    weighted_offtarget_finals = [v for k, v in weighted_final.items() if k != target_celltype]

    # Metric 1: Selectivity Index
    si_simple = compute_selectivity_index(simple_target_final, simple_offtarget_finals)
    si_weighted = compute_selectivity_index(weighted_target_final, weighted_offtarget_finals)
    si_improvement = ((si_weighted - si_simple) / si_simple * 100) if not np.isnan(si_simple) and si_simple != 0 else np.nan

    result.update({
        "SI_simple": si_simple,
        "SI_weighted": si_weighted,
        "SI_improvement_pct": si_improvement
    })

    # Metric 2: Fold-Change Selectivity
    fcs_simple = compute_fold_change_selectivity(
        simple_target_initial, simple_target_final,
        simple_offtarget_initials, simple_offtarget_finals
    )
    fcs_weighted = compute_fold_change_selectivity(
        weighted_target_initial, weighted_target_final,
        weighted_offtarget_initials, weighted_offtarget_finals
    )
    fcs_improvement = ((fcs_weighted - fcs_simple) / fcs_simple * 100) if not np.isnan(fcs_simple) and fcs_simple != 0 else np.nan

    result.update({
        "FCS_simple": fcs_simple,
        "FCS_weighted": fcs_weighted,
        "FCS_improvement_pct": fcs_improvement
    })

    # Metric 3: SWSS
    simple_offtarget_dict = {k: v for k, v in simple_final.items() if k != target_celltype}
    weighted_offtarget_dict = {k: v for k, v in weighted_final.items() if k != target_celltype}

    swss_simple = compute_similarity_weighted_score(
        simple_target_final, simple_offtarget_dict, target_celltype, sim_matrix, SIMILARITY_POWER
    )
    swss_weighted = compute_similarity_weighted_score(
        weighted_target_final, weighted_offtarget_dict, target_celltype, sim_matrix, SIMILARITY_POWER
    )
    swss_improvement = ((swss_weighted - swss_simple) / abs(swss_simple) * 100) if not np.isnan(swss_simple) and swss_simple != 0 else np.nan

    result.update({
        "SWSS_simple": swss_simple,
        "SWSS_weighted": swss_weighted,
        "SWSS_improvement_pct": swss_improvement
    })

    # Metric 4: Correlation
    corr_simple, p_simple = compute_similarity_activity_correlation(simple_final, target_celltype, sim_matrix)
    corr_weighted, p_weighted = compute_similarity_activity_correlation(weighted_final, target_celltype, sim_matrix)

    result.update({
        "corr_simple": corr_simple,
        "corr_p_simple": p_simple,
        "corr_weighted": corr_weighted,
        "corr_p_weighted": p_weighted
    })

    # Metric 5: Dissimilar suppression ratio
    dissimilar_ratio, dissimilar_ct = compute_dissimilar_suppression_ratio(
        simple_final, weighted_final, target_celltype, sim_matrix
    )

    result.update({
        "dissimilar_ratio": dissimilar_ratio,
        "dissimilar_celltype": dissimilar_ct
    })

    # Determine winner
    if not np.isnan(fcs_improvement):
        if fcs_improvement > 1.0:
            winner = "weighted"
        elif fcs_improvement < -1.0:
            winner = "simple"
        else:
            winner = "tie"
    else:
        winner = "unknown"

    result["winner"] = winner

    return result


def main():
    print("=" * 80)
    print("COMPUTE SPECIFICITY METRICS")
    print("=" * 80)
    print()

    # Load data
    print("Loading data...")
    try:
        simple_df, weighted_df, traj_df, sim_matrix = load_data()
        print(f"  ✓ Simple results: {len(simple_df)} celltypes")
        print(f"  ✓ Weighted results: {len(weighted_df)} celltypes")
        print(f"  ✓ Trajectories: {len(traj_df)} rows")
        if sim_matrix is not None:
            print(f"  ✓ Similarity matrix: {sim_matrix.shape}")
        else:
            print(f"  ⚠ Similarity matrix not available (some metrics will be NA)")
        print()
    except Exception as e:
        print(f"  ✗ Error loading data: {e}")
        sys.exit(1)

    # Compute metrics for all celltypes
    print(f"Computing metrics for {len(CELLTYPES)} celltypes...")
    print()

    results = []
    for celltype in CELLTYPES:
        try:
            result = compute_metrics_for_celltype(
                celltype, simple_df, weighted_df, traj_df, sim_matrix
            )
            results.append(result)
        except Exception as e:
            print(f"    ✗ Error: {e}")

    # Create dataframe
    metrics_df = pd.DataFrame(results)

    # Save
    output_file = OUTPUT_BASE / "all_celltypes_metrics.csv"
    metrics_df.to_csv(output_file, index=False)

    print()
    print(f"✓ Saved metrics: {output_file}")
    print(f"  {len(metrics_df)} rows × {len(metrics_df.columns)} columns")
    print()

    # Summary statistics
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print()

    winners = metrics_df['winner'].value_counts()
    print("Winner by celltype:")
    for winner, count in winners.items():
        print(f"  {winner:10s}: {count:2d} ({100*count/len(metrics_df):.1f}%)")
    print()

    print("FCS improvement statistics:")
    valid_fcs = metrics_df['FCS_improvement_pct'].dropna()
    if len(valid_fcs) > 0:
        print(f"  Mean:   {valid_fcs.mean():+.2f}%")
        print(f"  Median: {valid_fcs.median():+.2f}%")
        print(f"  Min:    {valid_fcs.min():+.2f}%")
        print(f"  Max:    {valid_fcs.max():+.2f}%")
    print()

    print("=" * 80)
    print()


if __name__ == "__main__":
    main()
