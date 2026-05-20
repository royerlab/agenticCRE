"""Population management and diversity tracking for the GA."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import numpy as np


@dataclass
class Individual:
    """A single individual in the GA population."""
    sequence: str
    fitness: float = 0.0
    target_mean: float = 0.0
    background_mean: float = 0.0
    source: str = "peak"  # "peak", "crossover", "mutation"
    peak_id: str = ""
    generation: int = 0
    parent_ids: List[int] = field(default_factory=list)


class Population:
    """Manages a population of DNA sequences with diversity tracking."""

    def __init__(self, individuals: Optional[List[Individual]] = None):
        self.individuals: List[Individual] = individuals or []

    @classmethod
    def from_seeds(cls, seeds: List[dict]) -> "Population":
        """Create population from peak seed JSON data."""
        individuals = []
        for seed in seeds:
            ind = Individual(
                sequence=seed["sequence"],
                fitness=0.0,
                source="peak",
                peak_id=seed.get("peak_id", ""),
            )
            individuals.append(ind)
        return cls(individuals)

    @classmethod
    def from_fasta(cls, fasta_path: str) -> "Population":
        """Load population from FASTA file."""
        individuals = []
        seq = ""
        header = ""
        with open(fasta_path) as f:
            for line in f:
                line = line.strip()
                if line.startswith(">"):
                    if seq:
                        individuals.append(Individual(sequence=seq, peak_id=header))
                    header = line[1:].split()[0]
                    seq = ""
                else:
                    seq += line
        if seq:
            individuals.append(Individual(sequence=seq, peak_id=header))
        return cls(individuals)

    @property
    def size(self) -> int:
        return len(self.individuals)

    @property
    def sequences(self) -> List[str]:
        return [ind.sequence for ind in self.individuals]

    @property
    def fitness_values(self) -> np.ndarray:
        return np.array([ind.fitness for ind in self.individuals])

    def best(self) -> Individual:
        """Return the individual with highest fitness."""
        return max(self.individuals, key=lambda x: x.fitness)

    def sort_by_fitness(self, descending: bool = True):
        """Sort individuals by fitness."""
        self.individuals.sort(key=lambda x: x.fitness, reverse=descending)

    def mean_pairwise_hamming(self) -> float:
        """Compute mean pairwise Hamming distance (diversity measure)."""
        seqs = self.sequences
        n = len(seqs)
        if n < 2:
            return 0.0

        total = 0
        count = 0
        for i in range(n):
            for j in range(i + 1, n):
                total += sum(a != b for a, b in zip(seqs[i], seqs[j]))
                count += 1

        return total / count if count > 0 else 0.0

    def unique_fraction(self) -> float:
        """Fraction of unique sequences in the population."""
        return len(set(self.sequences)) / max(len(self.sequences), 1)

    def update_fitness(self, fitness_results: List[dict]):
        """Update fitness from evaluator results."""
        for ind, result in zip(self.individuals, fitness_results):
            ind.fitness = result["log_gap"]
            ind.target_mean = result["target_mean"]
            ind.background_mean = result["background_mean"]

    def to_fasta(self, path: str):
        """Save population to FASTA file."""
        with open(path, "w") as f:
            for i, ind in enumerate(self.individuals):
                header = f">ind_{i} fitness={ind.fitness:.4f} source={ind.source}"
                if ind.peak_id:
                    header += f" peak={ind.peak_id}"
                f.write(f"{header}\n{ind.sequence}\n")

    def stats(self) -> dict:
        """Compute population statistics."""
        fitnesses = self.fitness_values
        return {
            "size": self.size,
            "best_fitness": float(fitnesses.max()) if len(fitnesses) > 0 else 0,
            "mean_fitness": float(fitnesses.mean()) if len(fitnesses) > 0 else 0,
            "std_fitness": float(fitnesses.std()) if len(fitnesses) > 0 else 0,
            "min_fitness": float(fitnesses.min()) if len(fitnesses) > 0 else 0,
            "diversity_hamming": self.mean_pairwise_hamming(),
            "unique_fraction": self.unique_fraction(),
        }
