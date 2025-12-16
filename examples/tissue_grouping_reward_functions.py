#!/usr/bin/env python3
"""
Usage examples for tissue grouping reward functions.

This script demonstrates how to use validated zebrafish tissue groupings
(from data/celltype_tissue_groups_refined.json) to design reward functions
for regulatory sequence optimization.

Examples include:
1. Threshold-based clustering using tissue groups
2. Hierarchical penalty structures
3. Helper functions for group-aware operations

Usage:
    python examples/tissue_grouping_reward_functions.py
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple
import numpy as np


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def load_tissue_groups(json_path: str = 'data/celltype_tissue_groups_refined.json') -> Dict:
    """
    Load validated tissue groupings from JSON.

    Returns:
        Dict containing tissue_groups, metadata, and validation info
    """
    with open(json_path, 'r') as f:
        data = json.load(f)
    return data


def get_tissue_group(celltype_name: str, tissue_groups: Dict) -> str:
    """
    Find which tissue group a celltype belongs to.

    Args:
        celltype_name: Name of the celltype (e.g., 'myotome')
        tissue_groups: Dict of tissue groups from JSON

    Returns:
        Tissue group name (e.g., 'skeletal_muscle'), or None if not found
    """
    for group_name, group_info in tissue_groups.items():
        if celltype_name in group_info['celltypes']:
            return group_name
    return None


def get_celltype_hierarchy(celltype_name: str, tissue_groups: Dict) -> Dict:
    """
    Get hierarchical information for a celltype.

    Args:
        celltype_name: Name of the celltype
        tissue_groups: Dict of tissue groups from JSON

    Returns:
        Dict with keys: tissue_group, germ_layer, developmental_origin, group_id
    """
    for group_name, group_info in tissue_groups.items():
        if celltype_name in group_info['celltypes']:
            return {
                'tissue_group': group_name,
                'germ_layer': group_info['germ_layer'],
                'developmental_origin': group_info['developmental_origin'],
                'group_id': group_info['group_id']
            }
    return None


def get_similar_celltypes(target_celltype: str, tissue_groups: Dict) -> List[str]:
    """
    Get celltypes in the same tissue group as target.

    Args:
        target_celltype: Target celltype name
        tissue_groups: Dict of tissue groups from JSON

    Returns:
        List of celltype names in same tissue group
    """
    target_group = get_tissue_group(target_celltype, tissue_groups)
    if target_group is None:
        return []

    return tissue_groups[target_group]['celltypes']


def get_dissimilar_celltypes(target_celltype: str,
                              tissue_groups: Dict,
                              exclude_groups: List[str] = None) -> List[str]:
    """
    Get celltypes from dissimilar tissue groups.

    Args:
        target_celltype: Target celltype name
        tissue_groups: Dict of tissue groups from JSON
        exclude_groups: Optional list of group names to exclude (e.g., same germ layer)

    Returns:
        List of dissimilar celltype names
    """
    target_group = get_tissue_group(target_celltype, tissue_groups)

    dissimilar = []
    for group_name, group_info in tissue_groups.items():
        # Skip target's own group
        if group_name == target_group:
            continue

        # Skip excluded groups if specified
        if exclude_groups and group_name in exclude_groups:
            continue

        dissimilar.extend(group_info['celltypes'])

    return dissimilar


# ============================================================================
# EXAMPLE 1: THRESHOLD-BASED CLUSTERING REWARD
# ============================================================================

def threshold_based_reward(predictions: np.ndarray,
                           target_celltype: str,
                           all_celltypes: List[str],
                           tissue_groups: Dict,
                           lambda_similar: float = 0.1,
                           lambda_dissimilar: float = 1.0) -> float:
    """
    Threshold-based clustering reward using validated tissue groups.

    Instead of computing similarity thresholds, use biological groupings
    to define similar vs dissimilar celltypes.

    Args:
        predictions: Activity predictions for all celltypes (shape: [n_celltypes])
        target_celltype: Target celltype name (e.g., 'myotome')
        all_celltypes: List of all celltype names in order
        tissue_groups: Dict of tissue groups from JSON
        lambda_similar: Penalty weight for similar celltypes
        lambda_dissimilar: Penalty weight for dissimilar celltypes

    Returns:
        Reward value (higher is better)

    Example:
        >>> predictions = model.predict(sequence)  # shape: [154]
        >>> reward = threshold_based_reward(
        ...     predictions,
        ...     target_celltype='myotome',
        ...     all_celltypes=celltype_list,
        ...     tissue_groups=tissue_data['tissue_groups']
        ... )
    """
    # Get target activity
    target_idx = all_celltypes.index(target_celltype)
    target_activity = predictions[target_idx]

    # Get similar and dissimilar groups
    similar_celltypes = get_similar_celltypes(target_celltype, tissue_groups)
    dissimilar_celltypes = get_dissimilar_celltypes(target_celltype, tissue_groups)

    # Compute penalties
    similar_penalty = 0.0
    for ct in similar_celltypes:
        if ct != target_celltype and ct in all_celltypes:
            ct_idx = all_celltypes.index(ct)
            similar_penalty += predictions[ct_idx]

    similar_penalty /= max(len(similar_celltypes) - 1, 1)  # Average, exclude target

    dissimilar_penalty = 0.0
    for ct in dissimilar_celltypes:
        if ct in all_celltypes:
            ct_idx = all_celltypes.index(ct)
            dissimilar_penalty += predictions[ct_idx]

    dissimilar_penalty /= max(len(dissimilar_celltypes), 1)  # Average

    # Compute reward
    reward = target_activity - lambda_similar * similar_penalty - lambda_dissimilar * dissimilar_penalty

    return reward


# ============================================================================
# EXAMPLE 2: HIERARCHICAL PENALTY STRUCTURE
# ============================================================================

def hierarchical_distance(celltype_A: str,
                          celltype_B: str,
                          tissue_groups: Dict) -> int:
    """
    Compute distance in developmental hierarchy using validated groupings.

    Returns:
        0: Same celltype
        1: Same tissue group (e.g., both in skeletal_muscle)
        2: Same germ layer, different tissue (e.g., skeletal_muscle vs cardiac)
        3: Different germ layer (e.g., mesoderm vs ectoderm)
        4: Special cases (germline, extraembryonic)
    """
    if celltype_A == celltype_B:
        return 0

    info_A = get_celltype_hierarchy(celltype_A, tissue_groups)
    info_B = get_celltype_hierarchy(celltype_B, tissue_groups)

    if info_A is None or info_B is None:
        return 4  # Unknown

    # Same tissue group (closest related)
    if info_A['tissue_group'] == info_B['tissue_group']:
        return 1

    # Same germ layer, different tissue
    if info_A['germ_layer'] == info_B['germ_layer']:
        # Both have germ layers and they match
        if info_A['germ_layer'] != 'none (separate lineage)':
            return 2

    # Different germ layers
    if (info_A['germ_layer'] != info_B['germ_layer'] and
        info_A['germ_layer'] != 'none (separate lineage)' and
        info_B['germ_layer'] != 'none (separate lineage)'):
        return 3

    # Special cases (germline, etc.)
    return 4


def hierarchical_reward(predictions: np.ndarray,
                        target_celltype: str,
                        all_celltypes: List[str],
                        tissue_groups: Dict,
                        distance_weights: Dict[int, float] = None) -> float:
    """
    Reward based on validated developmental hierarchy.

    Penalty weights scale with hierarchical distance:
    - Distance 0 (same celltype): No penalty
    - Distance 1 (same tissue group): Low penalty (biologically similar)
    - Distance 2 (same germ layer): Medium penalty (related origin)
    - Distance 3 (different germ layer): High penalty (unrelated)
    - Distance 4 (special cases): Medium-high penalty

    Args:
        predictions: Activity predictions for all celltypes (shape: [n_celltypes])
        target_celltype: Target celltype name
        all_celltypes: List of all celltype names in order
        tissue_groups: Dict of tissue groups from JSON
        distance_weights: Optional custom weights for each distance level

    Returns:
        Reward value (higher is better)

    Example:
        >>> reward = hierarchical_reward(
        ...     predictions,
        ...     target_celltype='myotome',
        ...     all_celltypes=celltype_list,
        ...     tissue_groups=tissue_data['tissue_groups']
        ... )
    """
    # Default distance weights
    if distance_weights is None:
        distance_weights = {
            0: 0.0,   # Same celltype (no penalty)
            1: 0.1,   # Same tissue group (tiny penalty - biologically similar)
            2: 0.5,   # Same germ layer (medium penalty - related origin)
            3: 2.0,   # Different germ layer (high penalty - unrelated)
            4: 1.0,   # Special cases (medium-high penalty)
        }

    target_idx = all_celltypes.index(target_celltype)
    target_activity = predictions[target_idx]

    penalty = 0.0
    for idx, offtarget_celltype in enumerate(all_celltypes):
        if idx == target_idx:
            continue

        distance = hierarchical_distance(target_celltype, offtarget_celltype, tissue_groups)
        weight = distance_weights[distance]

        penalty += weight * predictions[idx]

    reward = target_activity - penalty
    return reward


# ============================================================================
# EXAMPLE 3: GERM LAYER-AWARE REWARD
# ============================================================================

def germ_layer_aware_reward(predictions: np.ndarray,
                             target_celltype: str,
                             all_celltypes: List[str],
                             tissue_groups: Dict,
                             lambda_same_tissue: float = 0.1,
                             lambda_same_germ_layer: float = 0.5,
                             lambda_different_germ_layer: float = 2.0) -> float:
    """
    Reward that explicitly penalizes based on germ layer relationships.

    Useful for broad tissue specificity (e.g., "mesoderm-specific" enhancer).

    Args:
        predictions: Activity predictions for all celltypes
        target_celltype: Target celltype name
        all_celltypes: List of all celltype names in order
        tissue_groups: Dict of tissue groups from JSON
        lambda_same_tissue: Penalty for same tissue group
        lambda_same_germ_layer: Penalty for same germ layer, different tissue
        lambda_different_germ_layer: Penalty for different germ layer

    Returns:
        Reward value

    Example:
        >>> # Design mesoderm-specific enhancer targeting myotome
        >>> reward = germ_layer_aware_reward(
        ...     predictions,
        ...     target_celltype='myotome',
        ...     all_celltypes=celltype_list,
        ...     tissue_groups=tissue_data['tissue_groups'],
        ...     lambda_same_germ_layer=0.2,  # Tolerate other mesoderm
        ...     lambda_different_germ_layer=5.0  # Strongly suppress ectoderm/endoderm
        ... )
    """
    target_idx = all_celltypes.index(target_celltype)
    target_activity = predictions[target_idx]
    target_info = get_celltype_hierarchy(target_celltype, tissue_groups)

    penalty = 0.0
    for idx, offtarget_celltype in enumerate(all_celltypes):
        if idx == target_idx:
            continue

        offtarget_info = get_celltype_hierarchy(offtarget_celltype, tissue_groups)

        if offtarget_info is None:
            continue

        # Determine penalty based on relationship
        if target_info['tissue_group'] == offtarget_info['tissue_group']:
            weight = lambda_same_tissue
        elif target_info['germ_layer'] == offtarget_info['germ_layer']:
            weight = lambda_same_germ_layer
        else:
            weight = lambda_different_germ_layer

        penalty += weight * predictions[idx]

    reward = target_activity - penalty
    return reward


# ============================================================================
# EXAMPLE 4: FINE-GRAINED MESODERMAL HIERARCHY
# ============================================================================

def fine_grained_mesoderm_reward(predictions: np.ndarray,
                                 target_celltype: str,
                                 all_celltypes: List[str],
                                 tissue_groups: Dict) -> float:
    """
    Use fine-grained hierarchy with mesodermal subgroups.

    Mesoderm subdivisions:
    - Paraxial: skeletal_muscle
    - Lateral plate: cardiac, blood_hematopoietic, vascular_endothelial, appendicular_mesenchyme
    - Intermediate: kidney_renal
    - Axial: notochord

    Args:
        predictions: Activity predictions for all celltypes
        target_celltype: Target celltype name (should be mesodermal)
        all_celltypes: List of all celltype names in order
        tissue_groups: Dict of tissue groups from JSON

    Returns:
        Reward value

    Example:
        >>> # Design paraxial mesoderm-specific enhancer
        >>> reward = fine_grained_mesoderm_reward(
        ...     predictions,
        ...     target_celltype='myotome',
        ...     all_celltypes=celltype_list,
        ...     tissue_groups=tissue_data['tissue_groups']
        ... )
        >>> # Low penalty for other paraxial (somite, adaxial)
        >>> # Medium penalty for lateral plate (cardiac, blood)
        >>> # High penalty for ectoderm/endoderm
    """
    # Mesodermal subdivisions
    MESODERMAL_SUBDIVISIONS = {
        'skeletal_muscle': 'paraxial',
        'cardiac': 'lateral_plate',
        'blood_hematopoietic': 'lateral_plate',
        'vascular_endothelial': 'lateral_plate',
        'appendicular_mesenchyme': 'lateral_plate',
        'kidney_renal': 'intermediate',
        'notochord': 'axial',
        'lateral_mesoderm': 'lateral_plate_progenitor'
    }

    target_idx = all_celltypes.index(target_celltype)
    target_activity = predictions[target_idx]
    target_info = get_celltype_hierarchy(target_celltype, tissue_groups)

    penalty = 0.0
    for idx, offtarget_celltype in enumerate(all_celltypes):
        if idx == target_idx:
            continue

        offtarget_info = get_celltype_hierarchy(offtarget_celltype, tissue_groups)

        if offtarget_info is None:
            weight = 1.0
        # Determine distance and weight
        elif target_info['tissue_group'] == offtarget_info['tissue_group']:
            weight = 0.1  # Same tissue group

        elif (target_info['germ_layer'] == 'mesoderm' and
              offtarget_info['germ_layer'] == 'mesoderm'):
            # Both mesoderm - check subdivision
            target_subdiv = MESODERMAL_SUBDIVISIONS.get(target_info['tissue_group'])
            offtarget_subdiv = MESODERMAL_SUBDIVISIONS.get(offtarget_info['tissue_group'])

            if target_subdiv == offtarget_subdiv:
                weight = 0.3  # Same mesodermal subdivision
            else:
                weight = 0.7  # Different mesodermal subdivision

        elif target_info['germ_layer'] == offtarget_info['germ_layer']:
            weight = 0.5  # Same germ layer (ectoderm or endoderm)

        else:
            weight = 2.0  # Different germ layer

        penalty += weight * predictions[idx]

    reward = target_activity - penalty
    return reward


# ============================================================================
# DEMONSTRATION
# ============================================================================

def demonstrate_usage():
    """
    Demonstrate usage of tissue grouping reward functions.
    """
    print("="*70)
    print("TISSUE GROUPING REWARD FUNCTIONS - USAGE DEMONSTRATION")
    print("="*70)
    print()

    # Load tissue groups
    print("1. Loading validated tissue groupings...")
    tissue_data = load_tissue_groups()
    tissue_groups = tissue_data['tissue_groups']
    print(f"   ✓ Loaded {len(tissue_groups)} tissue groups")
    print(f"   ✓ Total celltypes: {tissue_data['metadata']['n_celltypes']}")
    print()

    # Example: Targeting myotome
    target = 'myotome'
    print(f"2. Example target: {target}")
    print()

    # Get hierarchical info
    target_info = get_celltype_hierarchy(target, tissue_groups)
    print(f"   Tissue group: {target_info['tissue_group']}")
    print(f"   Germ layer: {target_info['germ_layer']}")
    print(f"   Origin: {target_info['developmental_origin']}")
    print()

    # Get similar celltypes
    similar = get_similar_celltypes(target, tissue_groups)
    print(f"3. Similar celltypes (same tissue group): n={len(similar)}")
    print(f"   {', '.join(similar[:5])}...")
    print()

    # Get dissimilar celltypes
    dissimilar = get_dissimilar_celltypes(target, tissue_groups)
    print(f"4. Dissimilar celltypes (different tissue groups): n={len(dissimilar)}")
    print(f"   Example dissimilar: {', '.join(dissimilar[:5])}...")
    print()

    # Demonstrate hierarchical distances
    print("5. Hierarchical distances from myotome:")
    test_celltypes = [
        ('myotome', 'Target itself'),
        ('somite', 'Same tissue group'),
        ('cardiac muscle', 'Same germ layer, different tissue (!)'),
        ('brain', 'Different germ layer'),
    ]

    for ct, description in test_celltypes:
        dist = hierarchical_distance(target, ct, tissue_groups)
        print(f"   {ct:20s} → distance={dist} ({description})")

    print()

    # Simulate predictions and compute rewards
    print("6. Simulated reward computation:")
    print()

    # Create mock predictions
    n_celltypes = tissue_data['metadata']['n_celltypes']
    all_celltypes = []
    for group_info in tissue_groups.values():
        all_celltypes.extend(group_info['celltypes'])

    # Mock predictions: high for target, medium for similar, low for dissimilar
    predictions = np.zeros(n_celltypes)
    target_idx = all_celltypes.index(target)
    predictions[target_idx] = 0.9  # High target activity

    # Medium activity for similar celltypes
    for ct in similar:
        if ct != target:
            ct_idx = all_celltypes.index(ct)
            predictions[ct_idx] = 0.3

    # Low activity for dissimilar
    for ct in dissimilar[:10]:
        ct_idx = all_celltypes.index(ct)
        predictions[ct_idx] = 0.1

    # Compute rewards with different methods
    reward_threshold = threshold_based_reward(
        predictions, target, all_celltypes, tissue_groups
    )
    print(f"   Threshold-based reward: {reward_threshold:.4f}")

    reward_hierarchical = hierarchical_reward(
        predictions, target, all_celltypes, tissue_groups
    )
    print(f"   Hierarchical reward: {reward_hierarchical:.4f}")

    reward_germ_layer = germ_layer_aware_reward(
        predictions, target, all_celltypes, tissue_groups
    )
    print(f"   Germ layer-aware reward: {reward_germ_layer:.4f}")

    reward_mesoderm = fine_grained_mesoderm_reward(
        predictions, target, all_celltypes, tissue_groups
    )
    print(f"   Fine-grained mesoderm reward: {reward_mesoderm:.4f}")

    print()
    print("="*70)
    print("✓ Demonstration complete!")
    print()
    print("Next steps:")
    print("  1. Integrate these functions into your optimization loop")
    print("  2. Tune lambda parameters for your specific design goals")
    print("  3. Compare performance against similarity-weighted baseline")
    print("="*70)


if __name__ == '__main__':
    demonstrate_usage()
