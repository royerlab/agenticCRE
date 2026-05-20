#!/usr/bin/env python3
"""Genetic Algorithm with motif-aware crossover for CRE optimization.

Evolves a population of peak-derived seed sequences using DanioDecima
log-gap as the fitness function and motif-aware crossover operators.

Usage:
    # Run GA for a single tissue type (requires GPU)
    python scripts/peak_seeds/ga/genetic_algorithm.py \
        --tissue muscle --generations 10 --population-size 50

    # Quick test
    python scripts/peak_seeds/ga/genetic_algorithm.py \
        --tissue midbrain_hindbrain_boundary --generations 3 --population-size 10
"""

import argparse
import csv
import json
import os
import random
import sys
import time
from pathlib import Path

import numpy as np
import yaml

# Add parent dirs to path for imports
script_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(script_dir))
sys.path.insert(0, str(script_dir.parent.parent.parent))

from fitness import FitnessEvaluator
from population import Population, Individual
from crossover import (
    motif_aware_crossover,
    single_point_crossover,
    scan_motifs_simple,
    load_cisbp_motifs,
)
from mutation import point_mutation, motif_preserving_mutation


def load_config(config_path: str = None) -> dict:
    if config_path is None:
        repo_root = script_dir.parent.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_atac_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def tournament_select(population: Population, k: int = 3,
                      rng: random.Random = None) -> Individual:
    """Tournament selection: pick k random individuals, return the fittest."""
    if rng is None:
        rng = random.Random()
    candidates = rng.sample(population.individuals, min(k, population.size))
    return max(candidates, key=lambda x: x.fitness)


def run_ga(
    tissue_name: str,
    tissue_config: dict,
    config: dict,
    population_size: int = 50,
    n_generations: int = 10,
    crossover_rate: float = 0.7,
    mutation_rate: float = 0.01,
    tournament_k: int = 3,
    elitism: int = 10,
    use_motif_crossover: bool = True,
    output_dir: Path = None,
    seed: int = 42,
) -> dict:
    """Run the genetic algorithm for one tissue type."""
    rng = random.Random(seed)
    np.random.seed(seed)

    celltype = tissue_config["decima_celltype"]
    timepoint = tissue_config["decima_timepoint"]
    label = tissue_config["tissue_label"]

    print(f"\n{'='*60}")
    print(f"GA for {tissue_name} ({label})")
    print(f"  Target: '{celltype}' @ {timepoint}")
    print(f"  Population: {population_size}, Generations: {n_generations}")
    print(f"  Crossover: {'motif-aware' if use_motif_crossover else 'single-point'} "
          f"(rate={crossover_rate})")
    print(f"  Mutation: rate={mutation_rate}/position")
    print(f"  Elitism: {elitism}")

    # Load peak seeds
    repo_root = script_dir.parent.parent.parent
    seeds_path = repo_root / "results" / "peak-seeds" / tissue_name / "peak_seeds.json"
    if not seeds_path.exists():
        print(f"ERROR: {seeds_path} not found. Run scripts 01-02 first.")
        return None

    with open(seeds_path) as f:
        seeds_data = json.load(f)

    # Initialize population from seeds
    available_seeds = seeds_data["seeds"][:population_size]
    pop = Population.from_seeds(available_seeds)

    # If we need more individuals than seeds, duplicate with mutations
    while pop.size < population_size:
        donor = rng.choice(available_seeds)
        mutated = point_mutation(donor["sequence"], rate=0.05, rng=rng)
        pop.individuals.append(Individual(
            sequence=mutated, source="mutation",
            peak_id=donor.get("peak_id", ""),
        ))

    print(f"  Initial population: {pop.size} individuals")

    # Load motif PWMs for motif-aware crossover
    pwm_dict = {}
    if use_motif_crossover:
        motif_csv = os.path.join(
            config["zebrahub_data"]["base_path"],
            config["zebrahub_data"]["motif_factors"],
        )
        if os.path.exists(motif_csv):
            pwm_dict = load_cisbp_motifs(motif_csv)
            print(f"  Loaded {len(pwm_dict)} CisBP motifs for crossover")
        else:
            print(f"  WARNING: Motif file not found ({motif_csv}), "
                  f"falling back to single-point crossover")
            use_motif_crossover = False

    # Fitness evaluator
    evaluator = FitnessEvaluator(
        target_celltype=celltype,
        timepoint=timepoint,
    )

    # Output setup
    if output_dir is None:
        output_dir = repo_root / "results" / "peak-seeds" / tissue_name / "ga"
    output_dir.mkdir(parents=True, exist_ok=True)

    log_path = output_dir / "generation_log.csv"
    log_file = open(log_path, "w", newline="")
    log_writer = csv.DictWriter(log_file, fieldnames=[
        "generation", "best_fitness", "mean_fitness", "std_fitness",
        "min_fitness", "diversity_hamming", "unique_fraction",
        "n_crossovers", "n_mutations", "elapsed_sec",
    ])
    log_writer.writeheader()

    # --- Evaluate initial population ---
    print(f"\n  Evaluating initial population...")
    t0 = time.time()
    results = evaluator.evaluate_batch(pop.sequences)
    pop.update_fitness(results)
    pop.sort_by_fitness()

    stats = pop.stats()
    elapsed = time.time() - t0
    print(f"  Gen 0: best={stats['best_fitness']:.3f}, "
          f"mean={stats['mean_fitness']:.3f} +/- {stats['std_fitness']:.3f}, "
          f"diversity={stats['diversity_hamming']:.1f}bp ({elapsed:.0f}s)")

    log_writer.writerow({
        "generation": 0, **stats,
        "n_crossovers": 0, "n_mutations": 0, "elapsed_sec": elapsed,
    })
    log_file.flush()

    # --- GA loop ---
    for gen in range(1, n_generations + 1):
        t_gen = time.time()
        n_crossovers = 0
        n_mutations = 0

        # Elitism: keep top individuals
        pop.sort_by_fitness()
        elite = pop.individuals[:elitism]
        offspring = []

        while len(offspring) < population_size - elitism:
            # Select parents
            parent1 = tournament_select(pop, k=tournament_k, rng=rng)
            parent2 = tournament_select(pop, k=tournament_k, rng=rng)

            # Crossover
            if rng.random() < crossover_rate:
                if use_motif_crossover and pwm_dict:
                    motifs1 = scan_motifs_simple(parent1.sequence, pwm_dict, threshold=0.8)
                    motifs2 = scan_motifs_simple(parent2.sequence, pwm_dict, threshold=0.8)
                    child_seq = motif_aware_crossover(
                        parent1.sequence, parent2.sequence,
                        motifs1, motifs2, flank=5, rng=rng,
                    )
                else:
                    child_seq, _ = single_point_crossover(
                        parent1.sequence, parent2.sequence, rng=rng,
                    )
                n_crossovers += 1
            else:
                # No crossover: copy better parent
                child_seq = parent1.sequence if parent1.fitness >= parent2.fitness else parent2.sequence

            # Mutation
            if use_motif_crossover and pwm_dict:
                motifs_child = scan_motifs_simple(child_seq, pwm_dict, threshold=0.8)
                motif_positions = [(s, e) for s, e, _ in motifs_child]
                child_seq = motif_preserving_mutation(
                    child_seq, motif_positions, rate=mutation_rate, rng=rng,
                )
            else:
                child_seq = point_mutation(child_seq, rate=mutation_rate, rng=rng)
            n_mutations += 1

            child = Individual(
                sequence=child_seq, source="crossover",
                generation=gen,
                parent_ids=[id(parent1), id(parent2)],
            )
            offspring.append(child)

        # Combine elite + offspring
        new_pop = Population(elite + offspring)

        # Evaluate new individuals (elite already evaluated)
        new_seqs = [ind.sequence for ind in offspring]
        new_results = evaluator.evaluate_batch(new_seqs)
        for ind, res in zip(offspring, new_results):
            ind.fitness = res["log_gap"]
            ind.target_mean = res["target_mean"]
            ind.background_mean = res["background_mean"]

        pop = new_pop
        pop.sort_by_fitness()

        stats = pop.stats()
        elapsed = time.time() - t_gen

        print(f"  Gen {gen}: best={stats['best_fitness']:.3f}, "
              f"mean={stats['mean_fitness']:.3f} +/- {stats['std_fitness']:.3f}, "
              f"diversity={stats['diversity_hamming']:.1f}bp ({elapsed:.0f}s)")

        log_writer.writerow({
            "generation": gen, **stats,
            "n_crossovers": n_crossovers, "n_mutations": n_mutations,
            "elapsed_sec": elapsed,
        })
        log_file.flush()

        # Save checkpoint every 5 generations
        if gen % 5 == 0 or gen == n_generations:
            pop.to_fasta(str(output_dir / f"population_gen{gen}.fasta"))

    log_file.close()

    # Save final results
    pop.to_fasta(str(output_dir / "final_population.fasta"))

    best = pop.best()
    result = {
        "tissue": tissue_name,
        "celltype": celltype,
        "timepoint": timepoint,
        "best_sequence": best.sequence,
        "best_fitness": best.fitness,
        "best_target_mean": best.target_mean,
        "best_background_mean": best.background_mean,
        "best_source": best.source,
        "population_size": population_size,
        "n_generations": n_generations,
        "total_evaluations": evaluator.call_count,
        "final_diversity": pop.mean_pairwise_hamming(),
        "final_unique_fraction": pop.unique_fraction(),
    }

    with open(output_dir / "ga_result.json", "w") as f:
        json.dump(result, f, indent=2)

    print(f"\n  Final best: fitness={best.fitness:.3f} "
          f"(target={best.target_mean:.3f}, bg={best.background_mean:.3f})")
    print(f"  Total DanioDecima calls: {evaluator.call_count}")
    print(f"  Results saved to {output_dir}")

    return result


def main():
    parser = argparse.ArgumentParser(description="GA with motif-aware crossover")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, required=True)
    parser.add_argument("--generations", type=int, default=10)
    parser.add_argument("--population-size", type=int, default=50)
    parser.add_argument("--crossover-rate", type=float, default=0.7)
    parser.add_argument("--mutation-rate", type=float, default=0.01)
    parser.add_argument("--tournament-k", type=int, default=3)
    parser.add_argument("--elitism", type=int, default=10)
    parser.add_argument("--no-motif-crossover", action="store_true",
                        help="Use single-point crossover instead of motif-aware")
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    config = load_config(args.config)

    if args.tissue not in config["tissue_types"]:
        print(f"Unknown tissue '{args.tissue}'. Available: {list(config['tissue_types'].keys())}")
        sys.exit(1)

    output_dir = Path(args.output_dir) if args.output_dir else None

    run_ga(
        tissue_name=args.tissue,
        tissue_config=config["tissue_types"][args.tissue],
        config=config,
        population_size=args.population_size,
        n_generations=args.generations,
        crossover_rate=args.crossover_rate,
        mutation_rate=args.mutation_rate,
        tournament_k=args.tournament_k,
        elitism=args.elitism,
        use_motif_crossover=not args.no_motif_crossover,
        output_dir=output_dir,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
