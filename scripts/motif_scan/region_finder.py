#!/usr/bin/env python3
# =============================================================================
# CRITICAL: Set genomepy cache BEFORE any other imports
# =============================================================================
import os
import sys
import tempfile

_temp_dir = tempfile.gettempdir()
_cache_id = f"genomepy_cache_{os.getpid()}"
os.environ["GENOMEPY_CACHE_DIR"] = os.path.join(_temp_dir, _cache_id)
os.environ["GENOMEPY_CONFIG_DIR"] = os.path.join(_temp_dir, f"{_cache_id}_config")
if "XDG_CACHE_HOME" in os.environ:
    del os.environ["XDG_CACHE_HOME"]

# =============================================================================
"""
TF-dense region finder.

Slides a fixed-length window across a DNA sequence (or every sequence in a
FASTA), scores each window by TF motif content, and returns the top-K
non-overlapping windows. Use this to trim endogenous peaks down to ISM-sized
seed candidates that are TF-rich rather than naively summit-centered.

Three score modes:
    n_hits             — raw count of motif hits inside the window
    neg_log_p_sum      — sum of -log10(p) across hits  (default)
    n_unique_families  — number of distinct TF families inside the window

Output:
    regions.csv  — one row per (peak, ranked region)
    regions.fa   — FASTA of the top regions, ready for ISM

See ``docs/design/tf-dense-region-finder.md`` for design rationale.
"""

import argparse
import csv
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

# motif_scanner / motif_db live next to this file
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motif_scanner import parse_motif_name  # noqa: E402
from motif_db import resolve_motif_db  # noqa: E402


SCORE_MODES = ("n_hits", "neg_log_p_sum", "n_unique_families")


def _scan(
    sequences: List[Tuple[str, str]],
    motifs_path: Optional[str],
    motif_db: Optional[str],
    pthresh: float,
) -> Tuple[pd.DataFrame, str, int]:
    """Run FIMO over a list of (id, seq) pairs. Returns (hits_df, db_name, n_motifs)."""
    from grelu.interpret.motifs import scan_sequences

    meme_path, db_name, n_motifs = resolve_motif_db(
        name=motif_db, explicit_path=motifs_path
    )
    seq_ids = [sid for sid, _ in sequences]
    seqs = [s for _, s in sequences]

    print(
        f"Scanning {len(seqs)} sequence(s) against {db_name} "
        f"({n_motifs} motifs) at p<{pthresh}...",
        file=sys.stderr,
    )
    hits = scan_sequences(
        seqs=seqs, motifs=str(meme_path), seq_ids=seq_ids, pthresh=pthresh, rc=True
    )
    if hits is None or len(hits) == 0:
        hits = pd.DataFrame(
            columns=[
                "motif", "sequence", "seq_idx", "start", "end",
                "strand", "fimo_score", "fimo_p-value", "matched_seq",
            ]
        )
    # Normalize the FIMO p-value column to a stable name across grelu versions.
    if "fimo_p-value" in hits.columns and "pval" not in hits.columns:
        hits = hits.rename(columns={"fimo_p-value": "pval"})
    elif "p-value" in hits.columns and "pval" not in hits.columns:
        hits = hits.rename(columns={"p-value": "pval"})
    return hits, db_name, n_motifs


def _hit_midpoint(row: pd.Series) -> int:
    return (int(row["start"]) + int(row["end"])) // 2


def _score_window(
    hits_in_window: pd.DataFrame, mode: str
) -> float:
    """Score a single window's hits per the chosen mode."""
    if len(hits_in_window) == 0:
        return 0.0
    if mode == "n_hits":
        return float(len(hits_in_window))
    if mode == "neg_log_p_sum":
        # FIMO returns p-values; floor at 1e-300 to avoid log(0)
        pvals = hits_in_window["pval"].clip(lower=1e-300).astype(float)
        return float(-np.log10(pvals).sum())
    if mode == "n_unique_families":
        families = {
            parse_motif_name(m)["tf_family"] for m in hits_in_window["motif"].unique()
        }
        return float(len(families))
    raise ValueError(f"Unknown score mode: {mode!r}; valid: {SCORE_MODES}")


def _summarize_window(hits_in_window: pd.DataFrame, top_motifs: int = 5) -> Dict:
    """Per-window summary fields."""
    if len(hits_in_window) == 0:
        return {
            "n_hits": 0,
            "n_unique_motifs": 0,
            "n_unique_families": 0,
            "top_motifs": "",
        }
    families = {
        parse_motif_name(m)["tf_family"] for m in hits_in_window["motif"].unique()
    }
    counts = hits_in_window["motif"].value_counts().head(top_motifs)
    top_str = ";".join(f"{m}({n})" for m, n in counts.items())
    return {
        "n_hits": int(len(hits_in_window)),
        "n_unique_motifs": int(hits_in_window["motif"].nunique()),
        "n_unique_families": len(families),
        "top_motifs": top_str,
    }


def _candidate_starts(seq_len: int, window_size: int, step: int) -> List[int]:
    if seq_len <= window_size:
        return [0]
    last_start = seq_len - window_size
    starts = list(range(0, last_start + 1, step))
    if starts[-1] != last_start:
        starts.append(last_start)
    return starts


def _hits_in_window(
    hits: pd.DataFrame, start: int, end: int
) -> pd.DataFrame:
    if len(hits) == 0:
        return hits
    mids = ((hits["start"].astype(int) + hits["end"].astype(int)) // 2)
    return hits[(mids >= start) & (mids < end)]


def _nms(
    candidates: List[Dict],
    top_k: int,
    min_separation: int,
) -> List[Dict]:
    """Greedy non-maximum suppression on (start, score) candidates."""
    sorted_cands = sorted(candidates, key=lambda c: c["score"], reverse=True)
    picked: List[Dict] = []
    for cand in sorted_cands:
        if len(picked) >= top_k:
            break
        cand_mid = (cand["start"] + cand["end"]) // 2
        clash = any(
            abs(cand_mid - ((p["start"] + p["end"]) // 2)) < min_separation
            for p in picked
        )
        if not clash:
            picked.append(cand)
    return picked


def find_tf_dense_regions(
    sequence: str,
    motif_db: Optional[str] = None,
    motifs_path: Optional[str] = None,
    window_size: int = 200,
    step: int = 20,
    top_k: int = 3,
    score: str = "neg_log_p_sum",
    pthresh: float = 0.001,
    nms_min_separation: Optional[int] = None,
    seq_id: str = "seq",
) -> List[Dict]:
    """Return the top-K TF-dense windows in ``sequence``.

    See module docstring and ``docs/design/tf-dense-region-finder.md``.
    """
    if score not in SCORE_MODES:
        raise ValueError(f"score must be one of {SCORE_MODES}, got {score!r}")

    seq_len = len(sequence)
    if seq_len == 0:
        return []

    if nms_min_separation is None:
        nms_min_separation = window_size // 2

    hits, _, _ = _scan([(seq_id, sequence)], motifs_path, motif_db, pthresh)

    starts = _candidate_starts(seq_len, window_size, step)
    candidates: List[Dict] = []
    for start in starts:
        end = min(start + window_size, seq_len)
        win_hits = _hits_in_window(hits, start, end)
        win_score = _score_window(win_hits, score)
        summary = _summarize_window(win_hits)
        candidates.append(
            {
                "seq_id": seq_id,
                "start": start,
                "end": end,
                "score": win_score,
                "score_mode": score,
                "sequence": sequence[start:end],
                **summary,
            }
        )

    picked = _nms(candidates, top_k=top_k, min_separation=nms_min_separation)
    # Add rank
    for i, p in enumerate(picked, start=1):
        p["rank"] = i
    return picked


def find_tf_dense_regions_multi(
    sequences: List[Tuple[str, str]],
    motif_db: Optional[str] = None,
    motifs_path: Optional[str] = None,
    window_size: int = 200,
    step: int = 20,
    top_k: int = 3,
    score: str = "neg_log_p_sum",
    pthresh: float = 0.001,
    nms_min_separation: Optional[int] = None,
) -> pd.DataFrame:
    """Run ``find_tf_dense_regions`` over many sequences in one FIMO call.

    Returns a long DataFrame with one row per (seq_id, rank).
    """
    if score not in SCORE_MODES:
        raise ValueError(f"score must be one of {SCORE_MODES}, got {score!r}")
    if nms_min_separation is None:
        nms_min_separation = window_size // 2

    # One FIMO pass over all sequences
    hits, db_name, n_motifs = _scan(sequences, motifs_path, motif_db, pthresh)
    print(f"Total motif hits across all sequences: {len(hits):,}", file=sys.stderr)

    # group hits by sequence id (FIMO writes seq id in 'sequence' column)
    rows: List[Dict] = []
    for seq_id, seq in sequences:
        seq_hits = hits[hits["sequence"] == seq_id] if len(hits) else hits
        seq_len = len(seq)
        starts = _candidate_starts(seq_len, window_size, step)
        candidates: List[Dict] = []
        for start in starts:
            end = min(start + window_size, seq_len)
            win_hits = _hits_in_window(seq_hits, start, end)
            win_score = _score_window(win_hits, score)
            summary = _summarize_window(win_hits)
            candidates.append(
                {
                    "seq_id": seq_id,
                    "start": start,
                    "end": end,
                    "score": win_score,
                    "score_mode": score,
                    "sequence": seq[start:end],
                    **summary,
                }
            )
        picked = _nms(candidates, top_k=top_k, min_separation=nms_min_separation)
        for i, p in enumerate(picked, start=1):
            p["rank"] = i
            rows.append(p)

    df = pd.DataFrame(rows)
    if len(df):
        df = df[
            [
                "seq_id",
                "rank",
                "start",
                "end",
                "score",
                "score_mode",
                "n_hits",
                "n_unique_motifs",
                "n_unique_families",
                "top_motifs",
                "sequence",
            ]
        ]
    return df


# =============================================================================
# I/O
# =============================================================================


def load_fasta(path: str) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    sid: Optional[str] = None
    buf: List[str] = []
    with open(path) as f:
        for line in f:
            line = line.rstrip()
            if not line:
                continue
            if line.startswith(">"):
                if sid is not None:
                    out.append((sid, "".join(buf).upper()))
                sid = line[1:].split()[0]
                buf = []
            else:
                buf.append(line)
    if sid is not None:
        out.append((sid, "".join(buf).upper()))
    return out


def write_outputs(df: pd.DataFrame, output_dir: str) -> None:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "regions.csv"
    fa_path = out / "regions.fa"
    df.to_csv(csv_path, index=False, quoting=csv.QUOTE_MINIMAL)
    with open(fa_path, "w") as f:
        for _, row in df.iterrows():
            header = (
                f">{row['seq_id']}_rank{int(row['rank'])}_"
                f"{int(row['start'])}-{int(row['end'])}_"
                f"score{row['score']:.2f}"
            )
            f.write(header + "\n")
            f.write(row["sequence"] + "\n")
    print(f"Wrote {csv_path}", file=sys.stderr)
    print(f"Wrote {fa_path}", file=sys.stderr)


# =============================================================================
# Self-test
# =============================================================================


def _self_test() -> int:
    """Inline smoke tests. Returns 0 on success, nonzero on failure.

    Tests focus on mechanics (return shape, NMS spacing, score ordering)
    plus a strong-plant recovery test that uses a tight cluster of multiple
    motif consensuses to overcome the noise floor of random DNA at
    p<0.001 (~360 spurious hits expected per kb across 182 motifs).
    """
    rng = np.random.default_rng(0)

    def random_dna(n: int) -> str:
        return "".join(rng.choice(list("ACGT"), n))

    # Tight cluster of three different TF consensuses (SOX2, GATA, HNF4)
    # ~50bp wide. With multiple high-information motifs back-to-back, the
    # cluster dominates the noise floor of random sequence at p<0.001.
    motif_cluster = (
        "ATTGTTCTTGAA"      # SOX consensus
        "AGATAAGAGATAA"     # GATA tandem
        "AGGTCAAAGGTCA"     # HNF4 / NR consensus
        "ATTGTTCT"           # second SOX
    )

    failures = 0

    # Test 1: function returns valid shape on all-A (low complexity)
    seq1 = "A" * 800
    regions1 = find_tf_dense_regions(seq1, top_k=3, motif_db="jaspar_consensus")
    if not isinstance(regions1, list):
        print(f"[test1] FAIL: expected list, got {type(regions1)}")
        failures += 1
    else:
        for r in regions1:
            if not (0 <= r["start"] < r["end"] <= len(seq1)):
                print(f"[test1] FAIL: region out of bounds {r['start']}-{r['end']}")
                failures += 1
                break
        else:
            print(f"[test1] OK: returned {len(regions1)} valid regions on all-A "
                  f"(scores reflect low-complexity motif matches, expected)")

    # Test 2: motif cluster planted in random DNA — cluster region must be in top-3.
    # (Random 1kb at p<0.001 has ~360 chance hits across 182 motifs, so the
    # planted cluster doesn't always win top-1, but it should always rank.)
    plant_pos = 400
    seq2 = (
        random_dna(plant_pos)
        + motif_cluster
        + random_dna(1000 - plant_pos - len(motif_cluster))
    )
    regions3 = find_tf_dense_regions(
        seq2, top_k=3, motif_db="jaspar_consensus", window_size=200, step=20
    )
    cluster_mid = plant_pos + len(motif_cluster) // 2
    spans_cluster = [
        r for r in regions3 if r["start"] <= cluster_mid <= r["end"]
    ]
    if not spans_cluster:
        print(f"[test2] FAIL: planted cluster at {cluster_mid} not in top-3: "
              f"{[(int(r['start']), int(r['end']), round(r['score'], 1)) for r in regions3]}")
        failures += 1
    else:
        rank = next(i for i, r in enumerate(regions3, 1) if r in spans_cluster)
        r = spans_cluster[0]
        print(f"[test2] OK: planted cluster recovered at rank {rank} "
              f"({r['start']}-{r['end']}, score={r['score']:.1f}, "
              f"families={r['n_unique_families']})")

    print(f"[test3] regions: "
          f"{[(int(r['start']), int(r['end']), round(r['score'], 1)) for r in regions3]}")
    midpoints = [(r["start"] + r["end"]) // 2 for r in regions3]
    nms_ok = all(
        abs(midpoints[i] - midpoints[j]) >= 100
        for i in range(len(midpoints))
        for j in range(i + 1, len(midpoints))
    )
    if not nms_ok:
        print(f"[test3] FAIL: NMS violated, midpoints={midpoints}")
        failures += 1
    else:
        print(f"[test3] OK: NMS holds (>= 100 bp between picks)")

    # Test 4: scores are monotonically non-increasing by rank
    if regions3:
        scores = [r["score"] for r in regions3]
        if scores != sorted(scores, reverse=True):
            print(f"[test4] FAIL: scores not in descending rank order: {scores}")
            failures += 1
        else:
            print(f"[test4] OK: scores in descending order: "
                  f"{[round(s, 1) for s in scores]}")

    return failures


# =============================================================================
# CLI
# =============================================================================


def main():
    parser = argparse.ArgumentParser(
        description="Find TF-dense windows in long DNA sequences (peaks).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Single sequence
  %(prog)s --sequence ATCG... --output-dir results/regions/

  # FASTA of peaks
  %(prog)s --fasta peaks.fa --output-dir results/regions/ --top-k 3

  # Use full JASPAR 2026 vertebrate CORE
  %(prog)s --fasta peaks.fa --motif-db jaspar2026_vertebrates --output-dir results/regions/

  # Self-test
  %(prog)s --self-test
""",
    )
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--fasta", type=str, help="FASTA of peak sequences")
    src.add_argument("--sequence", type=str, help="Single sequence on the command line")
    src.add_argument("--self-test", action="store_true", help="Run inline smoke tests")

    parser.add_argument("--output-dir", type=str, help="Output directory")
    parser.add_argument(
        "--motif-db",
        type=str,
        default=None,
        choices=[
            "jaspar_consensus",
            "jaspar2026_vertebrates",
            "jaspar2024_vertebrates",
            "hocomoco_v13",
            "hocomoco_v12",
        ],
        help="Named motif database (see motif_db.py).",
    )
    parser.add_argument(
        "--motifs", type=str, default=None, help="Explicit MEME path (overrides --motif-db)."
    )
    parser.add_argument("--window-size", type=int, default=200)
    parser.add_argument("--step", type=int, default=20)
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument(
        "--score",
        type=str,
        default="neg_log_p_sum",
        choices=list(SCORE_MODES),
    )
    parser.add_argument("--pthresh", type=float, default=0.001)
    parser.add_argument(
        "--nms-min-separation",
        type=int,
        default=None,
        help="Minimum bp between picked windows (default: window_size // 2).",
    )

    args = parser.parse_args()

    if args.self_test:
        sys.exit(_self_test())

    if not args.output_dir:
        parser.error("--output-dir is required (unless --self-test)")

    if args.fasta:
        sequences = load_fasta(args.fasta)
        if not sequences:
            parser.error(f"No sequences in {args.fasta}")
    elif args.sequence:
        sequences = [("seq", args.sequence.upper())]
    else:
        parser.error("Provide --fasta or --sequence (or --self-test).")

    df = find_tf_dense_regions_multi(
        sequences=sequences,
        motif_db=args.motif_db,
        motifs_path=args.motifs,
        window_size=args.window_size,
        step=args.step,
        top_k=args.top_k,
        score=args.score,
        pthresh=args.pthresh,
        nms_min_separation=args.nms_min_separation,
    )

    if df is None or len(df) == 0:
        print("No regions returned (no motif hits anywhere?).", file=sys.stderr)
        sys.exit(1)

    print("\nTop regions:")
    print("-" * 80)
    for _, row in df.iterrows():
        print(
            f"  {row['seq_id']:<20} rank={row['rank']} "
            f"{int(row['start']):>5}-{int(row['end']):<5}  "
            f"score={row['score']:.2f}  hits={row['n_hits']}  "
            f"families={row['n_unique_families']}  "
            f"top: {row['top_motifs'][:60]}"
        )

    write_outputs(df, args.output_dir)


if __name__ == "__main__":
    main()
