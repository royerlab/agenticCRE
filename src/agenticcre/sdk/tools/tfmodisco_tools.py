"""
TFmodisco Motif Discovery Tools for Claude Agent SDK Integration.

This module provides tools for de novo motif discovery using TFmodisco
(Transcription Factor Motif Discovery via Clustering of Importance Scores).
TFmodisco discovers recurring patterns in importance scores from models
like ISM or gradient-based attribution.

TF-MoDISco runs through the modiscolite package. gReLU 1.1.0 wraps the same
package in grelu.interpret.modisco, but that entry point needs a model object,
and these tools receive precomputed importance scores instead. When modiscolite
is absent, tfmodisco_discover groups identical 11-mers and marks the result
with fallback_used=True and method="exact_11mer_clusters". Read the method
field before you cite a pattern as a TF-MoDISco motif.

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

# Every payload this module returns carries one of these in its "method" field.
METHOD_TFMODISCO_LITE = "tfmodisco_lite"
METHOD_KMER_FALLBACK = "exact_11mer_clusters"

# modiscolite 2.4.0 defaults min_metacluster_size to 100. That threshold is
# sized for genome-wide peak sets, and at it this tool returns no patterns on
# the input it is actually called with: 40 sequences of 300 bp with one planted
# motif give 0 patterns at 100 and 1 pattern at 20, measured on modiscolite
# 2.4.0. A tool whose real path returns nothing at its own documented defaults
# is no better than the fallback it replaced, so the default is 20 here and the
# parameter is exposed on the signature, the API schema and the MCP schema.
DEFAULT_MIN_METACLUSTER_SIZE = 20

FALLBACK_NOTE = (
    "TF-MoDISco did not run. These patterns are groups of identical 11-mers taken "
    "from high-importance windows. They are not TF-MoDISco motifs and must not be "
    "reported as such. Install the modisco-lite package to run TF-MoDISco."
)


def tfmodisco_discover(
    sequences: List[str],
    ism_scores: Optional[Union[np.ndarray, List]] = None,
    attributions: Optional[Union[np.ndarray, List]] = None,
    top_n_patterns: int = 20,
    min_seqlets: int = 10,
    sliding_window_size: int = 21,
    flank_size: int = 10,
    min_metacluster_size: int = DEFAULT_MIN_METACLUSTER_SIZE,
    verbose: bool = True,
    modisco_kwargs: Optional[Dict[str, Any]] = None,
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
        min_metacluster_size: Seqlets a metacluster needs before TF-MoDISco
                       clusters it (default: 20). modiscolite 2.4.0 defaults
                       this to 100, which is sized for genome-wide peak sets
                       and returns nothing on the tens of designed sequences
                       this tool is called with. Measured on 40 sequences of
                       300 bp carrying one planted motif: 0 patterns at 100,
                       1 pattern at 20. Raise it for genome-scale input.
        verbose: Print progress messages
        modisco_kwargs: Extra keyword arguments passed through to
                       modiscolite.tfmodisco.TFMoDISco. Use this to change
                       min_metacluster_size, n_leiden_runs and the other
                       TF-MoDISco settings this signature does not expose.

    Returns:
        Dict with:
            - method: "tfmodisco_lite" when TF-MoDISco ran, or
                     "exact_11mer_clusters" when the fallback ran
            - fallback_used: True when the result is not from TF-MoDISco
            - patterns: List of discovered pattern dicts, each containing:
                - pattern_id: Unique pattern identifier
                - method: Same label as the top-level method field
                - consensus: Consensus sequence
                - n_seqlets: Number of contributing seqlets
                - cwm: Contribution weight matrix (shape: motif_len, 4)
                - pfm: Position frequency matrix (shape: motif_len, 4)
                - ic: Information content (bits)
                - seqlet_positions: List of (seq_idx, start, end) tuples
            - n_patterns: Total patterns discovered
            - n_sequences: Number of input sequences
            - summary: Text summary of results

    Read the method field before citing a pattern as a TF-MoDISco motif.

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
        return _input_error("Must provide either ism_scores or attributions", sequences)

    # Use provided scores
    scores = ism_scores if ism_scores is not None else attributions
    if isinstance(scores, list):
        scores = np.array(scores)

    if len(sequences) == 0:
        return _input_error("No sequences provided", sequences)

    # Check the input before picking a method. Ragged sequences and a score
    # array of the wrong shape are errors on both paths, so they must not reach
    # the 11-mer fallback and come back as patterns.
    try:
        one_hot = _one_hot_encode(sequences)
    except ValueError as exc:
        return _input_error(str(exc), sequences)

    try:
        scores = np.asarray(scores, dtype="float32")
    except (TypeError, ValueError) as exc:
        return _input_error(f"importance scores are not a numeric array: {exc}", sequences)

    if scores.shape != one_hot.shape:
        return _input_error(
            f"importance scores have shape {tuple(scores.shape)} but the sequences "
            f"one-hot encode to {tuple(one_hot.shape)} (n_seqs, seq_len, 4)",
            sequences,
        )

    # TF-MoDISco itself lives in modiscolite. gReLU 1.1.0 calls the same package
    # from grelu.interpret.modisco, but that entry point needs a model object,
    # and this tool receives precomputed importance scores instead.
    try:
        from modiscolite.tfmodisco import TFMoDISco
    except ImportError as exc:
        if verbose:
            print(f"modiscolite not available ({exc}); using the 11-mer fallback")
        return _extract_patterns_fallback(
            sequences,
            scores,
            top_n_patterns,
            min_seqlets,
            verbose,
            reason=f"modiscolite is not importable: {exc}",
        )

    # modiscolite 2.4.0 sums contributions over axis 2, so it wants (N, L, 4).
    call_kwargs: Dict[str, Any] = dict(modisco_kwargs or {})
    call_kwargs.setdefault("sliding_window_size", sliding_window_size)
    call_kwargs.setdefault("flank_size", flank_size)
    call_kwargs.setdefault("final_min_cluster_size", min_seqlets)
    call_kwargs.setdefault("min_metacluster_size", min_metacluster_size)

    if verbose:
        print(f"Running TF-MoDISco on {len(sequences)} sequences...")

    try:
        pos_patterns, neg_patterns = TFMoDISco(
            one_hot=one_hot,
            hypothetical_contribs=scores,
            **call_kwargs,
        )
    except Exception as e:
        return {
            "error": f"TF-MoDISco failed: {str(e)}",
            "method": METHOD_TFMODISCO_LITE,
            "fallback_used": False,
            "n_patterns": 0,
            "patterns": [],
            "n_sequences": len(sequences),
        }

    processed_patterns = []
    for sign, group in (("positive", pos_patterns), ("negative", neg_patterns)):
        for pattern in group or []:
            processed_patterns.append(_pattern_from_modiscolite(pattern, sign))

    processed_patterns.sort(key=lambda p: p["n_seqlets"], reverse=True)
    processed_patterns = processed_patterns[:top_n_patterns]
    for i, pattern in enumerate(processed_patterns):
        pattern["pattern_id"] = f"pattern_{i}"

    version = _modiscolite_version()
    return {
        "patterns": processed_patterns,
        "n_patterns": len(processed_patterns),
        "n_sequences": len(sequences),
        "min_seqlets": min_seqlets,
        "method": METHOD_TFMODISCO_LITE,
        "fallback_used": False,
        "modiscolite_version": version,
        "n_positive_patterns": len(pos_patterns or []),
        "n_negative_patterns": len(neg_patterns or []),
        "modisco_kwargs": call_kwargs,
        "summary": (
            f"TF-MoDISco (modiscolite {version}) found {len(processed_patterns)} "
            f"patterns in {len(sequences)} sequences"
        ),
    }


def _input_error(message: str, sequences: List[str]) -> Dict[str, Any]:
    """Return an error payload for input that no method can process."""
    return {
        "error": message,
        "method": None,
        "fallback_used": False,
        "n_patterns": 0,
        "patterns": [],
        "n_sequences": len(sequences),
    }


def _modiscolite_version() -> Optional[str]:
    """Report the installed modiscolite version, or None if it is absent."""
    try:
        import modiscolite
    except ImportError:
        return None
    return getattr(modiscolite, "__version__", None)


def _one_hot_encode(sequences: List[str]) -> np.ndarray:
    """One-hot encode equal-length DNA sequences to shape (n_seqs, seq_len, 4).

    Any base outside ACGT becomes an all-zero row.
    """
    lengths = {len(seq) for seq in sequences}
    if len(lengths) != 1:
        raise ValueError(
            "TF-MoDISco needs sequences of one length; got lengths "
            f"{sorted(lengths)}"
        )

    n_seqs = len(sequences)
    seq_len = lengths.pop()

    codes = np.frombuffer(
        "".join(sequences).upper().encode("ascii", errors="replace"),
        dtype=np.uint8,
    )
    lookup = np.full(256, -1, dtype=np.int16)
    for base, index in (("A", 0), ("C", 1), ("G", 2), ("T", 3)):
        lookup[ord(base)] = index
    indices = lookup[codes]

    flat = np.zeros((n_seqs * seq_len, 4), dtype="float32")
    keep = indices >= 0
    flat[np.nonzero(keep)[0], indices[keep]] = 1.0
    return flat.reshape(n_seqs, seq_len, 4)


def _pattern_from_modiscolite(pattern: Any, sign: str) -> Dict[str, Any]:
    """Convert one modiscolite SeqletSet into this tool's pattern dict."""
    pfm = np.asarray(pattern.sequence, dtype=float)
    cwm = getattr(pattern, "contrib_scores", None)
    cwm = None if cwm is None else np.asarray(cwm, dtype=float)
    seqlets = list(getattr(pattern, "seqlets", []))

    return {
        "pattern_id": None,
        "method": METHOD_TFMODISCO_LITE,
        "sign": sign,
        "consensus": _pfm_to_consensus(pfm),
        "n_seqlets": len(seqlets),
        "cwm": cwm.tolist() if cwm is not None else None,
        "pfm": pfm.tolist(),
        "ic": float(_compute_ic(pfm)),
        "seqlet_positions": [
            (int(s.example_idx), int(s.start), int(s.end)) for s in seqlets
        ],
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
    reason: str = "",
) -> Dict[str, Any]:
    """
    Group identical 11-mers when TF-MoDISco cannot run.

    This takes 11-base windows whose mean importance is above the 90th percentile
    and groups the ones whose sequence matches exactly. It is not TF-MoDISco and
    the payload it returns says so.
    """
    if verbose:
        print("Grouping exact 11-mers (TF-MoDISco did not run)")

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
            "pattern_id": f"kmer_cluster_{i}",
            "method": METHOD_KMER_FALLBACK,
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
        "method": METHOD_KMER_FALLBACK,
        "fallback_used": True,
        "fallback_reason": reason,
        "note": FALLBACK_NOTE,
        "summary": (
            f"Grouped {len(patterns)} exact 11-mer clusters from {len(seqlets)} "
            f"high-importance windows; TF-MoDISco did not run"
        ),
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

    Each interpretation carries the method field of the pattern it came from,
    because this payload is what lands in a report. A pattern from the 11-mer
    fallback is not a TF-MoDISco motif and must not be read as one.

    Args:
        patterns: List of pattern dicts from tfmodisco_discover
        compare_to_jaspar: If True, compare patterns to JASPAR database

    Returns:
        Dict with:
            - interpretations: One dict per pattern, each with pattern_id,
              method, consensus, n_seqlets, ic and potential_tfs
            - methods: The distinct method labels the patterns carry, with
              "unknown" for a pattern that carries none
            - fallback_used: True if any pattern came from the 11-mer fallback,
              False if every pattern came from TF-MoDISco, None if the patterns
              do not say
            - n_patterns, total_seqlets, avg_information_content, summary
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
            # Issue #477: without this field the fallback label never reaches
            # the report, and only the kmer_cluster_ prefix on the pattern id
            # is left to tell a reader that TF-MoDISco did not run.
            "method": pattern.get("method"),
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

    methods = sorted({pattern.get("method") or "unknown" for pattern in patterns})
    if METHOD_KMER_FALLBACK in methods:
        fallback_used = True
    elif methods == [METHOD_TFMODISCO_LITE]:
        fallback_used = False
    else:
        fallback_used = None

    summary = f"Interpreted {len(patterns)} patterns with {total_seqlets} total seqlets"
    if fallback_used is True:
        summary += (
            "; at least one pattern is a group of identical 11-mers, not a "
            "TF-MoDISco motif"
        )
    elif fallback_used is None:
        summary += "; the patterns carry no method field, so it is not recorded "
        summary += "whether TF-MoDISco ran"

    return {
        "interpretations": interpretations,
        "n_patterns": len(patterns),
        "methods": methods,
        "fallback_used": fallback_used,
        "total_seqlets": total_seqlets,
        "avg_information_content": float(avg_ic),
        "summary": summary,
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
            "De novo motif discovery. Runs TF-MoDISco through the modiscolite "
            "package on the importance scores you supply (from ISM or gradients) "
            "to find recurring sequence patterns. If modiscolite is missing, the "
            "tool instead groups identical 11-mers from high-importance windows "
            "and returns fallback_used=true with method='exact_11mer_clusters'. "
            "Read the method field before you cite a pattern as a TF-MoDISco motif."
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
                },
                "min_metacluster_size": {
                    "type": "integer",
                    "description": (
                        "Seqlets a metacluster needs before TF-MoDISco clusters "
                        "it. Default 20, below modiscolite's own 100, which "
                        "finds nothing on a few dozen designed sequences. Raise "
                        "it for genome-scale input."
                    ),
                    "default": 20
                }
            },
            "required": ["sequences"]
        }
    },
    {
        "name": "interpret_tfmodisco_results",
        "description": (
            "Interpret TFmodisco patterns by comparing to known JASPAR motifs. "
            "Identifies potential transcription factor matches for discovered "
            "patterns. Every interpretation carries the method field of its "
            "pattern, and the payload carries fallback_used; read them before "
            "you call any of these a TF-MoDISco motif."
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
