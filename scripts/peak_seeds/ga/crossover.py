"""Crossover operators for the GA, including motif-aware crossover."""

import random
from typing import List, Optional, Tuple

import numpy as np


def uniform_crossover(
    parent1: str, parent2: str, rate: float = 0.5,
    rng: Optional[random.Random] = None,
) -> Tuple[str, str]:
    """Uniform crossover: each position independently chosen from one parent."""
    if rng is None:
        rng = random.Random()

    child1 = []
    child2 = []
    for a, b in zip(parent1, parent2):
        if rng.random() < rate:
            child1.append(b)
            child2.append(a)
        else:
            child1.append(a)
            child2.append(b)

    return "".join(child1), "".join(child2)


def single_point_crossover(
    parent1: str, parent2: str,
    rng: Optional[random.Random] = None,
) -> Tuple[str, str]:
    """Single-point crossover at a random position."""
    if rng is None:
        rng = random.Random()

    point = rng.randint(1, len(parent1) - 1)
    child1 = parent1[:point] + parent2[point:]
    child2 = parent2[:point] + parent1[point:]
    return child1, child2


def motif_aware_crossover(
    parent1: str,
    parent2: str,
    motifs1: List[Tuple[int, int, str]],
    motifs2: List[Tuple[int, int, str]],
    flank: int = 5,
    rng: Optional[random.Random] = None,
) -> str:
    """Motif-aware crossover that preserves intact motif modules.

    Each motif is defined as (start, end, name). A "module" is the motif
    plus `flank` bp on each side.

    Strategy:
    1. Build a scaffold from parent1.
    2. For each motif in parent2, randomly decide whether to import it.
    3. Imported motifs (with flanking) replace the corresponding region
       in the scaffold, preserving the motif's sequence context.

    Returns a single child.
    """
    if rng is None:
        rng = random.Random()

    seq_len = len(parent1)
    child = list(parent1)  # scaffold from parent1

    # Build modules from parent2
    modules2 = []
    for start, end, name in motifs2:
        mod_start = max(0, start - flank)
        mod_end = min(seq_len, end + flank)
        module_seq = parent2[mod_start:mod_end]
        modules2.append((mod_start, mod_end, module_seq, name))

    # Protected regions from parent1 motifs
    protected1 = set()
    for start, end, _ in motifs1:
        for pos in range(max(0, start - flank), min(seq_len, end + flank)):
            protected1.add(pos)

    # Import modules from parent2 with 50% probability each
    for mod_start, mod_end, module_seq, name in modules2:
        if rng.random() < 0.5:
            continue

        # Check if this module overlaps with protected parent1 motifs
        module_positions = set(range(mod_start, mod_end))
        overlap = module_positions & protected1

        # If >50% overlap with parent1 motifs, skip to preserve parent1 context
        if len(overlap) > 0.5 * len(module_positions):
            continue

        # Insert module from parent2
        for i, pos in enumerate(range(mod_start, mod_end)):
            if i < len(module_seq):
                child[pos] = module_seq[i]

    return "".join(child)


def scan_motifs_simple(
    sequence: str,
    pwm_dict: dict,
    threshold: float = 0.8,
) -> List[Tuple[int, int, str]]:
    """Simple PWM motif scanning for crossover.

    pwm_dict: {motif_name: numpy array of shape (motif_len, 4)}
              Column order: A, C, G, T

    Returns list of (start, end, motif_name) tuples.
    """
    base_to_idx = {"A": 0, "C": 1, "G": 2, "T": 3}
    seq_len = len(sequence)
    hits = []

    for motif_name, pwm in pwm_dict.items():
        motif_len = pwm.shape[0]
        max_score = pwm.max(axis=1).sum()

        if max_score == 0:
            continue

        for i in range(seq_len - motif_len + 1):
            score = 0.0
            for j in range(motif_len):
                base = sequence[i + j]
                idx = base_to_idx.get(base, -1)
                if idx >= 0:
                    score += pwm[j, idx]

            if score / max_score >= threshold:
                hits.append((i, i + motif_len, motif_name))

    return hits


def load_cisbp_motifs(motif_factors_csv: str) -> dict:
    """Load CisBP motif consensus sequences and convert to simple PWMs.

    This creates binary PWMs from consensus sequences (IUPAC codes).
    For a proper implementation, load actual PWM files from CisBP.
    """
    import pandas as pd

    df = pd.read_csv(motif_factors_csv)
    pwm_dict = {}

    # IUPAC code to base possibilities
    iupac = {
        "A": [1, 0, 0, 0], "C": [0, 1, 0, 0],
        "G": [0, 0, 1, 0], "T": [0, 0, 0, 1],
        "R": [1, 0, 1, 0], "Y": [0, 1, 0, 1],
        "S": [0, 1, 1, 0], "W": [1, 0, 0, 1],
        "K": [0, 0, 1, 1], "M": [1, 1, 0, 0],
        "B": [0, 1, 1, 1], "D": [1, 0, 1, 1],
        "H": [1, 1, 0, 1], "V": [1, 1, 1, 0],
        "N": [1, 1, 1, 1],
    }

    for _, row in df.iterrows():
        motif_name = str(row.get("motif", row.get("direct", "")))
        consensus = str(row.get("consensus", ""))
        if not consensus or consensus == "nan":
            continue

        pwm = []
        for base in consensus.upper():
            if base in iupac:
                pwm.append(iupac[base])
            else:
                pwm.append([0.25, 0.25, 0.25, 0.25])

        if len(pwm) >= 6:  # minimum motif length
            pwm_dict[motif_name] = np.array(pwm, dtype=np.float32)

    return pwm_dict
