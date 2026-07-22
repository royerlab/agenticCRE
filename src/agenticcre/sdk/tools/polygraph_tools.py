"""
Polygraph Scoring Tools for Claude Agent SDK Integration.

This module provides tools for scoring the "naturalness" of designed DNA
sequences by comparing them to natural promoter sequences using embeddings.
The idea is that well-designed synthetic sequences should resemble natural
regulatory elements in sequence space.

Key functions:
- polygraph_score: Score sequences against natural promoter embeddings
- compute_sequence_embedding: Get embedding for a sequence

Usage:
    from agenticcre.sdk.tools.polygraph_tools import polygraph_score

    result = polygraph_score(
        sequences=["ATCGATCG...", ...],
        reference_set="zebrafish_promoters"
    )
    for s in result["scores"]:
        print(f"Sequence {s['sequence_id']}: naturalness={s['naturalness']:.2f}")
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from agenticcre.data import paths


# Default paths for precomputed embeddings (committed to this repo under data/)
DEFAULT_EMBEDDING_PATHS = {
    "zebrafish_promoters": str(paths.repo_path("data", "references", "zebrafish_promoters_embeddings.pkl")),
    "zebrafish_enhancers": str(paths.repo_path("data", "references", "zebrafish_enhancers_embeddings.pkl")),
}


def compute_sequence_embedding(
    sequence: str,
    model: str = "kmer",
    k: int = 6,
) -> np.ndarray:
    """
    Compute embedding for a DNA sequence.

    Args:
        sequence: DNA sequence (A, T, G, C)
        model: Embedding model to use:
               - "kmer": K-mer frequency vector (fast, no dependencies)
               - "dnabert": DNA-BERT embeddings (requires transformers)
               - "nucleotide_transformer": NT embeddings (requires transformers)
        k: K-mer size for kmer model (default: 6)

    Returns:
        Embedding vector as numpy array
    """
    if model == "kmer":
        return _compute_kmer_embedding(sequence, k)
    elif model == "dnabert":
        return _compute_dnabert_embedding(sequence)
    elif model == "nucleotide_transformer":
        return _compute_nt_embedding(sequence)
    else:
        raise ValueError(f"Unknown embedding model: {model}")


def _compute_kmer_embedding(sequence: str, k: int = 6) -> np.ndarray:
    """Compute k-mer frequency embedding."""
    from itertools import product

    sequence = sequence.upper().replace('N', '')

    # Generate all possible k-mers
    bases = ['A', 'C', 'G', 'T']
    all_kmers = [''.join(kmer) for kmer in product(bases, repeat=k)]
    kmer_to_idx = {kmer: i for i, kmer in enumerate(all_kmers)}

    # Count k-mers
    counts = np.zeros(len(all_kmers))
    for i in range(len(sequence) - k + 1):
        kmer = sequence[i:i + k]
        if kmer in kmer_to_idx:
            counts[kmer_to_idx[kmer]] += 1

    # Normalize to frequencies
    total = counts.sum()
    if total > 0:
        counts = counts / total

    return counts


def _compute_dnabert_embedding(sequence: str) -> np.ndarray:
    """Compute DNA-BERT embedding (placeholder)."""
    try:
        from transformers import AutoTokenizer, AutoModel
        import torch

        # DNA-BERT model
        model_name = "zhihan1996/DNABERT-2-117M"
        tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)
        model = AutoModel.from_pretrained(model_name, trust_remote_code=True)

        # Tokenize and embed
        inputs = tokenizer(sequence, return_tensors="pt", truncation=True, max_length=512)
        with torch.no_grad():
            outputs = model(**inputs)
            embedding = outputs.last_hidden_state.mean(dim=1).squeeze().numpy()

        return embedding

    except ImportError:
        # Fall back to k-mer
        print("transformers not available, using k-mer embedding")
        return _compute_kmer_embedding(sequence)


def _compute_nt_embedding(sequence: str) -> np.ndarray:
    """Compute Nucleotide Transformer embedding (placeholder)."""
    # Simplified - would use actual NT model
    return _compute_kmer_embedding(sequence)


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Compute cosine similarity between two vectors."""
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def _euclidean_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Compute Euclidean distance between two vectors."""
    return float(np.linalg.norm(a - b))


def load_reference_embeddings(
    reference_set: str,
) -> Tuple[np.ndarray, List[str]]:
    """
    Load precomputed reference embeddings.

    Args:
        reference_set: Name of reference set (e.g., "zebrafish_promoters")

    Returns:
        Tuple of (embeddings array, sequence names list)
    """
    import pickle

    if reference_set in DEFAULT_EMBEDDING_PATHS:
        path = DEFAULT_EMBEDDING_PATHS[reference_set]
    else:
        path = reference_set  # Treat as path

    if not Path(path).exists():
        raise FileNotFoundError(
            f"Reference embeddings not found: {path}. "
            "Please generate with scripts/compute_reference_embeddings.py"
        )

    with open(path, 'rb') as f:
        data = pickle.load(f)

    return data["embeddings"], data.get("names", [])


def polygraph_score(
    sequences: List[str],
    reference_set: str = "zebrafish_promoters",
    embedding_model: str = "kmer",
    k: int = 6,
    percentile_threshold: float = 90.0,
    allow_synthetic: bool = False,
    synthetic_seed: int = 42,
) -> Dict[str, Any]:
    """
    Score sequence "naturalness" by comparing to natural promoter embeddings.

    The naturalness score indicates how similar a designed sequence is to
    natural regulatory sequences. Higher scores suggest the sequence is
    more "realistic" and may have better biological function.

    Args:
        sequences: List of DNA sequences to score
        reference_set: Reference sequence set for comparison:
                      - "zebrafish_promoters": Natural zebrafish promoters
                      - "zebrafish_enhancers": Natural zebrafish enhancers
                      - Or path to custom embeddings file
        embedding_model: Model for computing embeddings ("kmer", "dnabert")
        k: K-mer size if using kmer model
        percentile_threshold: Threshold for "synthetic" classification
        allow_synthetic: If False (default), FAIL CLOSED when the reference
                         embeddings are missing — return an error dict rather
                         than fabricating a random reference. If True, opt in to
                         a seeded synthetic (random-GC) reference; every score is
                         then explicitly flagged ``simulated_reference: True`` so
                         no downstream consumer can mistake it for a real score.
        synthetic_seed: Seed for the local RNG used by the synthetic reference
                        (only relevant when allow_synthetic=True). Makes the
                        escape-hatch path reproducible.

    Returns:
        Dict with:
            - scores: List of score dicts, each containing:
                - sequence_id: Index of sequence
                - naturalness: Naturalness score (0-1, higher = more natural)
                - synthetic_distance: Distance to natural distribution
                - nearest_natural: Name/ID of most similar natural sequence
                - nearest_distance: Distance to nearest natural
                - percentile: Percentile rank among reference sequences
            - mean_naturalness: Mean naturalness across all sequences
            - n_natural: Number classified as "natural-like"
            - n_synthetic: Number classified as "synthetic-like"
            - distribution: Statistics of the score distribution
            - reference_available: True if a real reference set was loaded;
              False on the fail-closed path (see below).
            - simulated_reference: True only when allow_synthetic=True and a
              seeded synthetic reference was used; every per-sequence score is
              then also flagged ``simulated_reference: True``.

        FAIL-CLOSED: if the reference embeddings are missing and
        allow_synthetic is False (the default), returns instead
        ``{"error": <str>, "scores": [], "reference_available": False,
        "simulated_reference": False, "reference_set": <str>}`` — no
        fabricated naturalness. Callers must check ``reference_available``
        (and ``simulated_reference``) before trusting ``naturalness``.

    Example:
        >>> result = polygraph_score(["ATCGATCG" * 50])
        >>> print(f"Naturalness: {result['scores'][0]['naturalness']:.2f}")
    """
    if not sequences:
        return {
            "error": "No sequences provided",
            "scores": [],
        }

    # Try to load reference embeddings — FAIL CLOSED by default.
    simulated = False
    try:
        ref_embeddings, ref_names = load_reference_embeddings(reference_set)
    except FileNotFoundError:
        if not allow_synthetic:
            return {
                "error": (
                    f"{reference_set} reference embeddings not found; refusing to "
                    "fabricate a synthetic reference. Generate with "
                    "scripts/compute_reference_embeddings.py, or use quick_ood_score "
                    "(real-reference, fail-closed)."
                ),
                "scores": [],
                "reference_available": False,
                "simulated_reference": False,
                "reference_set": reference_set,
            }
        # Explicit opt-in: seeded synthetic reference, clearly flagged downstream.
        ref_embeddings, ref_names = _generate_synthetic_reference(
            embedding_model, k, seed=synthetic_seed
        )
        simulated = True

    # Compute embeddings for input sequences
    query_embeddings = []
    for seq in sequences:
        emb = compute_sequence_embedding(seq, model=embedding_model, k=k)
        query_embeddings.append(emb)

    query_embeddings = np.array(query_embeddings)

    # Compute distances to all reference sequences
    scores = []
    all_naturalness = []

    for i, query_emb in enumerate(query_embeddings):
        # Find distances to all reference sequences
        distances = []
        for j, ref_emb in enumerate(ref_embeddings):
            dist = _euclidean_distance(query_emb, ref_emb)
            distances.append((dist, j))

        distances.sort(key=lambda x: x[0])

        # Nearest neighbor
        nearest_dist, nearest_idx = distances[0]
        nearest_name = ref_names[nearest_idx] if nearest_idx < len(ref_names) else f"ref_{nearest_idx}"

        # Compute mean distance to top-k references
        k_nearest = 10
        mean_dist_topk = np.mean([d[0] for d in distances[:k_nearest]])

        # Convert distance to naturalness score (0-1)
        # Lower distance = higher naturalness
        # Using sigmoid-like transformation
        max_expected_dist = 1.0  # Normalize based on typical distances
        naturalness = 1.0 / (1.0 + mean_dist_topk / max_expected_dist)

        # Compute percentile (how many reference sequences are more distant)
        ref_distances = [_euclidean_distance(ref_embeddings[j], ref_embeddings[0])
                        for j in range(min(100, len(ref_embeddings)))]
        percentile = float(np.mean([1 if d > nearest_dist else 0 for d in ref_distances])) * 100

        all_naturalness.append(naturalness)

        score_entry = {
            "sequence_id": i,
            "naturalness": float(naturalness),
            "synthetic_distance": float(mean_dist_topk),
            "nearest_natural": nearest_name,
            "nearest_distance": float(nearest_dist),
            "percentile": float(percentile),
        }
        if simulated:
            # Flag every entry so no downstream consumer can mistake a
            # synthetic-reference score for a real-reference one.
            score_entry["simulated_reference"] = True
        scores.append(score_entry)

    # Classify as natural vs synthetic
    threshold = np.percentile(all_naturalness, percentile_threshold) if all_naturalness else 0.5
    n_natural = sum(1 for s in scores if s["naturalness"] >= threshold)
    n_synthetic = len(scores) - n_natural

    return {
        "scores": scores,
        "mean_naturalness": float(np.mean(all_naturalness)) if all_naturalness else 0.0,
        "std_naturalness": float(np.std(all_naturalness)) if all_naturalness else 0.0,
        "n_natural": n_natural,
        "n_synthetic": n_synthetic,
        "n_sequences": len(sequences),
        "reference_set": reference_set,
        "embedding_model": embedding_model,
        "reference_available": not simulated,
        "simulated_reference": simulated,
        "distribution": {
            "min": float(np.min(all_naturalness)) if all_naturalness else 0.0,
            "max": float(np.max(all_naturalness)) if all_naturalness else 0.0,
            "median": float(np.median(all_naturalness)) if all_naturalness else 0.0,
        },
    }


def _generate_synthetic_reference(
    embedding_model: str,
    k: int,
    n_samples: int = 100,
    seq_length: int = 500,
    seed: int = 42,
) -> Tuple[np.ndarray, List[str]]:
    """
    Generate synthetic reference embeddings when real ones aren't available.

    Uses random sequences with varying GC content to simulate natural promoters.
    This is an explicit opt-in escape hatch (allow_synthetic=True) — real
    embeddings should be used in production. A LOCAL seeded RNG makes the output
    deterministic; it never touches (or is perturbed by) the global random state.
    """
    import random

    rng = random.Random(seed)

    embeddings = []
    names = []

    for i in range(n_samples):
        # Vary GC content (natural promoters typically 40-60% GC)
        gc_content = rng.uniform(0.35, 0.65)

        # Generate sequence with target GC
        sequence = []
        for _ in range(seq_length):
            if rng.random() < gc_content:
                sequence.append(rng.choice(['G', 'C']))
            else:
                sequence.append(rng.choice(['A', 'T']))

        seq = ''.join(sequence)
        emb = compute_sequence_embedding(seq, model=embedding_model, k=k)
        embeddings.append(emb)
        names.append(f"synthetic_ref_{i}")

    return np.array(embeddings), names


def compare_naturalness(
    designed_sequences: List[str],
    reference_sequences: List[str],
    embedding_model: str = "kmer",
    k: int = 6,
) -> Dict[str, Any]:
    """
    Compare naturalness of designed sequences vs reference natural sequences.

    Args:
        designed_sequences: List of designed/optimized sequences
        reference_sequences: List of natural reference sequences
        embedding_model: Embedding model to use
        k: K-mer size

    Returns:
        Comparison statistics and visualization data
    """
    # Compute embeddings
    designed_embs = [compute_sequence_embedding(s, embedding_model, k)
                    for s in designed_sequences]
    reference_embs = [compute_sequence_embedding(s, embedding_model, k)
                     for s in reference_sequences]

    designed_embs = np.array(designed_embs)
    reference_embs = np.array(reference_embs)

    # Compute within-group distances
    designed_dists = []
    for i in range(len(designed_embs)):
        for j in range(i + 1, len(designed_embs)):
            designed_dists.append(_euclidean_distance(designed_embs[i], designed_embs[j]))

    reference_dists = []
    for i in range(len(reference_embs)):
        for j in range(i + 1, len(reference_embs)):
            reference_dists.append(_euclidean_distance(reference_embs[i], reference_embs[j]))

    # Compute between-group distances
    between_dists = []
    for d_emb in designed_embs:
        for r_emb in reference_embs:
            between_dists.append(_euclidean_distance(d_emb, r_emb))

    return {
        "designed_stats": {
            "mean_within_dist": float(np.mean(designed_dists)) if designed_dists else 0,
            "std_within_dist": float(np.std(designed_dists)) if designed_dists else 0,
            "n_sequences": len(designed_sequences),
        },
        "reference_stats": {
            "mean_within_dist": float(np.mean(reference_dists)) if reference_dists else 0,
            "std_within_dist": float(np.std(reference_dists)) if reference_dists else 0,
            "n_sequences": len(reference_sequences),
        },
        "between_group_stats": {
            "mean_dist": float(np.mean(between_dists)) if between_dists else 0,
            "std_dist": float(np.std(between_dists)) if between_dists else 0,
        },
        "interpretation": _interpret_comparison(
            np.mean(designed_dists) if designed_dists else 0,
            np.mean(reference_dists) if reference_dists else 0,
            np.mean(between_dists) if between_dists else 0,
        ),
    }


def _interpret_comparison(designed_dist: float, reference_dist: float, between_dist: float) -> str:
    """Generate interpretation of naturalness comparison."""
    if between_dist < reference_dist * 1.2:
        return "Designed sequences are similar to natural reference sequences (good naturalness)"
    elif between_dist < reference_dist * 2.0:
        return "Designed sequences show moderate similarity to natural sequences"
    else:
        return "Designed sequences differ substantially from natural sequences (may be overly synthetic)"


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

POLYGRAPH_TOOL_SCHEMAS = [
    {
        "name": "polygraph_score",
        "description": (
            "Score the 'naturalness' of designed DNA sequences by comparing them "
            "to embeddings of natural promoter/enhancer sequences. Returns a 0-1 "
            "naturalness score where higher values indicate the sequence is more "
            "similar to natural regulatory elements. FAILS CLOSED: if the "
            "precomputed embedding asset for the reference_set is missing, it "
            "returns an error (reference_available=False) rather than a score. "
            "Prefer quick_ood_score for the primary naturalness/OOD check "
            "(real reference set, also fail-closed); use this tool only for "
            "explicit comparison."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequences": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of DNA sequences to score"
                },
                "reference_set": {
                    "type": "string",
                    "description": "Reference set for comparison",
                    "default": "zebrafish_promoters",
                    "enum": ["zebrafish_promoters", "zebrafish_enhancers"]
                },
                "embedding_model": {
                    "type": "string",
                    "description": "Embedding model to use",
                    "default": "kmer",
                    "enum": ["kmer", "dnabert"]
                }
            },
            "required": ["sequences"]
        }
    },
    {
        "name": "compare_naturalness",
        "description": (
            "Compare the naturalness distribution of designed sequences against "
            "a set of known natural sequences. Returns statistics about how "
            "similar the designed sequences are to the natural reference."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "designed_sequences": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of designed sequences"
                },
                "reference_sequences": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of natural reference sequences"
                },
                "embedding_model": {
                    "type": "string",
                    "description": "Embedding model",
                    "default": "kmer"
                }
            },
            "required": ["designed_sequences", "reference_sequences"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

POLYGRAPH_TOOL_FUNCTIONS = {
    "polygraph_score": polygraph_score,
    "compare_naturalness": compare_naturalness,
    "compute_sequence_embedding": compute_sequence_embedding,
}


def handle_polygraph_tool_call(
    tool_name: str,
    tool_input: Dict[str, Any]
) -> Dict[str, Any]:
    """Dispatch a Polygraph scoring tool call."""
    if tool_name not in POLYGRAPH_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available: {list(POLYGRAPH_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return POLYGRAPH_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
