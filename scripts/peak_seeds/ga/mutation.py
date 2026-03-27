"""Mutation operators for the GA."""

import random
from typing import Optional

BASES = "ACGT"


def point_mutation(sequence: str, rate: float = 0.01, rng: Optional[random.Random] = None) -> str:
    """Apply point mutations at a given per-position rate.

    Each position independently mutates with probability `rate`.
    Mutated positions are replaced with a uniformly random different base.
    """
    if rng is None:
        rng = random.Random()

    seq_list = list(sequence)
    for i in range(len(seq_list)):
        if rng.random() < rate:
            current = seq_list[i]
            alternatives = [b for b in BASES if b != current]
            seq_list[i] = rng.choice(alternatives)

    return "".join(seq_list)


def block_shuffle(sequence: str, block_size: int = 20, n_swaps: int = 1,
                  rng: Optional[random.Random] = None) -> str:
    """Swap random blocks within the sequence.

    Selects `n_swaps` pairs of non-overlapping blocks and swaps them.
    Useful for exploring different spatial arrangements of motifs.
    """
    if rng is None:
        rng = random.Random()

    seq_list = list(sequence)
    seq_len = len(seq_list)

    for _ in range(n_swaps):
        if seq_len < 2 * block_size:
            break

        # Pick two non-overlapping blocks
        max_start = seq_len - block_size
        pos1 = rng.randint(0, max_start)
        # Ensure non-overlapping
        attempts = 0
        while attempts < 50:
            pos2 = rng.randint(0, max_start)
            if abs(pos1 - pos2) >= block_size:
                break
            attempts += 1
        else:
            continue

        # Swap blocks
        block1 = seq_list[pos1:pos1 + block_size]
        block2 = seq_list[pos2:pos2 + block_size]
        seq_list[pos1:pos1 + block_size] = block2
        seq_list[pos2:pos2 + block_size] = block1

    return "".join(seq_list)


def motif_preserving_mutation(
    sequence: str,
    motif_positions: list,
    rate: float = 0.02,
    rng: Optional[random.Random] = None,
) -> str:
    """Point mutation that avoids positions within known motif instances.

    motif_positions: list of (start, end) tuples marking motif locations.
    Positions inside motifs are never mutated.
    """
    if rng is None:
        rng = random.Random()

    # Build protected position set
    protected = set()
    for start, end in motif_positions:
        for pos in range(start, end):
            if 0 <= pos < len(sequence):
                protected.add(pos)

    seq_list = list(sequence)
    for i in range(len(seq_list)):
        if i in protected:
            continue
        if rng.random() < rate:
            current = seq_list[i]
            alternatives = [b for b in BASES if b != current]
            seq_list[i] = rng.choice(alternatives)

    return "".join(seq_list)
