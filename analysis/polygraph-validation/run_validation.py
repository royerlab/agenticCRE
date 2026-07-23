#!/usr/bin/env python
"""OOD discrimination-validation experiment for the polygraph k-mer engine.

The real-reference work (Tasks 1-7, docs/superpowers/plans/2026-07-23-
polygraph-real-references.md) gave `polygraph_score` and `quick_ood_score`
real biological references (a natural zebrafish CRE catalog and DanioDecima
training windows) instead of a synthetic fallback. That work assumed the
underlying k-mer `ood_percentile` signal actually discriminates real,
in-distribution sequences from adversarial/degenerate ones -- this script
tests that assumption empirically instead of leaving it assumed.

Per tool / reference, we build a clean HELD-OUT positive set (never seen by
the tool's cached reference) and three degenerate negative sets, score both
with the tool, and compute the AUROC of `ood_percentile` at separating them.

  - `polygraph_score`  / zebrafish_cre_catalog -> positives = the 500
    held-out CREs recorded in the catalog build metadata (`heldout==True`),
    re-extracted from GRCz11 by (chrom, start, end) -- they were *excluded*
    from the reference TSV at build time, so they are genuinely unseen.
  - `quick_ood_score`  / decima_fullwindow     -> positives = a 500-sequence
    draw from the complement of the engine's cached 5000-sequence sample
    (identical seed=42 `DataFrame.sample` call as the engine's internal
    cache), i.e. Decima training-window sequences the cached reference
    embedding never included.

Negatives (seed=42, N = #positives per tool, generated independently per
tool from that tool's own positives so pairing is like-for-like):
  - gc_matched_random       iid ACGT bases, per-sequence GC content matched
                             to its paired positive sequence.
  - dinuc_shuffle            exact dinucleotide-content-preserving shuffle
                             (Altschul & Erikson 1985 "last-edge" trick) of
                             each positive -- same mono- and di-nucleotide
                             composition, scrambled higher-order structure.
  - homopolymer_lowcomplex   short (1-3 bp) tandem-repeat / homopolymer runs
                             tiled to 200 bp -- maximally degenerate.

Metric: `sklearn.metrics.roc_auc_score(labels, ood_percentile)`, label 1 =
negative/OOD, label 0 = positive/in-distribution. AUROC > ~0.8 is the rough
bar for "the signal discriminates"; a poor AUROC is reported as a finding,
not massaged.

Query of interest (reported, NOT labelled as positive or negative): the
Pareto-Master MHB bundle (`analysis/pareto_master_mhb/all_seqs.fasta`, 146
ISM / ISM-pareto-sweep / ISM-locus / AutoDesign 200bp sequences) -- its
`ood_percentile` distribution under both tools.

Performance note (why this script does not just call `quick_ood_score` /
`polygraph_score` directly on every batch): profiling revealed that
`quick_ood_score` recomputes its 500-sample reference self-distance null
distribution (the thing `ood_percentile` is a percentile *of*) on EVERY
call, at a fixed cost of ~100-130s *independent of how many sequences you
pass in* (it is not covered by the module-level reference-embedding cache).
Calling it once per positive/negative/query group (5+ calls per tool) would
cost 10+ minutes of pure redundant fixed overhead alone. Instead, this
script (a) calls the real wrapper ONCE per tool on a small probe batch --
paying that fixed cost exactly once, as a genuine fidelity check against
production -- then (b) reuses the SAME cached reference k-mer matrix
(`agenticcre.polygraph.scoring._get_cached_reference_kmers`, the actual
production cache) and an independently-recomputed copy of the self-distance
null distribution (identical formula, identical `RandomState(42)` sample)
to score the full positive+negative+query workload with the identical
per-sequence formula, parallelised across CPU cores via
`multiprocessing.Pool` (fork). The probe-batch comparison below asserts
this reproduces the wrapper's output exactly (see FIDELITY CHECK below) --
this is a performance restructuring of already-verified math, not a
different algorithm. The redundant per-call recomputation is a real latent
inefficiency in `scoring.py` worth a follow-up ticket; noted in the README.

Run (CPU only; ~6-7 min on a 32+ core node):
    source scripts/activate_grelu.sh
    export PYTHONPATH=<this-worktree>/src:$PYTHONPATH
    python analysis/polygraph-validation/run_validation.py
"""
from __future__ import annotations

import os

# Must precede numpy import: keep each worker single-threaded so the
# multiprocessing.Pool workers below don't oversubscribe BLAS threads.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import multiprocessing as mp  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Dict, List, Tuple  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pyfaidx  # noqa: E402
from sklearn.metrics import roc_auc_score, roc_curve  # noqa: E402

# --- figure-style helpers (figure-style skill, Step 1) ---
_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for _d in _helpers_dirs:
    if (_d / "figure_helpers.py").exists():
        sys.path.insert(0, str(_d))
        break
from figure_helpers import apply_style, get_palette, save_figure  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402

SEED = 42
K = 6
N_NEIGHBORS = 10
N_WORKERS = min(32, mp.cpu_count())

REPO_ROOT = Path(__file__).resolve().parents[2]
GENOME_FA = Path(
    "/hpc/reference/sequencing_alignment/alignment_references/"
    "zebrafish_genome_GRCz11/fasta/genome.fa"
)
CATALOG_META = REPO_ROOT / "data/references/zebrafish_cre_catalog_reference_metadata.csv"
DECIMA_FULLWINDOW_TSV = REPO_ROOT / "data/references/decima_fullwindow_train_20k_reference.tsv"
# Pinned ISM/AutoDesign query-of-interest artifact: Pareto-Master MHB bundle
# (146 seqs: ISM / ISM-pareto-sweep / ISM-locus / AutoDesign, all 200bp @ MHB_default).
ISM_QUERY_FASTA = REPO_ROOT / "analysis/pareto_master_mhb/all_seqs.fasta"

OUT_DIR = Path(__file__).resolve().parent

# Module-globals used to share large arrays with fork()ed worker processes
# via copy-on-write inheritance, instead of pickling them through the Pool's
# IPC queue on every task.
_G: Dict[str, np.ndarray] = {}


# --------------------------------------------------------------------------
# Positive-set construction (held-out, never seen by the tool's reference)
# --------------------------------------------------------------------------

def load_catalog_heldout_positives(genome_fa: Path = GENOME_FA) -> List[str]:
    """Re-extract the 500 held-out CRE-catalog sequences from GRCz11.

    These rows were excluded from `zebrafish_cre_catalog_reference.tsv` at
    build time (scripts/build_cre_catalog_reference.py) precisely so they
    could serve as a clean held-out positive set here.
    """
    meta = pd.read_csv(CATALOG_META)
    heldout = meta[meta["heldout"]].copy()
    genome = pyfaidx.Fasta(str(genome_fa))
    seqs = []
    for _, row in heldout.iterrows():
        chrom = str(row["chrom"])
        if chrom not in genome:
            continue
        seq = str(genome[chrom][int(row["start"]):int(row["end"])]).upper()
        if len(seq) != 200 or set(seq) - set("ACGT"):
            continue
        seqs.append(seq)
    return seqs


def load_decima_fullwindow_heldout_positives(
    n: int = 500, seed: int = SEED, cache_max: int = 5000,
) -> Tuple[List[str], int]:
    """A held-out draw of Decima training-window sequences.

    `quick_ood_score`'s engine caches `load_reference_sequences(
    "decima_fullwindow", max_sequences=5000)`, which is `df.sample(n=5000,
    random_state=42)` on the full ~19931-row TSV. We reproduce that exact
    sample to find its complement (sequences the cached reference embedding
    never saw), then draw `n` of them (seed=42) as positives.
    """
    df = pd.read_csv(DECIMA_FULLWINDOW_TSV, sep="\t", header=None, names=["Sequence", "Group"])
    cached_sample = df.sample(n=cache_max, random_state=seed)
    heldout_pool = df.drop(cached_sample.index)
    positives = heldout_pool.sample(n=n, random_state=seed)["Sequence"].tolist()
    return positives, len(heldout_pool)


# --------------------------------------------------------------------------
# Negative generators (shared across tools; seed=42; N = #positives)
# --------------------------------------------------------------------------

def gc_matched_random(seqs: List[str], rng: np.random.RandomState) -> List[str]:
    """iid ACGT sequence, per-sequence GC content matched to its paired positive."""
    bases = np.array(list("ACGT"))
    out = []
    for s in seqs:
        n = len(s)
        su = s.upper()
        gc = (su.count("G") + su.count("C")) / n
        p_at, p_gc = (1.0 - gc) / 2.0, gc / 2.0
        idx = rng.choice(4, size=n, p=[p_at, p_gc, p_gc, p_at])  # A, C, G, T
        out.append("".join(bases[idx]))
    return out


def _dinuc_shuffle_one(seq: str, rng: np.random.RandomState) -> str:
    """Exact dinucleotide-content-preserving shuffle (Altschul & Erikson 1985).

    Builds the directed multigraph of observed dinucleotide transitions,
    fixes the *last* outgoing edge of every character (guarantees an
    Eulerian path from the same start to the same end character exists),
    randomly permutes the remaining outgoing edges per character, then
    re-walks the sequence. Verified on 200 random trials to reproduce exact
    mono- and di-nucleotide counts (see task-8 report for the check).
    """
    seq = seq.upper()
    n = len(seq)
    if n < 3:
        return seq
    chars = list(seq)
    uniq = sorted(set(chars))
    next_positions: Dict[str, List[int]] = {c: [] for c in uniq}
    for i in range(n - 1):
        next_positions[chars[i]].append(i + 1)

    shuffled_next: Dict[str, List[int]] = {}
    for c in uniq:
        positions = next_positions[c]
        if len(positions) > 1:
            last = positions[-1]
            head = [positions[j] for j in rng.permutation(len(positions) - 1)]
            shuffled_next[c] = head + [last]
        else:
            shuffled_next[c] = positions[:]

    ptr = {c: 0 for c in uniq}
    result_idx = [0]
    current_char = chars[0]
    for _ in range(n - 1):
        nxt = shuffled_next[current_char][ptr[current_char]]
        ptr[current_char] += 1
        result_idx.append(nxt)
        current_char = chars[nxt]
    return "".join(chars[i] for i in result_idx)


def dinuc_shuffle_batch(seqs: List[str], rng: np.random.RandomState) -> List[str]:
    return [_dinuc_shuffle_one(s, rng) for s in seqs]


def homopolymer_lowcomplexity(
    n_seqs: int, length: int, rng: np.random.RandomState,
) -> List[str]:
    """Short (1-3bp) tandem-repeat / homopolymer runs tiled to `length` bp."""
    bases = "ACGT"
    out = []
    for _ in range(n_seqs):
        unit_len = int(rng.randint(1, 4))
        unit = "".join(bases[rng.randint(0, 4)] for _ in range(unit_len))
        reps = length // unit_len + 1
        out.append((unit * reps)[:length])
    return out


def build_negatives(positives: List[str], seed: int = SEED) -> Dict[str, List[str]]:
    rng = np.random.RandomState(seed)
    n, length = len(positives), len(positives[0])
    return {
        "gc_matched_random": gc_matched_random(positives, rng),
        "dinuc_shuffle": dinuc_shuffle_batch(positives, rng),
        "homopolymer_lowcomplex": homopolymer_lowcomplexity(n, length, rng),
    }


# --------------------------------------------------------------------------
# Real production wrappers (used ONLY for the one-time fidelity probe)
# --------------------------------------------------------------------------

def probe_polygraph_catalog(seqs: List[str]) -> np.ndarray:
    from agenticcre.sdk.tools.polygraph_tools import polygraph_score
    res = polygraph_score(sequences=seqs, reference_set="zebrafish_cre_catalog")
    if not res.get("reference_available", False):
        raise RuntimeError(f"polygraph_score reference unavailable: {res.get('error')}")
    return np.array([s["ood_percentile"] for s in res["scores"]], dtype=float)


def probe_quick_ood_decima(seqs: List[str]) -> np.ndarray:
    from agenticcre.polygraph.scoring import quick_ood_score
    res = quick_ood_score(seqs, reference_set="decima_fullwindow", k=K, compute_edit_distance=False)
    return np.array([s["ood_percentile"] for s in res["per_sequence"]], dtype=float)


# --------------------------------------------------------------------------
# Fast parallel scorer -- reuses the production reference-embedding cache
# and an exact re-implementation of quick_ood_score's per-sequence formula
# (see module docstring "Performance note" for why, and the fidelity check
# in main() for the empirical proof that it reproduces the wrapper exactly).
# --------------------------------------------------------------------------

def _self_dist_chunk(args: Tuple[List[int], int]) -> List[float]:
    idx_chunk, n_neighbors = args
    ref_kmers = _G["ref_kmers"]
    out = []
    for i in idx_chunk:
        d = np.linalg.norm(ref_kmers - ref_kmers[i], axis=1)
        d = np.sort(d)[1:n_neighbors + 1]
        out.append(float(np.mean(d)))
    return out


def parallel_ref_self_dists(
    ref_kmers: np.ndarray, n_neighbors: int = N_NEIGHBORS, seed: int = SEED,
    n_workers: int = N_WORKERS,
) -> np.ndarray:
    """Exact reimplementation of scoring.py's reference self-distance null
    distribution (same `RandomState(42)` sample of up to 500 reference
    points), split across worker processes."""
    _G["ref_kmers"] = ref_kmers
    n_ref_sample = min(500, len(ref_kmers))
    null_rng = np.random.RandomState(seed)
    ref_sample_idx = null_rng.choice(len(ref_kmers), n_ref_sample, replace=False)
    n_workers_eff = max(1, min(n_workers, n_ref_sample))
    chunks = [c.tolist() for c in np.array_split(ref_sample_idx, n_workers_eff) if len(c) > 0]
    ctx = mp.get_context("fork")
    with ctx.Pool(processes=len(chunks)) as pool:
        results = pool.map(_self_dist_chunk, [(c, n_neighbors) for c in chunks])
    return np.array([x for r in results for x in r])


def _design_chunk(args: Tuple[List[str], int, int]) -> List[float]:
    seqs_chunk, k, n_neighbors = args
    import polygraph.sequence as pgseq
    ref_kmers = _G["ref_kmers"]
    ref_self_dists = _G["ref_self_dists"]
    designed_df = pd.DataFrame({"Sequence": seqs_chunk, "Group": "designed"})
    designed_kmers = pgseq.kmer_frequencies(designed_df, k=k, normalize=True).values
    out = []
    for kmer_vec in designed_kmers:
        d = np.linalg.norm(ref_kmers - kmer_vec, axis=1)
        sorted_d = np.sort(d)
        knn_dist = float(np.mean(sorted_d[:n_neighbors]))
        ood_percentile = float(np.mean(ref_self_dists < knn_dist) * 100)
        out.append(round(ood_percentile, 1))
    return out


def fast_ood_percentiles(
    seqs: List[str], ref_kmers: np.ndarray, ref_self_dists: np.ndarray,
    k: int = K, n_neighbors: int = N_NEIGHBORS, n_workers: int = N_WORKERS,
) -> np.ndarray:
    """Score `seqs` against a precomputed reference, exactly reproducing
    `quick_ood_score`'s per-sequence `ood_percentile` formula, parallelised
    across `n_workers` processes."""
    if not seqs:
        return np.array([])
    _G["ref_kmers"] = ref_kmers
    _G["ref_self_dists"] = ref_self_dists
    n_workers_eff = max(1, min(n_workers, len(seqs)))
    chunks = [
        c.tolist() for c in np.array_split(np.array(seqs, dtype=object), n_workers_eff)
        if len(c) > 0
    ]
    ctx = mp.get_context("fork")
    with ctx.Pool(processes=len(chunks)) as pool:
        results = pool.map(_design_chunk, [(c, k, n_neighbors) for c in chunks])
    return np.array([x for r in results for x in r])


# --------------------------------------------------------------------------
# Metrics
# --------------------------------------------------------------------------

def auroc(pos_scores: np.ndarray, neg_scores: np.ndarray) -> float:
    y = np.concatenate([np.zeros(len(pos_scores)), np.ones(len(neg_scores))])
    s = np.concatenate([pos_scores, neg_scores])
    return float(roc_auc_score(y, s))


def load_ism_query_sequences(fasta_path: Path) -> List[Tuple[str, str]]:
    """Minimal FASTA reader -> list of (header, sequence)."""
    records = []
    header, seq_lines = None, []
    with open(fasta_path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if line.startswith(">"):
                if header is not None:
                    records.append((header, "".join(seq_lines)))
                header, seq_lines = line[1:], []
            elif line:
                seq_lines.append(line)
    if header is not None:
        records.append((header, "".join(seq_lines)))
    return records


# --------------------------------------------------------------------------
# Per-tool pipeline
# --------------------------------------------------------------------------

def run_tool(
    tool_label: str, reference_set: str, probe_fn, positives: List[str],
    negatives: Dict[str, List[str]], ism_seqs: List[str],
) -> dict:
    from agenticcre.polygraph.scoring import _get_cached_reference_kmers

    print(f"\n--- {tool_label} (reference_set={reference_set}) ---")

    # FIDELITY CHECK: pay the ~100-130s fixed cost of one real wrapper call
    # on a small probe, then verify our parallel fast path reproduces it
    # exactly before trusting it for the full batch (see module docstring).
    probe = positives[:3]
    probe_real = probe_fn(probe)
    ref_kmers = _get_cached_reference_kmers(reference_set, K)  # cache hit (warmed by probe_fn)
    ref_self_dists = parallel_ref_self_dists(ref_kmers, seed=SEED, n_workers=N_WORKERS)
    probe_fast = fast_ood_percentiles(probe, ref_kmers, ref_self_dists, n_workers=1)
    max_diff = float(np.max(np.abs(probe_real - probe_fast)))
    print(f"  fidelity check (n=3 probe): real={probe_real.tolist()} "
          f"fast={probe_fast.tolist()} max_abs_diff={max_diff:.4f}")
    # HARD gate: the parallel fast path must reproduce the real wrapper's
    # ood_percentile. If a future scoring.py change (e.g. fixing the per-call
    # null recompute) makes them diverge, abort rather than emit AUROC numbers
    # that no longer reflect production behavior.
    assert max_diff <= 0.5, (
        f"fast-path/wrapper mismatch {max_diff:.4f} > 0.5 percentile points for "
        f"{tool_label}: the fast path no longer matches production scoring — "
        f"AUROC numbers would be invalid. Re-align fast_ood_percentiles with "
        f"agenticcre.polygraph.scoring before trusting results."
    )

    # Score the full workload (positives + all negative types + ISM query)
    # with ONE parallel pass per group, reusing ref_kmers/ref_self_dists.
    pos_scores = fast_ood_percentiles(positives, ref_kmers, ref_self_dists)
    neg_scores = {
        name: fast_ood_percentiles(seqs, ref_kmers, ref_self_dists)
        for name, seqs in negatives.items()
    }
    ism_scores = fast_ood_percentiles(ism_seqs, ref_kmers, ref_self_dists) if ism_seqs else np.array([])

    all_neg_scores = np.concatenate(list(neg_scores.values()))
    per_negtype_auroc = {name: auroc(pos_scores, ns) for name, ns in neg_scores.items()}
    pooled_auroc = auroc(pos_scores, all_neg_scores)

    print(f"  positives (n={len(positives)}): "
          f"ood_percentile mean={pos_scores.mean():.1f}, median={np.median(pos_scores):.1f}")
    for name, a in per_negtype_auroc.items():
        print(f"  AUROC vs {name:26s} (n={len(neg_scores[name])}): {a:.4f}")
    print(f"  AUROC pooled (all negatives, n={len(all_neg_scores)}):      {pooled_auroc:.4f}")
    if len(ism_scores):
        print(f"  ISM/AutoDesign query (n={len(ism_scores)}): "
              f"ood_percentile mean={ism_scores.mean():.1f}, median={np.median(ism_scores):.1f}, "
              f"[{np.percentile(ism_scores, 5):.1f}, {np.percentile(ism_scores, 95):.1f}] (5-95pct)")

    return {
        "pos_scores": pos_scores,
        "neg_scores": neg_scores,
        "per_negtype_auroc": per_negtype_auroc,
        "pooled_auroc": pooled_auroc,
        "ism_scores": ism_scores,
        "fidelity_max_diff": max_diff,
    }


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main() -> None:
    apply_style()

    print("=" * 78)
    print("Polygraph OOD discrimination-validation (Task 8)")
    print(f"seed={SEED}, k={K}, n_neighbors={N_NEIGHBORS}, n_workers={N_WORKERS}")
    print("=" * 78)

    catalog_pos = load_catalog_heldout_positives()
    decima_pos, decima_heldout_pool_size = load_decima_fullwindow_heldout_positives(
        n=500, seed=SEED,
    )
    print(f"\n[catalog]  held-out positives: {len(catalog_pos)} (from "
          f"{CATALOG_META.name}, heldout==True)")
    print(f"[decima]   held-out pool size (complement of cached 5000): "
          f"{decima_heldout_pool_size}; drew {len(decima_pos)} positives (seed={SEED})")

    catalog_negs = build_negatives(catalog_pos, seed=SEED)
    decima_negs = build_negatives(decima_pos, seed=SEED)

    ism_available = ISM_QUERY_FASTA.exists()
    ism_records = load_ism_query_sequences(ISM_QUERY_FASTA) if ism_available else []
    ism_seqs = [s for _, s in ism_records]
    if ism_available:
        print(f"\n[query]    ISM/AutoDesign artifact: {ISM_QUERY_FASTA.relative_to(REPO_ROOT)} "
              f"({len(ism_seqs)} sequences)")
    else:
        print(f"\n[query]    WARNING: pinned ISM/AutoDesign artifact not found at "
              f"{ISM_QUERY_FASTA} -- skipping query-of-interest step.")

    results = {}
    results["polygraph_score (zebrafish_cre_catalog)"] = run_tool(
        "polygraph_score", "zebrafish_cre_catalog", probe_polygraph_catalog,
        catalog_pos, catalog_negs, ism_seqs,
    )
    results["quick_ood_score (decima_fullwindow)"] = run_tool(
        "quick_ood_score", "decima_fullwindow", probe_quick_ood_decima,
        decima_pos, decima_negs, ism_seqs,
    )

    print("\n" + "=" * 78)
    print("Summary AUROC table (label 1 = negative/OOD; expect >0.8 if discriminating)")
    print("=" * 78)
    for tool_name, r in results.items():
        print(f"\n{tool_name}  [fidelity max_abs_diff={r['fidelity_max_diff']:.4f}]")
        for neg_name, a in r["per_negtype_auroc"].items():
            flag = "OK" if a > 0.8 else "POOR"
            print(f"  {neg_name:26s} AUROC={a:.4f}  [{flag}]")
        flag = "OK" if r["pooled_auroc"] > 0.8 else "POOR"
        print(f"  {'pooled':26s} AUROC={r['pooled_auroc']:.4f}  [{flag}]")

    render_figure(results)
    print(f"\nFigure written to {OUT_DIR / 'ood_discrimination_validation.png'} (+ .pdf)")


def render_figure(results: Dict[str, dict]) -> None:
    """2 (tool) x 2 (ROC | score distributions) panel figure."""
    tool_names = list(results.keys())
    neg_types = list(next(iter(results.values()))["per_negtype_auroc"].keys())
    palette = get_palette(len(neg_types) + 1, "qual")
    neg_color = dict(zip(neg_types, palette[: len(neg_types)]))
    ism_color = palette[len(neg_types)] if len(palette) > len(neg_types) else "#777777"

    fig, axes = plt.subplots(2, 2, figsize=(11, 8.5), constrained_layout=True)

    for row, tool_name in enumerate(tool_names):
        r = results[tool_name]
        ax_roc, ax_dist = axes[row]

        # --- ROC curves ---
        for neg_name in neg_types:
            y = np.concatenate([np.zeros(len(r["pos_scores"])), np.ones(len(r["neg_scores"][neg_name]))])
            s = np.concatenate([r["pos_scores"], r["neg_scores"][neg_name]])
            fpr, tpr, _ = roc_curve(y, s)
            a = r["per_negtype_auroc"][neg_name]
            ax_roc.plot(fpr, tpr, color=neg_color[neg_name], lw=1.2,
                        label=f"{neg_name} (auroc={a:.2f})")
        ax_roc.plot([0, 1], [0, 1], color="grey", lw=0.6, ls="--")
        ax_roc.set_xlabel("false positive rate")
        ax_roc.set_ylabel("true positive rate")
        ax_roc.set_title(f"{tool_name}\nroc (pooled auroc={r['pooled_auroc']:.2f})")
        ax_roc.legend(fontsize=6, frameon=False, loc="lower right")

        # --- score distributions ---
        bins = np.linspace(0, 100, 26)
        ax_dist.hist(r["pos_scores"], bins=bins, density=True, histtype="step",
                     color="black", lw=1.3, label=f"held-out positives (n={len(r['pos_scores'])})")
        for neg_name in neg_types:
            ax_dist.hist(r["neg_scores"][neg_name], bins=bins, density=True, histtype="step",
                         color=neg_color[neg_name], lw=1.0, label=neg_name)
        if len(r["ism_scores"]) > 0:
            ax_dist.hist(r["ism_scores"], bins=bins, density=True, histtype="step",
                         color=ism_color, lw=1.3, ls="--",
                         label=f"ism/autodesign query (n={len(r['ism_scores'])})")
        ax_dist.set_xlabel("ood percentile")
        ax_dist.set_ylabel("density")
        ax_dist.set_title(f"{tool_name}\nscore distributions")
        ax_dist.legend(fontsize=6, frameon=False, loc="upper left")

    save_figure(fig, str(OUT_DIR / "ood_discrimination_validation.png"))


if __name__ == "__main__":
    main()
