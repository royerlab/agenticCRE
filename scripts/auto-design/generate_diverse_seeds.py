#!/usr/bin/env python3
"""
generate_diverse_seeds.py — Diversity-checked random seed generator for AutoDesign.

Generates N random 200bp DNA sequences, rejecting any candidate whose Hamming
distance to all existing seeds in the pool is below a threshold. This ensures
broad coverage of sequence space for Phase 1 parallel screening.

Usage:
    python generate_diverse_seeds.py --n-seeds 20 --output seeds.fasta
    python generate_diverse_seeds.py --n-seeds 20 --min-hamming 60 --output seeds.fasta

    # Include endogenous seeds from a JSON file
    python generate_diverse_seeds.py --n-seeds 20 --endogenous endogenous_seeds.json --output seeds.fasta
"""

import argparse
import json
import sys
import numpy as np
from pathlib import Path


def hamming_distance(s1: str, s2: str) -> int:
    """Compute Hamming distance between two equal-length strings."""
    assert len(s1) == len(s2), f"Lengths differ: {len(s1)} vs {len(s2)}"
    return sum(c1 != c2 for c1, c2 in zip(s1, s2))


def generate_random_sequence(rng: np.random.RandomState, length: int = 200) -> str:
    """Generate a random DNA sequence of given length."""
    bases = np.array(['A', 'T', 'G', 'C'])
    return ''.join(rng.choice(bases, size=length))


def generate_diverse_seeds(
    n_seeds: int = 20,
    seq_length: int = 200,
    min_hamming: int = 60,
    max_attempts_per_seed: int = 1000,
    existing_sequences: list[str] | None = None,
    seed: int = 42,
    verbose: bool = True,
) -> list[dict]:
    """Generate N diverse random DNA sequences.

    Each candidate is rejected if its Hamming distance to any existing seed
    in the pool is below `min_hamming`. Default threshold: 60bp (30% of 200bp),
    ensuring seeds are at least 70% divergent.

    Args:
        n_seeds: Number of random seeds to generate.
        seq_length: Length of each sequence (default: 200).
        min_hamming: Minimum Hamming distance to all pool members (default: 60).
        max_attempts_per_seed: Max random draws before giving up on a seed.
        existing_sequences: Pre-existing sequences to include in the diversity pool
                           (e.g., endogenous TSS windows). These are NOT re-generated
                           but candidates must be diverse relative to them.
        seed: Random seed for reproducibility.
        verbose: Print progress.

    Returns:
        List of dicts: [{"id": "seed_001", "sequence": "ATCG...", "source": "random"}]
        Includes existing_sequences (source="endogenous") if provided.
    """
    rng = np.random.RandomState(seed)
    pool = []  # List of (id, sequence, source)

    # Add existing sequences to pool (they're pre-accepted)
    if existing_sequences:
        for i, seq in enumerate(existing_sequences):
            seq = seq.upper()
            if len(seq) != seq_length:
                if verbose:
                    print(f"  WARNING: endogenous seed {i} has length {len(seq)}, "
                          f"expected {seq_length} — skipping", file=sys.stderr)
                continue
            pool.append({
                "id": f"endogenous_{i:03d}",
                "sequence": seq,
                "source": "endogenous",
            })
        if verbose:
            print(f"Added {len(pool)} endogenous seeds to diversity pool")

    # Generate random seeds with diversity check
    generated = 0
    total_attempts = 0

    while generated < n_seeds:
        candidate = generate_random_sequence(rng, seq_length)
        total_attempts += 1

        # Check Hamming distance to all pool members
        too_close = False
        for entry in pool:
            dist = hamming_distance(candidate, entry["sequence"])
            if dist < min_hamming:
                too_close = True
                break

        if not too_close:
            entry = {
                "id": f"seed_{generated:03d}",
                "sequence": candidate,
                "source": "random",
            }
            pool.append(entry)
            generated += 1

            if verbose:
                # Report min distance to pool
                if len(pool) > 1:
                    min_dist = min(
                        hamming_distance(candidate, e["sequence"])
                        for e in pool if e["sequence"] != candidate
                    )
                    print(f"  Seed {generated}/{n_seeds}: accepted "
                          f"(min_hamming={min_dist}, attempts={total_attempts})")
                else:
                    print(f"  Seed {generated}/{n_seeds}: accepted (first seed)")

        # Safety valve
        if total_attempts > n_seeds * max_attempts_per_seed:
            if verbose:
                print(f"WARNING: Hit max attempts ({total_attempts}). "
                      f"Generated {generated}/{n_seeds} seeds. "
                      f"Consider lowering min_hamming (currently {min_hamming}).",
                      file=sys.stderr)
            break

    if verbose:
        print(f"\nGenerated {generated} random seeds + {len(pool) - generated} endogenous")
        print(f"Total pool: {len(pool)} seeds")
        print(f"Acceptance rate: {generated / total_attempts:.1%}")

        # Report pairwise distance stats
        if len(pool) > 1:
            dists = []
            for i in range(len(pool)):
                for j in range(i + 1, len(pool)):
                    dists.append(hamming_distance(pool[i]["sequence"], pool[j]["sequence"]))
            dists = np.array(dists)
            print(f"Pairwise Hamming: min={dists.min()}, mean={dists.mean():.1f}, "
                  f"max={dists.max()}")

    return pool


def write_fasta(seeds: list[dict], output_path: str):
    """Write seeds to FASTA format."""
    with open(output_path, 'w') as f:
        for entry in seeds:
            f.write(f">{entry['id']} source={entry['source']}\n")
            seq = entry['sequence']
            for i in range(0, len(seq), 60):
                f.write(seq[i:i+60] + '\n')
    print(f"Wrote {len(seeds)} seeds to {output_path}")


def write_json(seeds: list[dict], output_path: str):
    """Write seeds to JSON format (for use by agent_loop.py)."""
    with open(output_path, 'w') as f:
        json.dump(seeds, f, indent=2)
    print(f"Wrote {len(seeds)} seeds to {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Generate diversity-checked random seeds for AutoDesign Phase 1"
    )
    parser.add_argument("--n-seeds", type=int, default=20,
                       help="Number of random seeds to generate (default: 20)")
    parser.add_argument("--seq-length", type=int, default=200,
                       help="Sequence length (default: 200)")
    parser.add_argument("--min-hamming", type=int, default=60,
                       help="Minimum Hamming distance between any pair (default: 60)")
    parser.add_argument("--seed", type=int, default=42,
                       help="Random seed (default: 42)")
    parser.add_argument("--endogenous", type=str, default=None,
                       help="JSON file with endogenous seed sequences "
                            '(list of strings or list of {"sequence": "..."})')
    parser.add_argument("--output", type=str, required=True,
                       help="Output file (.fasta or .json)")
    parser.add_argument("--quiet", action="store_true",
                       help="Suppress progress output")
    args = parser.parse_args()

    # Load endogenous seeds if provided
    existing = None
    if args.endogenous:
        with open(args.endogenous) as f:
            data = json.load(f)
        if isinstance(data, list):
            if len(data) > 0 and isinstance(data[0], str):
                existing = data
            elif len(data) > 0 and isinstance(data[0], dict):
                existing = [d.get("sequence", d.get("seq", "")) for d in data]

    seeds = generate_diverse_seeds(
        n_seeds=args.n_seeds,
        seq_length=args.seq_length,
        min_hamming=args.min_hamming,
        existing_sequences=existing,
        seed=args.seed,
        verbose=not args.quiet,
    )

    # Write output
    output = args.output
    if output.endswith('.fasta') or output.endswith('.fa'):
        write_fasta(seeds, output)
    else:
        write_json(seeds, output)


if __name__ == "__main__":
    main()
