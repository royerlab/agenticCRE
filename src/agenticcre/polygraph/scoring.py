"""
Per-sequence OOD scoring for designed CRE sequences.

Provides fast (CPU-only) metrics for individual sequences:
- k-mer distance to reference
- Edit distance to nearest reference
- GC content
- OOD percentile (how far from the reference distribution)

These are designed to be called after each ISM optimization for quick QC,
without needing GPU or heavy computation.
"""

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from agenticcre.polygraph.reference import (
    check_reference_organism,
    load_reference_sequences,
)


# Cache for reference k-mer embeddings (loaded once per session)
_ref_kmer_cache: Dict[str, np.ndarray] = {}
_ref_seq_cache: Dict[str, List[str]] = {}
# Cache for reference self-distance null distributions. Deterministic in
# (reference_set, k, n_neighbors) under a fixed RandomState(42), so memoize it —
# recomputing is ~100-130s and bit-identical every call. NOTE: the key assumes
# _get_cached_reference_kmers uses the default max_ref (5000); if a caller ever
# threads max_ref through, add it to BOTH this key and the k-mer cache key.
_ref_self_dist_cache: Dict[str, np.ndarray] = {}


def _reset_caches() -> None:
    """Clear all module-level reference caches (tests / long-lived sessions)."""
    _ref_kmer_cache.clear()
    _ref_seq_cache.clear()
    _ref_self_dist_cache.clear()


def _get_cached_reference_kmers(
    reference_set: str, k: int = 6, max_ref: int = 5000,
) -> np.ndarray:
    """Load and cache k-mer embeddings for the reference set."""
    import polygraph.sequence as pgseq

    cache_key = f"{reference_set}_k{k}"
    if cache_key not in _ref_kmer_cache:
        ref_df = load_reference_sequences(reference_set, max_sequences=max_ref)
        _ref_seq_cache[reference_set] = ref_df["Sequence"].tolist()
        kmer_matrix = pgseq.kmer_frequencies(ref_df, k=k, normalize=True)
        _ref_kmer_cache[cache_key] = kmer_matrix.values
    return _ref_kmer_cache[cache_key]


def _get_cached_reference_seqs(reference_set: str) -> List[str]:
    """Get cached reference sequences (must call _get_cached_reference_kmers first)."""
    if reference_set not in _ref_seq_cache:
        ref_df = load_reference_sequences(reference_set)
        _ref_seq_cache[reference_set] = ref_df["Sequence"].tolist()
    return _ref_seq_cache[reference_set]


def quick_ood_score(
    sequences: List[str],
    reference_set: str = "decima_fullwindow",
    k: int = 6,
    n_neighbors: int = 10,
    compute_edit_distance: bool = True,
    organism: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Fast per-sequence OOD scoring using k-mer embeddings (CPU only).

    For each designed sequence, computes:
    - kmer_distance: mean Euclidean distance to K nearest reference sequences
    - nearest_ref_distance: distance to the single closest reference
    - gc_content: GC fraction (zebrafish regulatory: ~0.43)
    - edit_distance_to_nearest: Levenshtein distance to nearest ref (optional, slower)
    - ood_percentile: percentile rank of distance among reference self-distances

    Args:
        sequences: List of designed DNA sequences
        reference_set: Name of reference set or path to TSV
            (default: decima_fullwindow — oracle in-distribution check
            against DanioDecima's training windows)
        k: K-mer size (default 6)
        n_neighbors: Number of neighbors for KNN distance
        compute_edit_distance: Whether to compute edit distances (slower)
        organism: Organism the SEQUENCES were designed for — the genome the
            design is intended for, not the reference set's species
            ("zebrafish", "human", "mouse"; aliases and assembly names are
            accepted). Every reference set in this repo is zebrafish, so a
            declared mammalian organism FAILS CLOSED instead of returning a
            cross-species percentile. Optional in Python for the in-repo
            positional callers; REQUIRED in the agent-facing tool schema
            (mcp/analysis_server.py).

    Returns:
        Dict with:
            - per_sequence: List of score dicts for each sequence
            - summary: Aggregate statistics
            - reference_set: Which reference was used
            - reference_organism: Organism the reference set was built from
              ("zebrafish" for every bundled set; None for a custom TSV)
            - requested_organism: Canonicalised ``organism``, or None
            - organism_verified: True only when the caller declared an
              organism that matches ``reference_organism``. False means the
              percentile has NOT been species-checked.
            - organism_caveat: Present only when organism_verified is False
              and scoring proceeded anyway.

        FAILS CLOSED ON SPECIES: when ``organism`` names an organism the
        reference set was not built from, the return is
        ``{"error": <str>, "per_sequence": [], "summary": {},
        "ood_unavailable_reason": "species_mismatch" |
        "unrecognised_organism", ...}`` and carries no ood_percentile. This is
        a different guard from the missing-asset one: a present zebrafish TSV
        loads fine, so without this guard a human design got an ood_percentile
        back with no species field at all.
    """
    if not sequences:
        return {"error": "No sequences provided", "per_sequence": [], "summary": {}}

    # Species guard, before any reference load. One enforcement point in
    # polygraph/reference.py serves this function and polygraph_score.
    guard = check_reference_organism(reference_set, organism)
    if guard.get("error"):
        refusal = {
            "error": guard["error"],
            "per_sequence": [],
            "summary": {},
            "reference_set": reference_set,
            "ood_unavailable_reason": guard["unavailable_reason"],
        }
        refusal.update(
            {
                key: guard[key]
                for key in (
                    "reference_organism",
                    "requested_organism",
                    "organism_verified",
                )
            }
        )
        return refusal

    # The engine import sits BELOW the guards on purpose. The Genentech
    # polygraph package is an optional dependency, present in the HPC gReLu env
    # and absent on a CI runner. Importing it at the top of this function made a
    # species refusal raise ModuleNotFoundError instead of returning the refusal
    # the docstring promises, on every machine without the package. The refusal
    # path needs nothing from it. Issue #579.
    import polygraph.sequence as pgseq

    # Load reference k-mer embeddings
    ref_kmers = _get_cached_reference_kmers(reference_set, k)

    # Compute k-mer embeddings for designed sequences
    designed_df = pd.DataFrame({"Sequence": sequences, "Group": "designed"})
    designed_kmers = pgseq.kmer_frequencies(designed_df, k=k, normalize=True).values

    # Compute reference self-distances (for percentile calculation).
    # Deterministic in (reference_set, k, n_neighbors) with fixed seed 42 ->
    # memoize; the loop is ~100-130s and produces an identical array every call.
    null_cache_key = f"{reference_set}_k{k}_nn{n_neighbors}"
    if null_cache_key not in _ref_self_dist_cache:
        # Use a sample for efficiency
        n_ref_sample = min(500, len(ref_kmers))
        null_rng = np.random.RandomState(42)
        ref_sample_idx = null_rng.choice(len(ref_kmers), n_ref_sample, replace=False)
        ref_self_dists = []
        for i in ref_sample_idx:
            dists_i = np.linalg.norm(ref_kmers - ref_kmers[i], axis=1)
            dists_i = np.sort(dists_i)[1:n_neighbors + 1]  # exclude self
            ref_self_dists.append(np.mean(dists_i))
        _ref_self_dist_cache[null_cache_key] = np.array(ref_self_dists)
    ref_self_dists = _ref_self_dist_cache[null_cache_key]

    # Edit distance (optional)
    ref_seqs = None
    if compute_edit_distance:
        try:
            import editdistance
            ref_seqs = _get_cached_reference_seqs(reference_set)
        except ImportError:
            compute_edit_distance = False

    # Score each designed sequence
    per_sequence = []
    all_knn_dists = []
    all_nearest_dists = []

    for i, (seq, kmer_vec) in enumerate(zip(sequences, designed_kmers)):
        # K-mer distances to all reference sequences
        dists = np.linalg.norm(ref_kmers - kmer_vec, axis=1)
        sorted_dists = np.sort(dists)

        nearest_dist = float(sorted_dists[0])
        knn_dist = float(np.mean(sorted_dists[:n_neighbors]))

        # GC content
        seq_upper = seq.upper()
        gc = (seq_upper.count("G") + seq_upper.count("C")) / len(seq_upper)

        # OOD percentile: what fraction of reference self-distances are smaller
        ood_percentile = float(np.mean(ref_self_dists < knn_dist) * 100)

        score = {
            "sequence_idx": i,
            "kmer_knn_distance": round(knn_dist, 6),
            "nearest_ref_distance": round(nearest_dist, 6),
            "gc_content": round(gc, 4),
            "ood_percentile": round(ood_percentile, 1),
        }

        # Edit distance (optional)
        if compute_edit_distance and ref_seqs:
            # Sample 500 references for speed
            sample_size = min(500, len(ref_seqs))
            edit_rng = np.random.RandomState(42)
            sample_idx = edit_rng.choice(len(ref_seqs), sample_size, replace=False)
            min_edit = min(editdistance.eval(seq_upper, ref_seqs[j]) for j in sample_idx)
            score["edit_distance_to_nearest"] = min_edit

        per_sequence.append(score)
        all_knn_dists.append(knn_dist)
        all_nearest_dists.append(nearest_dist)

    # Summary statistics
    summary = {
        "n_sequences": len(sequences),
        "mean_knn_distance": round(float(np.mean(all_knn_dists)), 6),
        "std_knn_distance": round(float(np.std(all_knn_dists)), 6),
        "mean_nearest_distance": round(float(np.mean(all_nearest_dists)), 6),
        "mean_ood_percentile": round(float(np.mean([s["ood_percentile"] for s in per_sequence])), 1),
        "reference_self_distance_median": round(float(np.median(ref_self_dists)), 6),
        "reference_self_distance_95th": round(float(np.percentile(ref_self_dists, 95)), 6),
    }

    result = {
        "per_sequence": per_sequence,
        "summary": summary,
        "reference_set": reference_set,
        "k": k,
        "n_neighbors": n_neighbors,
        "reference_organism": guard["reference_organism"],
        "requested_organism": guard["requested_organism"],
        "organism_verified": guard["organism_verified"],
    }
    if guard.get("caveat"):
        result["organism_caveat"] = guard["caveat"]
    return result
