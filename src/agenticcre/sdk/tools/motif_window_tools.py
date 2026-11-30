"""
Sliding-window motif scoring for biologist candidate selection.

For zebrafish, uses the cisBP_v2_danio_rerio consensus motif table
(115 motifs covering OTX/EN/GBX/LMX/DMBX/PAX and friends — closes the
JASPAR2024 MHB-driver gap). For human/mouse, delegates to the existing
``jaspar_scan`` (PWM-based, gReLU-backed).

Output is *signal only* — per-window per-TF hit counts and positions.
This tool intentionally does not produce mechanistic claims; the
biologist agent should hand the counts to the comp-biologist for
interpretation (role-boundary rule in the biologist SKILL).
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from typing import Any, Dict, Iterator, List, Optional, Tuple

import pandas as pd

from agenticcre.data import paths


def _cisbp_danio_path() -> Optional[str]:
    """Resolve the staged consensus CSV or the copy in the Zebrahub tree."""
    configured = paths.resolve("cisbp_danio_consensus")
    if configured:
        return configured
    base = paths.resolve("zebrahub_multiome_dir")
    if not base:
        return None
    return os.path.join(
        base,
        "data",
        "annotated_data",
        "objects_v2",
        "info_cisBP_v2_danio_rerio_motif_factors_consensus.csv",
    )


_IUPAC_TO_REGEX = {
    "A": "A", "C": "C", "G": "G", "T": "T",
    "a": "A", "c": "C", "g": "G", "t": "T",
    "n": "[ACGT]", "N": "[ACGT]",
    "r": "[AG]", "R": "[AG]",
    "y": "[CT]", "Y": "[CT]",
    "s": "[CG]", "S": "[CG]",
    "w": "[AT]", "W": "[AT]",
    "k": "[GT]", "K": "[GT]",
    "m": "[AC]", "M": "[AC]",
    "b": "[CGT]", "B": "[CGT]",
    "d": "[AGT]", "D": "[AGT]",
    "h": "[ACT]", "H": "[ACT]",
    "v": "[ACG]", "V": "[ACG]",
}

_COMPLEMENT = str.maketrans(
    "ACGTRYSWKMBDHVNacgtryswkmbdhvn",
    "TGCAYRSWMKVHDBNtgcayrswmkvhdbn",
)


def _revcomp(seq: str) -> str:
    return seq.translate(_COMPLEMENT)[::-1]


def _consensus_to_regex(consensus: str) -> Optional[str]:
    pieces: List[str] = []
    for ch in consensus:
        if ch not in _IUPAC_TO_REGEX:
            return None
        pieces.append(_IUPAC_TO_REGEX[ch])
    return "".join(pieces)


def _parse_tf_list(cell: Any) -> List[str]:
    """Parse the cisBP ``direct`` / ``indirect`` cells (CSV-joined TF lists)."""
    if not isinstance(cell, str) or not cell or cell.lower() == "none":
        return []
    return sorted({t.strip() for t in cell.split(",") if t.strip()})


@lru_cache(maxsize=1)
def _load_cisbp_zebrafish() -> List[Dict[str, Any]]:
    """Return ``[{motif, tfs, regex_fwd, regex_rev, length}]`` for cisBP_v2_danio_rerio.

    Motifs whose consensus contains unknown characters are skipped.
    """
    path = _cisbp_danio_path()
    if not path:
        raise FileNotFoundError(
            "The zebrafish cisBP consensus CSV must be supplied locally. Set "
            "AGENTICCRE_CISBP_DANIO_CONSENSUS to the CSV or configure "
            "AGENTICCRE_ZEBRAHUB_MULTIOME_DIR."
        )
    df = pd.read_csv(path)
    out: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        cons = str(row["consensus"])
        regex = _consensus_to_regex(cons)
        if regex is None or len(cons) < 4:
            continue
        rev = _consensus_to_regex(_revcomp(cons))
        if rev is None:
            continue
        # "direct" TFs are preferred; fall back to "indirect" if direct empty
        direct = _parse_tf_list(row.get("direct"))
        indirect = _parse_tf_list(row.get("indirect"))
        tfs = direct if direct else indirect
        out.append(
            {
                "motif": str(row["motif"]),
                "tfs": tfs,
                "direct_tfs": direct,
                "regex_fwd": re.compile(regex),
                "regex_rev": re.compile(rev),
                "length": len(cons),
            }
        )
    return out


def _overlapping_matches(pattern: re.Pattern, sequence: str) -> Iterator[re.Match]:
    """Retain every matching start position, including overlapping sites."""
    start = 0
    while True:
        match = pattern.search(sequence, start)
        if match is None:
            return
        yield match
        start = match.start() + 1


def _scan_cisbp(sequence: str) -> List[Dict[str, Any]]:
    """Return raw motif hits ``[{motif, tf, pos, strand, match}]`` on both strands."""
    seq = sequence.upper()
    hits: List[Dict[str, Any]] = []
    for entry in _load_cisbp_zebrafish():
        tf = entry["tfs"][0] if len(entry["tfs"]) == 1 else None
        for m in _overlapping_matches(entry["regex_fwd"], seq):
            hits.append(
                {
                    "motif": entry["motif"],
                    "tf": tf,
                    "tfs": entry["tfs"],
                    "pos": m.start(),
                    "end": m.end(),
                    "strand": "+",
                    "match": m.group(0),
                }
            )
        for m in _overlapping_matches(entry["regex_rev"], seq):
            hits.append(
                {
                    "motif": entry["motif"],
                    "tf": tf,
                    "tfs": entry["tfs"],
                    "pos": m.start(),
                    "end": m.end(),
                    "strand": "-",
                    "match": m.group(0),
                }
            )
    return hits


def _scan_jaspar(
    sequence: str, pval_threshold: float,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Adapt hits while retaining whether the requested scan actually ran."""
    from agenticcre.sdk.tools.jaspar_tools import jaspar_scan

    res = jaspar_scan(
        sequence=sequence,
        pval_threshold=pval_threshold,
        top_n=10_000,
        return_positions=True,
    )
    # These describe the scan of the full input, before windows are ranked.
    # A consensus fallback is useful only if it remains explicitly a fallback;
    # a failed scan cannot establish that any window contains zero motifs.
    provenance_fields = (
        "database_is_real", "p_values_available", "error", "warning",
        "pval_threshold", "pval_threshold_ignored", "multiple_testing_correction",
        "n_tests", "n_tests_basis", "ambiguous_base_policy",
        "n_hits_dropped_ambiguous_base", "n_hits_before_top_n",
    )
    metadata = {key: res[key] for key in provenance_fields if key in res}
    metadata["motif_db"] = res.get("database")
    metadata["n_motifs_in_db"] = res.get("n_motifs_in_db")
    if "error" in res:
        return [], metadata
    hits: List[Dict[str, Any]] = []
    for m in res.get("motifs", []):
        hits.append(
            {
                "motif": m.get("motif_id", ""),
                "tf": m.get("tf_name", ""),
                "tfs": [m.get("tf_name", "")],
                "pos": int(m.get("start", 0)),
                "end": int(m.get("end", 0)),
                "strand": m.get("strand", "+"),
                "match": m.get("matched_seq", ""),
            }
        )
    return hits, metadata


def _aggregate_window(
    hits: List[Dict[str, Any]],
    win_start: int,
    win_end: int,
    celltype_motifs: Optional[List[str]],
    include_positions: bool,
) -> Dict[str, Any]:
    per_tf: Dict[str, int] = {}
    per_motif: Dict[str, Dict[str, Any]] = {}
    hit_count = 0
    celltype_weighted = 0
    positions: List[Dict[str, Any]] = []
    if celltype_motifs:
        target_set = {t.lower() for t in celltype_motifs}
    else:
        target_set = set()
    for h in hits:
        if h["pos"] < win_start or h["pos"] >= win_end or h["end"] > win_end:
            continue
        hit_count += 1
        motif = h["motif"]
        if motif:
            if motif not in per_motif:
                per_motif[motif] = {"hit_count": 0, "tfs": list(h["tfs"])}
            per_motif[motif]["hit_count"] += 1
        tf = h["tf"]
        if tf:
            per_tf[tf] = per_tf.get(tf, 0) + 1
        if target_set:
            tfs_lower = {x.lower() for x in h["tfs"]}
            if tfs_lower & target_set:
                celltype_weighted += 1
        if include_positions:
            positions.append(
                {
                    "tf": tf,
                    "motif": motif,
                    "pos": h["pos"],
                    "end": h["end"],
                    "strand": h["strand"],
                    "match": h["match"],
                }
            )
    return {
        "hit_count": hit_count,
        "per_tf_counts": per_tf,
        "per_motif": per_motif,
        "celltype_weighted_count": celltype_weighted if celltype_motifs else None,
        "hit_positions": positions,
    }


def score_motif_windows(
    sequence: str,
    organism: str,
    window: int = 500,
    stride: int = 50,
    top_k: int = 3,
    celltype_motifs: Optional[List[str]] = None,
    pval_threshold: float = 1e-4,
    include_hit_positions: bool = True,
) -> Dict[str, Any]:
    """Slide a window over ``sequence`` and emit top-``top_k`` motif-rich windows.

    Args:
        sequence: DNA sequence (typically a peak; A/C/G/T/N).
        organism: ``"zebrafish"`` (cisBP) or ``"human"`` / ``"mouse"`` (JASPAR2024).
        window: window length in bp.
        stride: step in bp.
        top_k: number of top-scoring windows to return.
        celltype_motifs: optional list of TF names to highlight; the
            ``celltype_weighted_count`` per window is the count of hits whose
            associated TF (direct or indirect) overlaps this list. Sort key
            switches to this count when given.
        pval_threshold: p-value threshold for JASPAR scanning (ignored for
            zebrafish path).
        include_hit_positions: include fully contained per-hit positions inside
            each window; coordinates remain relative to the full input sequence.

    Each window's ``per_motif`` maps matrix IDs to site counts and associated TFs.
    ``per_tf_counts`` counts sites with a single TF annotation. Shared or
    unannotated cisBP sites carry ``tf=None`` and their matrix ID in the positions.
    Each site contributes once to the window total, regardless of TF group size.

    Human/mouse results retain the upstream database, fallback warning and
    p-value availability. Scan failures return ``error`` and no ranked windows;
    an empty successful scan still returns scored windows with zero hits.
    """
    seq = sequence.upper()
    if organism == "zebrafish":
        hits = _scan_cisbp(seq)
        metadata = {
            "motif_db": "cisBP_v2_danio_rerio",
            "n_motifs_in_db": len(_load_cisbp_zebrafish()),
        }
    elif organism in ("human", "mouse"):
        hits, metadata = _scan_jaspar(seq, pval_threshold)
    else:
        raise ValueError(f"Unsupported organism: {organism!r}")

    result = {
        "full_length": len(seq),
        "window": window,
        "stride": stride,
        **metadata,
    }
    if "error" in metadata:
        return {**result, "windows": []}
    if len(seq) < window:
        # Single window — just score the full sequence.
        agg = _aggregate_window(hits, 0, len(seq), celltype_motifs, include_hit_positions)
        return {
            **result,
            "windows": [
                {
                    "rank": 1,
                    "start": 0,
                    "end": len(seq),
                    "sequence": seq,
                    **agg,
                }
            ],
        }

    all_windows: List[Dict[str, Any]] = []
    for start in range(0, len(seq) - window + 1, stride):
        end = start + window
        agg = _aggregate_window(hits, start, end, celltype_motifs, include_hit_positions)
        all_windows.append(
            {
                "start": start,
                "end": end,
                "sequence": seq[start:end],
                **agg,
            }
        )

    sort_key = (
        (lambda w: -w["celltype_weighted_count"]) if celltype_motifs
        else (lambda w: -w["hit_count"])
    )
    all_windows.sort(key=sort_key)
    top = all_windows[:top_k]
    for rank, w in enumerate(top, start=1):
        w["rank"] = rank

    return {**result, "windows": top}
