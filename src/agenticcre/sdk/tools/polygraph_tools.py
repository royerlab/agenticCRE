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

from typing import Any, Dict, List, Optional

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
    organism: Optional[str] = None,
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
        organism: Organism the SEQUENCES were designed for — the genome the
                  design is intended for, not the reference set's species
                  ("zebrafish", "human", "mouse"; aliases and assembly names
                  are accepted). Every reference set in this repo is
                  zebrafish, so a declared mammalian organism FAILS CLOSED
                  instead of returning a cross-species number. Optional in
                  Python so the two in-repo callers keep working; REQUIRED in
                  the agent-facing tool schema (mcp/analysis_server.py).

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
            - reference_organism: Organism the reference set was built from
              ("zebrafish" for every bundled set; None for a custom TSV).
            - requested_organism: Canonicalised ``organism``, or None.
            - organism_verified: True only when the caller declared an
              organism that matches ``reference_organism``. False means the
              naturalness value has NOT been species-checked.
            - organism_caveat: Present only when organism_verified is False
              and scoring proceeded anyway.
            - reference_available: True if the real reference set was loaded
              AND the species checks out; False on either fail-closed path
              (see below).
            - simulated_reference: Always False — the synthetic-reference path
              has been removed entirely.
            - distribution: The engine's aggregate summary statistics.

        FAIL-CLOSED, TWO DISTINCT REASONS. Both return
        ``{"error": <str>, "scores": [], "reference_available": False,
        "simulated_reference": False, "reference_set": <str>,
        "naturalness_unavailable_reason": <code>}`` and no fabricated
        naturalness:

        1. ``reference_asset_missing`` — the reference set is unknown or its
           file is absent.
        2. ``species_mismatch`` / ``unrecognised_organism`` — ``organism``
           names an organism the reference set was not built from, or a name
           outside the accepted vocabulary. A present zebrafish TSV passes
           check 1, so without this guard a human design scored 0.084-0.5
           "naturalness" against zebrafish and was returned with
           ``reference_available: true`` (Run3 arms armA_X1/X3/X4,
           2026-08-02). Those values reached the composite QC verdict, not
           only the tool payload.

        ``reference_available`` therefore now has TWO meanings — the asset is
        missing, OR the species does not match. Its contract is unchanged:
        callers must check it before trusting ``naturalness``. Read
        ``naturalness_unavailable_reason`` to tell the two apart. That reason
        also distinguishes a run REFUSED on species from a run where
        naturalness was never checked at all, which look identical from
        ``scores == []`` alone.

    Example:
        >>> result = polygraph_score(["ATCGATCG" * 50])
        >>> print(f"Naturalness: {result['scores'][0]['naturalness']:.2f}")
    """
    if not sequences:
        return {"error": "No sequences provided", "scores": []}

    from agenticcre.polygraph.scoring import quick_ood_score
    from agenticcre.polygraph.reference import (
        check_reference_organism,
        load_reference_sequences,
    )

    # Species guard first, so a mammalian design is refused without touching
    # the filesystem. The comparison itself lives in polygraph/reference.py,
    # the single enforcement point shared with quick_ood_score.
    guard = check_reference_organism(reference_set, organism)
    organism_fields = {
        key: guard[key]
        for key in ("reference_organism", "requested_organism", "organism_verified")
    }
    if guard.get("error"):
        return {
            "error": guard["error"],
            "scores": [],
            "reference_available": False,
            "simulated_reference": False,
            "reference_set": reference_set,
            "naturalness_unavailable_reason": guard["unavailable_reason"],
            **organism_fields,
        }

    try:
        load_reference_sequences(reference_set, max_sequences=1)  # fail-closed probe
    except (FileNotFoundError, ValueError) as e:
        return {
            "error": f"{reference_set} reference not available: {e}",
            "scores": [],
            "reference_available": False,
            "simulated_reference": False,
            "reference_set": reference_set,
            "naturalness_unavailable_reason": "reference_asset_missing",
            **organism_fields,
        }

    engine_result = quick_ood_score(
        sequences,
        reference_set=reference_set,
        k=k,
        compute_edit_distance=False,
        organism=organism,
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

    result = {
        "scores": scores,
        "mean_naturalness": round(mean_naturalness, 6),
        "n_sequences": len(sequences),
        "reference_set": reference_set,
        "reference_available": True,
        "simulated_reference": False,
        "distribution": engine_result["summary"],
        **organism_fields,
    }
    if guard.get("caveat"):
        result["organism_caveat"] = guard["caveat"]
    return result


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
            "more in-distribution vs. natural regulatory elements. Every "
            "reference set is ZEBRAFISH, so declare the DESIGN's organism: a "
            "mammalian design fails closed instead of being scored against a "
            "zebrafish distribution. FAILS CLOSED: "
            "if the reference_set is missing/unknown, or if organism names an "
            "organism the reference set was not built from, it returns an "
            "error (reference_available=False) rather than a score. Prefer "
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
                    "description": (
                        "Real reference set to score naturalness against (default: "
                        "zebrafish_cre_catalog — ~5000 natural zebrafish promoter + "
                        "distal-enhancer windows)."
                    ),
                    "default": "zebrafish_cre_catalog",
                    "enum": [
                        "zebrafish_cre_catalog",
                        "zebrafish_atac",
                        "decima_train",
                        "decima_fullwindow",
                        "decima_systematic"
                    ]
                },
                "organism": {
                    "type": "string",
                    "description": (
                        "Organism this DESIGN is intended for (the genome the "
                        "sequence will be tested in), NOT the species of the "
                        "reference set. Every reference set here is "
                        "ZEBRAFISH, so 'human' or 'mouse' fails closed — no "
                        "mammalian naturalness reference exists, and there is "
                        "no other set to switch to."
                    ),
                    "enum": ["zebrafish", "human", "mouse"]
                }
            },
            "required": ["sequences", "organism"]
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
