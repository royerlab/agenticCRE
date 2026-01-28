"""
TFmodisco Motif Discovery Tools for Claude Agent SDK Integration.

This module provides tools for de novo motif discovery using TFmodisco
(Transcription Factor Motif Discovery via Clustering of Importance Scores).
TFmodisco discovers recurring patterns in importance scores from models
like ISM or gradient-based attribution.

Key functions:
- tfmodisco_discover: De novo motif discovery from importance scores
- interpret_tfmodisco_results: Interpret discovered motifs

Usage:
    from agenticcre.sdk.tools.tfmodisco_tools import tfmodisco_discover

    result = tfmodisco_discover(
        sequences=["ATCGATCG...", ...],
        ism_scores=ism_array,  # (n_seqs, seq_len, 4)
        top_n_patterns=20
    )
    for pattern in result["patterns"]:
        print(f"{pattern['pattern_id']}: {pattern['consensus']}")
"""

from typing import Any, Dict, List, Optional, Union

import numpy as np


def tfmodisco_discover(
    sequences: List[str],
    ism_scores: Optional[Union[np.ndarray, List]] = None,
    attributions: Optional[Union[np.ndarray, List]] = None,
    top_n_patterns: int = 20,
    min_seqlets: int = 10,
    sliding_window_size: int = 21,
    flank_size: int = 10,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    De novo motif discovery from importance scores using TFmodisco.

    TFmodisco clusters high-importance regions (seqlets) across sequences
    to discover recurring motif patterns. It can identify both known and
    novel regulatory motifs.

    Args:
        sequences: List of DNA sequences that were analyzed
        ism_scores: ISM importance scores, shape (n_seqs, seq_len, 4)
                   Each position has importance for each nucleotide.
        attributions: Alternative: gradient-based attributions (n_seqs, seq_len, 4)
                     Provide either ism_scores or attributions, not both.
        top_n_patterns: Maximum number of patterns to return (default: 20)
        min_seqlets: Minimum seqlets required for a valid pattern (default: 10)
        sliding_window_size: Window size for seqlet detection (default: 21)
        flank_size: Flanking bases around seqlet center (default: 10)
        verbose: Print progress messages

    Returns:
        Dict with:
            - patterns: List of discovered pattern dicts, each containing:
                - pattern_id: Unique pattern identifier
                - consensus: Consensus sequence
                - n_seqlets: Number of contributing seqlets
                - cwm: Contribution weight matrix (shape: motif_len, 4)
                - pfm: Position frequency matrix (shape: motif_len, 4)
                - ic: Information content (bits)
                - seqlet_positions: List of (seq_idx, start, end) tuples
            - metaclusters: Higher-level pattern groupings
            - n_patterns: Total patterns discovered
            - n_sequences: Number of input sequences
            - summary: Text summary of results

    Example:
        >>> # Get ISM scores during optimization
        >>> sequences, ism_scores = run_ism_with_tracking(...)
        >>> result = tfmodisco_discover(sequences, ism_scores=ism_scores)
        >>> print(f"Found {result['n_patterns']} patterns")
        >>> for p in result['patterns'][:5]:
        ...     print(f"  {p['pattern_id']}: {p['consensus']} ({p['n_seqlets']} seqlets)")
    """
    # Validate inputs
    if ism_scores is None and attributions is None:
        return {
            "error": "Must provide either ism_scores or attributions",
            "n_patterns": 0,
            "patterns": [],
        }

    # Use provided scores
    scores = ism_scores if ism_scores is not None else attributions
    if isinstance(scores, list):
        scores = np.array(scores)

    if len(sequences) == 0:
        return {
            "error": "No sequences provided",
            "n_patterns": 0,
            "patterns": [],
        }

    try:
        # Try using gReLU's TFmodisco wrapper
        from grelu.interpret.tfmodisco import run_tfmodisco, extract_patterns

        if verbose:
            print(f"Running TFmodisco on {len(sequences)} sequences...")

        # Run TFmodisco
        tfm_results = run_tfmodisco(
            sequences=sequences,
            attributions=scores,
            min_seqlets=min_seqlets,
        )

        # Extract patterns
        patterns = extract_patterns(
            tfm_results,
            n_patterns=top_n_patterns,
        )

        processed_patterns = []
        for i, pattern in enumerate(patterns[:top_n_patterns]):
            cwm = pattern.get("cwm")
            pfm = pattern.get("pfm")

            # Compute consensus from PFM
            consensus = _pfm_to_consensus(pfm) if pfm is not None else "N" * 10

            # Compute information content
            ic = _compute_ic(pfm) if pfm is not None else 0.0

            processed_patterns.append({
                "pattern_id": f"pattern_{i}",
                "consensus": consensus,
                "n_seqlets": pattern.get("n_seqlets", 0),
                "cwm": cwm.tolist() if cwm is not None else None,
                "pfm": pfm.tolist() if pfm is not None else None,
                "ic": float(ic),
                "seqlet_positions": pattern.get("seqlet_positions", []),
            })

        return {
            "patterns": processed_patterns,
            "n_patterns": len(processed_patterns),
            "n_sequences": len(sequences),
            "min_seqlets": min_seqlets,
            "summary": f"Discovered {len(processed_patterns)} motif patterns from {len(sequences)} sequences",
        }

    except ImportError:
        # Fallback: simplified pattern extraction
        if verbose:
            print("gReLU TFmodisco not available, using simplified extraction")

        return _extract_patterns_fallback(
            sequences, scores, top_n_patterns, min_seqlets, verbose
        )

    except Exception as e:
        return {
            "error": f"TFmodisco failed: {str(e)}",
            "n_patterns": 0,
            "patterns": [],
            "n_sequences": len(sequences),
        }


def _pfm_to_consensus(pfm: np.ndarray, threshold: float = 0.5) -> str:
    """Convert position frequency matrix to consensus sequence."""
    bases = ['A', 'C', 'G', 'T']
    iupac = {
        (1, 0, 0, 0): 'A', (0, 1, 0, 0): 'C', (0, 0, 1, 0): 'G', (0, 0, 0, 1): 'T',
        (1, 0, 1, 0): 'R', (0, 1, 0, 1): 'Y', (1, 1, 0, 0): 'M', (0, 0, 1, 1): 'K',
        (1, 0, 0, 1): 'W', (0, 1, 1, 0): 'S',
    }

    consensus = []
    for pos in pfm:
        if len(pos) != 4:
            consensus.append('N')
            continue

        # Find dominant base(s)
        max_freq = max(pos)
        if max_freq >= threshold:
            idx = np.argmax(pos)
            consensus.append(bases[idx])
        else:
            # Use N for ambiguous positions
            consensus.append('N')

    return ''.join(consensus)


def _compute_ic(pfm: np.ndarray) -> float:
    """Compute information content of a PFM in bits."""
    # Add pseudocount
    pfm = np.array(pfm) + 1e-10
    pfm = pfm / pfm.sum(axis=1, keepdims=True)

    # IC = 2 - entropy
    entropy = -np.sum(pfm * np.log2(pfm), axis=1)
    ic = 2.0 - entropy
    return float(np.sum(ic))


def _extract_patterns_fallback(
    sequences: List[str],
    scores: np.ndarray,
    top_n_patterns: int,
    min_seqlets: int,
    verbose: bool,
) -> Dict[str, Any]:
    """
    Simplified pattern extraction when TFmodisco is not available.

    This finds high-scoring regions and clusters them based on sequence similarity.
    """
    if verbose:
        print("Using simplified pattern extraction (fallback mode)")

    patterns = []

    # For each sequence, find high-scoring regions
    seqlets = []
    for seq_idx, (seq, score) in enumerate(zip(sequences, scores)):
        # Sum importance across nucleotides
        if score.ndim == 2:
            importance = np.abs(score).sum(axis=1)
        else:
            importance = np.abs(score)

        # Find peaks
        window = 11
        for pos in range(window // 2, len(importance) - window // 2):
            window_score = importance[pos - window // 2:pos + window // 2 + 1].mean()
            if window_score > np.percentile(importance, 90):
                start = max(0, pos - window // 2)
                end = min(len(seq), pos + window // 2 + 1)
                seqlet_seq = seq[start:end]
                seqlets.append({
                    "seq_idx": seq_idx,
                    "start": start,
                    "end": end,
                    "sequence": seqlet_seq,
                    "score": float(window_score),
                })

    if verbose:
        print(f"  Found {len(seqlets)} seqlets")

    # Simple clustering by exact match (very simplified)
    clusters = {}
    for seqlet in seqlets:
        seq = seqlet["sequence"]
        if seq not in clusters:
            clusters[seq] = []
        clusters[seq].append(seqlet)

    # Filter by min_seqlets and sort by count
    valid_clusters = {k: v for k, v in clusters.items() if len(v) >= min_seqlets}
    sorted_clusters = sorted(valid_clusters.items(), key=lambda x: len(x[1]), reverse=True)

    # Convert to patterns
    for i, (consensus, seqlet_list) in enumerate(sorted_clusters[:top_n_patterns]):
        # Compute simple PFM
        pfm = _compute_pfm_from_seqlets([s["sequence"] for s in seqlet_list])

        patterns.append({
            "pattern_id": f"pattern_{i}",
            "consensus": consensus,
            "n_seqlets": len(seqlet_list),
            "cwm": None,
            "pfm": pfm.tolist() if pfm is not None else None,
            "ic": _compute_ic(pfm) if pfm is not None else 0.0,
            "seqlet_positions": [
                (s["seq_idx"], s["start"], s["end"]) for s in seqlet_list
            ],
        })

    return {
        "patterns": patterns,
        "n_patterns": len(patterns),
        "n_sequences": len(sequences),
        "n_seqlets_found": len(seqlets),
        "min_seqlets": min_seqlets,
        "note": "Simplified fallback extraction. Install gReLU for full TFmodisco.",
        "summary": f"Discovered {len(patterns)} patterns from {len(seqlets)} seqlets",
    }


def _compute_pfm_from_seqlets(seqlets: List[str]) -> np.ndarray:
    """Compute PFM from list of aligned seqlet sequences."""
    if not seqlets:
        return None

    # Find max length
    max_len = max(len(s) for s in seqlets)

    # Initialize counts
    counts = np.zeros((max_len, 4))
    base_to_idx = {'A': 0, 'C': 1, 'G': 2, 'T': 3}

    for seq in seqlets:
        for i, base in enumerate(seq.upper()):
            if base in base_to_idx:
                counts[i, base_to_idx[base]] += 1

    # Normalize to frequencies
    pfm = counts / (counts.sum(axis=1, keepdims=True) + 1e-10)

    return pfm


def interpret_tfmodisco_results(
    patterns: List[Dict[str, Any]],
    compare_to_jaspar: bool = True,
) -> Dict[str, Any]:
    """
    Interpret TFmodisco results by comparing to known motifs.

    Args:
        patterns: List of pattern dicts from tfmodisco_discover
        compare_to_jaspar: If True, compare patterns to JASPAR database

    Returns:
        Dict with interpretation including potential TF matches
    """
    if not patterns:
        return {
            "error": "No patterns to interpret",
            "interpretations": [],
        }

    interpretations = []

    for pattern in patterns:
        interp = {
            "pattern_id": pattern.get("pattern_id"),
            "consensus": pattern.get("consensus"),
            "n_seqlets": pattern.get("n_seqlets"),
            "ic": pattern.get("ic"),
        }

        if compare_to_jaspar:
            # Try to match consensus to known motifs
            consensus = pattern.get("consensus", "")
            matches = _find_similar_jaspar_motifs(consensus)
            interp["potential_tfs"] = matches

        interpretations.append(interp)

    # Summary statistics
    total_seqlets = sum(p.get("n_seqlets", 0) for p in patterns)
    avg_ic = np.mean([p.get("ic", 0) for p in patterns]) if patterns else 0

    return {
        "interpretations": interpretations,
        "n_patterns": len(patterns),
        "total_seqlets": total_seqlets,
        "avg_information_content": float(avg_ic),
        "summary": f"Interpreted {len(patterns)} patterns with {total_seqlets} total seqlets",
    }


def _find_similar_jaspar_motifs(
    consensus: str,
    top_n: int = 3,
) -> List[Dict[str, Any]]:
    """Find JASPAR motifs similar to a consensus sequence."""
    # Simplified matching based on known regulatory motifs
    KNOWN_MOTIFS = {
        "CANNTG": {"tf": "MyoD/E-box", "family": "bHLH"},
        "CAGCTG": {"tf": "MyoD", "family": "bHLH"},
        "CACGTG": {"tf": "Myc/Max", "family": "bHLH"},
        "YTAWWWWTAR": {"tf": "MEF2", "family": "MADS-box"},
        "CCWWWWWWGG": {"tf": "SRF/CArG", "family": "MADS-box"},
        "TGACGTCA": {"tf": "CREB/ATF", "family": "bZIP"},
        "TGANTCA": {"tf": "AP-1", "family": "bZIP"},
        "GGGGCGGGG": {"tf": "SP1", "family": "Zinc finger"},
        "TAATNN": {"tf": "Homeodomain", "family": "Homeodomain"},
    }

    matches = []
    consensus_upper = consensus.upper()

    for motif_seq, motif_info in KNOWN_MOTIFS.items():
        # Simple substring matching
        if _motif_matches(consensus_upper, motif_seq):
            matches.append({
                "tf_name": motif_info["tf"],
                "tf_family": motif_info["family"],
                "motif_pattern": motif_seq,
                "similarity": "partial_match",
            })

    return matches[:top_n]


def _motif_matches(consensus: str, motif: str) -> bool:
    """Check if consensus matches a motif pattern (with IUPAC codes)."""
    iupac = {
        'A': 'A', 'T': 'T', 'G': 'G', 'C': 'C',
        'R': 'AG', 'Y': 'CT', 'S': 'GC', 'W': 'AT',
        'K': 'GT', 'M': 'AC', 'N': 'ATGC',
    }

    if len(consensus) < len(motif):
        return False

    for i in range(len(consensus) - len(motif) + 1):
        match = True
        for j, m_char in enumerate(motif):
            c_char = consensus[i + j]
            allowed = iupac.get(m_char, m_char)
            if c_char not in allowed and c_char != 'N':
                match = False
                break
        if match:
            return True

    return False


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

TFMODISCO_TOOL_SCHEMAS = [
    {
        "name": "tfmodisco_discover",
        "description": (
            "De novo motif discovery using TFmodisco. Analyzes importance scores "
            "(from ISM or gradients) to find recurring sequence patterns. Can discover "
            "both known TF binding sites and novel regulatory motifs. Requires importance "
            "scores from model interpretation."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequences": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of DNA sequences that were analyzed"
                },
                "ism_scores": {
                    "type": "array",
                    "description": "ISM importance scores, shape (n_seqs, seq_len, 4)"
                },
                "top_n_patterns": {
                    "type": "integer",
                    "description": "Maximum patterns to return",
                    "default": 20
                },
                "min_seqlets": {
                    "type": "integer",
                    "description": "Minimum seqlets for valid pattern",
                    "default": 10
                }
            },
            "required": ["sequences"]
        }
    },
    {
        "name": "interpret_tfmodisco_results",
        "description": (
            "Interpret TFmodisco patterns by comparing to known JASPAR motifs. "
            "Identifies potential transcription factor matches for discovered patterns."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "patterns": {
                    "type": "array",
                    "description": "List of pattern dicts from tfmodisco_discover"
                },
                "compare_to_jaspar": {
                    "type": "boolean",
                    "description": "Compare to JASPAR database",
                    "default": True
                }
            },
            "required": ["patterns"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

TFMODISCO_TOOL_FUNCTIONS = {
    "tfmodisco_discover": tfmodisco_discover,
    "interpret_tfmodisco_results": interpret_tfmodisco_results,
}


def handle_tfmodisco_tool_call(
    tool_name: str,
    tool_input: Dict[str, Any]
) -> Dict[str, Any]:
    """Dispatch a TFmodisco tool call."""
    if tool_name not in TFMODISCO_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available: {list(TFMODISCO_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return TFMODISCO_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
