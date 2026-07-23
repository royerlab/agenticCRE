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
        reference_set="zebrafish_cre_catalog"
    )
    for s in result["scores"]:
        print(f"Sequence {s['sequence_id']}: naturalness={s['naturalness']:.2f}")
"""

from typing import Any, Dict, List

import numpy as np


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


def polygraph_score(
    sequences: List[str],
    reference_set: str = "zebrafish_cre_catalog",
    embedding_model: str = "kmer",
    k: int = 6,
    percentile_threshold: float = 90.0,
    allow_synthetic: bool = False,
    synthetic_seed: int = 42,
) -> Dict[str, Any]:
    """
    Score sequence "naturalness" against a real reference CRE catalog.

    Thin adapter over ``agenticcre.polygraph.scoring.quick_ood_score`` (the
    engine) that preserves the legacy ``polygraph_score`` return contract for
    existing consumers (``agent.py``, ``client.py``, ``cli/orchestrator.py``,
    all of which read ``scores[0]["naturalness"]``). The naturalness score
    indicates how similar a designed sequence is to natural regulatory
    sequences: higher = more natural (in-distribution vs. the reference set).

    Args:
        sequences: List of DNA sequences to score
        reference_set: Name of a real reference set understood by
                       ``agenticcre.polygraph.reference`` (default:
                       "zebrafish_cre_catalog" — ~5000 natural zebrafish
                       promoter + distal-enhancer windows). Also accepts a
                       path to a custom reference TSV.
        embedding_model: Retained for signature stability; the engine always
                         uses k-mer embeddings internally.
        k: K-mer size passed through to the engine.
        percentile_threshold: Retained for signature stability (unused by the
                               engine-backed contract; no natural/synthetic
                               classification is performed here — use
                               ``ood_percentile`` per-sequence instead).
        allow_synthetic: No-op, retained only for signature stability. The
                         synthetic (random-GC) fallback has been removed —
                         this tool ALWAYS fails closed on a missing real
                         reference, regardless of this flag.
        synthetic_seed: No-op, retained only for signature stability (paired
                        with allow_synthetic; no synthetic path remains).

    Returns:
        Dict with:
            - scores: List of score dicts, each containing:
                - sequence_id: Index of sequence
                - naturalness: 1 - ood_percentile/100 (0-1, higher = more natural)
                - synthetic_distance: k-NN k-mer distance to the reference set
                - nearest_distance: distance to the single nearest reference
                - ood_percentile: engine OOD percentile (0-100)
            - mean_naturalness: Mean naturalness across all sequences
            - n_sequences: Number of input sequences
            - reference_set: Which reference set was used
            - reference_available: True if the real reference set was loaded;
              False on the fail-closed path (see below).
            - simulated_reference: Always False — the synthetic-reference path
              has been removed entirely.
            - distribution: The engine's aggregate summary statistics.

        FAIL-CLOSED: if the reference set is missing/unknown, returns instead
        ``{"error": <str>, "scores": [], "reference_available": False,
        "simulated_reference": False, "reference_set": <str>}`` — no
        fabricated naturalness. Callers must check ``reference_available``
        before trusting ``naturalness``.

    Example:
        >>> result = polygraph_score(["ATCGATCG" * 50])
        >>> print(f"Naturalness: {result['scores'][0]['naturalness']:.2f}")
    """
    if not sequences:
        return {"error": "No sequences provided", "scores": []}

    from agenticcre.polygraph.scoring import quick_ood_score
    from agenticcre.polygraph.reference import load_reference_sequences

    try:
        load_reference_sequences(reference_set, max_sequences=1)  # fail-closed probe
    except (FileNotFoundError, ValueError) as e:
        return {
            "error": f"{reference_set} reference not available: {e}",
            "scores": [],
            "reference_available": False,
            "simulated_reference": False,
            "reference_set": reference_set,
        }

    engine_result = quick_ood_score(
        sequences, reference_set=reference_set, k=k, compute_edit_distance=False
    )

    scores = []
    for s in engine_result["per_sequence"]:
        naturalness = 1.0 - s["ood_percentile"] / 100.0  # higher = more natural
        scores.append({
            "sequence_id": s["sequence_idx"],
            "naturalness": round(naturalness, 6),
            "synthetic_distance": s["kmer_knn_distance"],
            "nearest_distance": s["nearest_ref_distance"],
            "ood_percentile": s["ood_percentile"],
        })

    mean_naturalness = sum(x["naturalness"] for x in scores) / len(scores)

    return {
        "scores": scores,
        "mean_naturalness": round(mean_naturalness, 6),
        "n_sequences": len(sequences),
        "reference_set": reference_set,
        "reference_available": True,
        "simulated_reference": False,
        "distribution": engine_result["summary"],
    }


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
            "Score the 'naturalness' of designed DNA sequences against a real "
            "reference CRE catalog (thin adapter over quick_ood_score). Returns "
            "a 0-1 naturalness score where higher values indicate the sequence is "
            "more in-distribution vs. natural regulatory elements. FAILS CLOSED: "
            "if the reference_set is missing/unknown, it returns an error "
            "(reference_available=False) rather than a score. Prefer "
            "quick_ood_score for the primary naturalness/OOD check (same engine, "
            "richer output); use this tool only when the legacy naturalness "
            "contract is needed."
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
                    "default": "zebrafish_cre_catalog",
                    "enum": [
                        "zebrafish_cre_catalog",
                        "zebrafish_atac",
                        "decima_train",
                        "decima_fullwindow",
                        "decima_systematic"
                    ]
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
