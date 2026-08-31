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
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from agenticcre.data import paths


def _cisbp_danio_path() -> Optional[str]:
    """cisBP_v2_danio_rerio consensus CSV under the zebrahub multiome dir."""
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

_COMPLEMENT = str.maketrans("ACGTacgt", "TGCAtgca")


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
    return [t.strip() for t in cell.split(",") if t.strip()]


@lru_cache(maxsize=1)
def _load_cisbp_zebrafish() -> List[Dict[str, Any]]:
    """Return ``[{motif, tfs, regex_fwd, regex_rev, length}]`` for cisBP_v2_danio_rerio.

    Motifs whose consensus contains unknown characters are skipped.
    """
    df = pd.read_csv(_cisbp_danio_path())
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


def _scan_cisbp(sequence: str) -> List[Dict[str, Any]]:
    """Return raw motif hits ``[{motif, tf, pos, strand, match}]`` on both strands."""
    seq = sequence.upper()
    hits: List[Dict[str, Any]] = []
    for entry in _load_cisbp_zebrafish():
        primary_tf = entry["tfs"][0] if entry["tfs"] else entry["motif"]
        for m in entry["regex_fwd"].finditer(seq):
            hits.append(
                {
                    "motif": entry["motif"],
                    "tf": primary_tf,
                    "tfs": list(entry["tfs"]),
                    "pos": m.start(),
                    "end": m.end(),
                    "strand": "+",
                    "match": m.group(0),
                }
            )
        for m in entry["regex_rev"].finditer(seq):
            hits.append(
                {
                    "motif": entry["motif"],
                    "tf": primary_tf,
                    "tfs": list(entry["tfs"]),
                    "pos": m.start(),
                    "end": m.end(),
                    "strand": "-",
                    "match": m.group(0),
                }
            )
    return hits


class MotifScanUnavailable(RuntimeError):
    """The PWM database could not be loaded, so no scan was performed.

    Raised instead of returning an empty hit list. An empty hit list is
    indistinguishable from "this sequence has no motifs", and the caller
    then reports a zero-hit window profile as a measurement. Before D04 that
    is exactly what happened: ``_scan_jaspar`` did ``if "error" in res:
    return []`` and ``score_motif_windows`` returned
    motif_db='JASPAR2024_CORE_vertebrates', n_motifs_in_db=-1 and an
    all-zero profile with no error, note or caveat key anywhere.
    """

    def __init__(self, message: str, database: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.database = database


def _scan_jaspar(
    sequence: str, pval_threshold: float
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Scan via JASPAR PWMs.

    Returns ``(hits, meta)``. ``meta`` carries the real PWM count and the
    pre-truncation hit total. Raises ``MotifScanUnavailable`` when the scan
    did not run.
    """
    from agenticcre.sdk.tools.jaspar_tools import (
        MAX_MOTIF_HITS_RETURNED,
        jaspar_scan,
    )

    res = jaspar_scan(
        sequence=sequence,
        pval_threshold=pval_threshold,
        top_n=MAX_MOTIF_HITS_RETURNED,
        return_positions=True,
    )
    if "error" in res:
        raise MotifScanUnavailable(res["error"], database=res.get("database"))
    meta = {
        "n_motifs_in_db": int(res.get("n_motifs_scanned", 0) or 0),
        "n_hits_total": int(res.get("n_hits_total", len(res.get("motifs", [])))),
        "max_hits_returned": MAX_MOTIF_HITS_RETURNED,
    }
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
    meta["n_hits_used"] = len(hits)
    meta["hits_truncated"] = meta["n_hits_total"] > len(hits)
    return hits, meta


def _aggregate_window(
    hits: List[Dict[str, Any]],
    win_start: int,
    win_end: int,
    celltype_motifs: Optional[List[str]],
    include_positions: bool,
) -> Dict[str, Any]:
    per_tf: Dict[str, int] = {}
    celltype_weighted = 0
    positions: List[Dict[str, Any]] = []
    if celltype_motifs:
        target_set = {t.lower() for t in celltype_motifs}
    else:
        target_set = set()
    for h in hits:
        if h["pos"] < win_start or h["pos"] >= win_end:
            continue
        tf = h["tf"]
        per_tf[tf] = per_tf.get(tf, 0) + 1
        if target_set:
            tfs_lower = {x.lower() for x in h["tfs"]}
            if tfs_lower & target_set:
                celltype_weighted += 1
        if include_positions:
            positions.append(
                {
                    "tf": tf,
                    "pos": h["pos"],
                    "end": h["end"],
                    "strand": h["strand"],
                    "match": h["match"],
                }
            )
    return {
        "hit_count": sum(per_tf.values()),
        "per_tf_counts": per_tf,
        "celltype_weighted_count": celltype_weighted if celltype_motifs else None,
        "hit_positions": positions,
    }


def _collect_hits(
    seq: str, organism: str, pval_threshold: float
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Scan ``seq`` once for the whole sequence and report scan metadata."""
    if organism == "zebrafish":
        hits = _scan_cisbp(seq)
        return hits, {
            "n_motifs_in_db": len(_load_cisbp_zebrafish()),
            "n_hits_total": len(hits),
            "n_hits_used": len(hits),
            "hits_truncated": False,
        }
    if organism in ("human", "mouse"):
        return _scan_jaspar(seq, pval_threshold)
    raise ValueError(f"Unsupported organism: {organism!r}")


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
        include_hit_positions: include per-hit positions inside each window.

    Returns:
        On success: ``motif_scan_available`` True, ``motif_db``,
        ``n_motifs_in_db`` (the real PWM count -- this used to be a
        hardcoded ``-1`` on the JASPAR path), ``n_hits_total``,
        ``n_hits_used``, ``hits_truncated``, and the top-``top_k``
        ``windows``.

        On failure: ``error``, ``motif_scan_available`` False,
        ``n_motifs_in_db`` None and an EMPTY ``windows`` list. An error means
        the scan did not run; motif evidence is UNAVAILABLE, not absent.

    Raises:
        ValueError: unsupported ``organism``.
    """
    seq = sequence.upper()

    if organism == "zebrafish":
        motif_db = "cisBP_v2_danio_rerio"
    elif organism in ("human", "mouse"):
        motif_db = "JASPAR2024_CORE_vertebrates"
    else:
        raise ValueError(f"Unsupported organism: {organism!r}")

    try:
        hits, scan_meta = _collect_hits(seq, organism, pval_threshold)
    except MotifScanUnavailable as exc:
        # Do NOT fall through to an all-zero profile. A profile of zeros is
        # read as "this sequence has no motifs", which is a measurement this
        # call never made.
        return {
            "error": exc.message,
            "motif_scan_available": False,
            "full_length": len(seq),
            "motif_db": motif_db,
            "n_motifs_in_db": None,
            "window": window,
            "stride": stride,
            "windows": [],
            "caveat": (
                "No motif scan was performed, so motif evidence is "
                "UNAVAILABLE for this sequence. Do not read the empty "
                "window list as absence of motifs. Fix the PWM backend "
                "(see the error above) and re-run, or score with "
                "fimo_scan against a database that is installed."
            ),
        }

    if len(seq) < window:
        # Single window — just score the full sequence
        agg = _aggregate_window(hits, 0, len(seq), celltype_motifs, include_hit_positions)
        return {
            "full_length": len(seq),
            "motif_db": motif_db,
            "motif_scan_available": True,
            "window": window,
            "stride": stride,
            "windows": [
                {
                    "rank": 1,
                    "start": 0,
                    "end": len(seq),
                    "sequence": seq,
                    **agg,
                }
            ],
            **scan_meta,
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

    return {
        "full_length": len(seq),
        "motif_db": motif_db,
        "motif_scan_available": True,
        "window": window,
        "stride": stride,
        "windows": top,
        **scan_meta,
    }
