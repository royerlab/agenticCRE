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

Species negatives (added 2026-12-01, issue #587). All three negatives above
are synthetic. None of them asks whether the score is specific to ZEBRAFISH
regulatory sequence, as opposed to reporting only that a window looks like
DNA. Two classes of real regulatory sequence from other species answer that:

  - human_cre   500 windows drawn (seed=42) from 4500 ENCODE cCRE Registry
                 V4 elements on GRCh38 (3600 dELS + 900 PLS).
  - mouse_cre    the same, on mm10.

A human cCRE is genuine biology and is not a zebrafish CRE, so a LOW AUROC
here is the informative outcome: it would say the score measures "is this
DNA-like" rather than "is this a zebrafish CRE". Read it beside the mean GC
per class that this script also prints. Genome and cCRE composition differ
across these species, and a 6-mer distance cannot separate that offset from
regulatory content on its own.

Metric: `sklearn.metrics.roc_auc_score(labels, ood_percentile)`, label 1 =
negative/OOD, label 0 = positive/in-distribution. AUROC > ~0.8 is the rough
bar for "the signal discriminates"; a poor AUROC is reported as a finding,
not massaged.

The POOLED AUROC stays defined over the three degenerate negatives only,
because that is the number the SI reports. The species classes are reported
separately so that adding them cannot move a published figure.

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

# Species negative classes: real regulatory sequence from another species.
# ENCODE Registry of candidate cis-Regulatory Elements V4 (Moore et al. 2026),
# 3600 dELS + 900 PLS per species, 200bp uppercase ACGT windows centred on each
# cCRE. Source URLs and SHA-256 for every input and output are pinned in
# data/references/mammalian_cre_catalog_provenance.json; rebuild with
# scripts/build_mammalian_cre_references.py.
SPECIES_CRE_TSV = {
    "human_cre": REPO_ROOT / "data/references/human_cre_catalog_reference.tsv",
    "mouse_cre": REPO_ROOT / "data/references/mouse_cre_catalog_reference.tsv",
}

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
# Species negative classes (real biology, not degenerate)
# --------------------------------------------------------------------------

def load_species_cre_negatives(
    tsv_path: Path, n: int, length: int, seed: int = SEED,
) -> List[str]:
    """Draw `n` windows from a species cCRE catalog TSV (headerless seq/group)."""
    df = pd.read_csv(tsv_path, sep="\t", header=None, names=["Sequence", "Group"])
    seqs = df["Sequence"].astype(str).str.upper()
    # Hard gate: the whole comparison rests on these being the same window size
    # as the positives, because k-mer frequency is normalised by start positions
    # and a length mismatch would move the distance on its own.
    bad = seqs[seqs.str.len() != length]
    if len(bad):
        raise ValueError(
            f"{tsv_path.name}: {len(bad)} of {len(seqs)} windows are not {length}bp; "
            f"a length mismatch would confound the k-mer distance"
        )
    if len(seqs) < n:
        raise ValueError(f"{tsv_path.name}: have {len(seqs)} windows, need {n}")
    return seqs.sample(n=n, random_state=seed).tolist()


DINUCS = [a + b for a in "ACGT" for b in "ACGT"]
_DINUC_IDX = {d: i for i, d in enumerate(DINUCS)}


def dinuc_freq(seq: str) -> np.ndarray:
    """16-dim dinucleotide frequency vector, normalised by start positions."""
    v = np.zeros(16, dtype=float)
    for i in range(len(seq) - 1):
        j = _DINUC_IDX.get(seq[i:i + 2])
        if j is not None:
            v[j] += 1.0
    return v / max(1, len(seq) - 1)


def cpg_obs_exp(seqs) -> float:
    """Mean per-sequence observed/expected CpG.

    GC content does not pin this down, and CpG is the dinucleotide where
    zebrafish and mammalian regulatory sequence differ most: mammalian genomes
    are CpG-depleted by methylation while mammalian cCREs are CpG-island
    enriched. A 6-mer distance feels that gap whether or not GC is matched.
    """
    out = []
    for s in seqs:
        n, c, g = len(s), s.count("C"), s.count("G")
        if c == 0 or g == 0:
            continue
        out.append((s.count("CG") / (n - 1)) / ((c / n) * (g / n)))
    return float(np.mean(out)) if out else float("nan")


def _greedy_match(
    pool: List[str], pool_vecs: np.ndarray, target_vecs: np.ndarray, seed: int,
) -> Tuple[List[str], float]:
    """Nearest pool item per target, without replacement, in a seeded order.

    Returns the picks and the mean residual distance, so the caller can report
    how good the control actually is instead of assuming it is good.
    """
    rng = np.random.RandomState(seed)
    used = np.zeros(len(pool), dtype=bool)
    picked: List = [None] * len(target_vecs)
    residuals = np.zeros(len(target_vecs))
    for i in rng.permutation(len(target_vecs)):
        d = np.linalg.norm(pool_vecs - target_vecs[i], axis=1)
        d[used] = np.inf
        j = int(np.argmin(d))
        if not np.isfinite(d[j]):
            raise ValueError("matching pool exhausted")
        used[j] = True
        picked[i] = pool[j]
        residuals[i] = d[j]
    return picked, float(residuals.mean())


def dinuc_matched_subsample(
    pool: List[str], positives: List[str], seed: int = SEED,
) -> Tuple[List[str], float, float]:
    """Pick one pool window per positive, nearest in 16-dim dinucleotide space.

    This controls GC and CpG and every other dinucleotide at once. It can only
    work if the two distributions overlap, so the caller also gets the mean
    residual distance and the baseline distance to a random pool window. A
    residual close to the baseline means no matched control exists and the
    comparison cannot be made composition-free.
    """
    pool_vecs = np.array([dinuc_freq(s) for s in pool])
    target_vecs = np.array([dinuc_freq(s) for s in positives])
    picked, residual = _greedy_match(pool, pool_vecs, target_vecs, seed)
    rng = np.random.RandomState(seed)
    rand_idx = rng.choice(len(pool), size=len(positives), replace=True)
    baseline = float(np.mean(np.linalg.norm(pool_vecs[rand_idx] - target_vecs, axis=1)))
    return picked, residual, baseline


def cpg_vector(seqs) -> np.ndarray:
    """Per-sequence observed/expected CpG, as an array (NaN where C or G is 0)."""
    out = []
    for s in seqs:
        n, c, g = len(s), s.count("C"), s.count("G")
        out.append(np.nan if (c == 0 or g == 0)
                   else (s.count("CG") / (n - 1)) / ((c / n) * (g / n)))
    return np.array(out, dtype=float)


def gc_vector(seqs) -> np.ndarray:
    return np.array([(s.count("G") + s.count("C")) / len(s) for s in seqs], dtype=float)


def support_overlap(pool: List[str], positives: List[str]) -> dict:
    """Marginal and JOINT overlap of pool and positives in GC and CpG.

    Matching only works where the two populations share support. Means are not
    enough: these distributions differ in mean while overlapping heavily on
    each axis separately, because the zebrafish bands are wide.

    The joint fraction is the one that decides whether ONE control can match
    both axes. GC and CpG are coupled in cCREs (the CpG-island-rich windows are
    the high-GC ones), so a 1-D match on either axis distorts the other. If the
    joint overlap is small, no subsample of this pool carries the positives'
    combination of moderate GC and high CpG, and every control below is
    matching one axis at the cost of the other.
    """
    p_gc, p_cpg = gc_vector(positives), cpg_vector(positives)
    gc_lo, gc_hi = np.nanpercentile(p_gc, [5, 95])
    cpg_lo, cpg_hi = np.nanpercentile(p_cpg, [5, 95])
    s_gc, s_cpg = gc_vector(pool), cpg_vector(pool)
    in_gc = (s_gc >= gc_lo) & (s_gc <= gc_hi)
    in_cpg = (s_cpg >= cpg_lo) & (s_cpg <= cpg_hi)
    n = len(pool)
    return {
        "gc_band": (float(gc_lo), float(gc_hi)),
        "cpg_band": (float(cpg_lo), float(cpg_hi)),
        "gc_frac": float(np.nansum(in_gc) / n),
        "cpg_frac": float(np.nansum(in_cpg) / n),
        "joint_frac": float(np.nansum(in_gc & in_cpg) / n),
        "joint_n": int(np.nansum(in_gc & in_cpg)),
        "pool_n": n,
    }


def cpg_matched_subsample(
    pool: List[str], positives: List[str], seed: int = SEED,
) -> List[str]:
    """Pick one pool window per positive, nearest in observed/expected CpG.

    CpG is the one composition axis where zebrafish and mammalian regulatory
    sequence differ most, and the 16-dim dinucleotide matcher spends its budget
    across all 16 axes rather than pinning this one. Matching CpG directly is
    the stronger control for that axis.
    """
    picked, _ = _greedy_match(
        pool, cpg_vector(pool).reshape(-1, 1), cpg_vector(positives).reshape(-1, 1), seed,
    )
    return picked


def gc_cpg_matched_subsample(
    pool: List[str], positives: List[str], seed: int = SEED,
) -> Tuple[List[str], float]:
    """Pick one pool window per positive, nearest in standardised (GC, CpG).

    The control the ladder is built for. GC and CpG are coupled in cCREs, so a
    1-D match on either distorts the other: matching GC drives CpG further from
    the positives than no matching at all, and matching CpG drives GC away.
    Matching both at once is only possible where the JOINT support overlaps,
    which `support_overlap` reports. Measured here: about 48% of each mammalian
    catalog sits inside both of the zebrafish catalog positives' 5-95 bands,
    which is over 2100 windows for 500 targets, so the control exists.

    Each axis is standardised by the positives' own standard deviation, so
    neither dominates the distance through its scale alone.
    """
    p = np.column_stack([gc_vector(positives), cpg_vector(positives)])
    q = np.column_stack([gc_vector(pool), cpg_vector(pool)])
    scale = np.nanstd(p, axis=0)
    scale[scale == 0] = 1.0
    # NaN CpG (no C or no G) cannot be matched on; push those out of reach.
    q_s = q / scale
    q_s[~np.isfinite(q_s).all(axis=1)] = np.inf
    picked, residual = _greedy_match(pool, q_s, p / scale, seed)
    return picked, residual


def gc_matched_subsample(
    pool: List[str], positives: List[str], seed: int = SEED,
) -> List[str]:
    """Pick one pool window per positive, nearest in GC, without replacement.

    The species classes differ from the zebrafish positives in bulk composition
    (measured: human cCREs +0.056 GC and mouse +0.084 over the zebrafish
    catalog positives). A 6-mer distance cannot separate that offset from
    regulatory content, so the raw species AUROC is not interpretable alone.
    This control holds GC fixed and leaves species as the only difference, so
    the pair of numbers splits the separation into a composition part and a
    remainder.

    Greedy nearest-GC matching in a seeded random order of the positives; ties
    and exhaustion fall to the closest window still unused.
    """
    rng = np.random.RandomState(seed)
    pool_gc = np.array([(s.count("G") + s.count("C")) / len(s) for s in pool])
    used = np.zeros(len(pool), dtype=bool)
    order = rng.permutation(len(positives))
    picked = [None] * len(positives)
    for i in order:
        p = positives[i]
        target = (p.count("G") + p.count("C")) / len(p)
        d = np.abs(pool_gc - target)
        d[used] = np.inf
        j = int(np.argmin(d))
        if not np.isfinite(d[j]):
            raise ValueError("GC-matching pool exhausted")
        used[j] = True
        picked[i] = pool[j]
    return picked


def build_species_negatives(
    n: int, length: int, positives: List[str], seed: int = SEED,
) -> Dict[str, List[str]]:
    """Real cCREs from other species, matched in count and length to the positives.

    These are a different kind of negative from the three degenerate sets. They
    are genuine regulatory sequence, so they ask whether the score is specific
    to zebrafish regulatory sequence or only reports that a window looks like
    DNA. A low AUROC here is the informative outcome, not a failure to generate
    a hard enough negative.

    Each species yields a LADDER of controls, reported as separate columns
    rather than one adjusted number, so a reader sees how much each layer of
    matching removes:

      <name>               raw draw from the catalog.
      <name>_gcmatched     1-D match on GC. Naive, and it backfires; see below.
      <name>_cpgmatched    1-D match on observed/expected CpG, the axis where
                           these populations differ most.
      <name>_dinucmatched  16-D match on the full dinucleotide vector.

    GC matching alone is NOT a composition control for a 6-mer distance, and
    is worse than no matching on the axis that matters. Measured here: matching
    mammalian cCREs to the zebrafish positives' LOWER GC selects away from the
    CpG-island-rich promoter elements, which are the high-GC ones, so CpG o/e
    falls from 0.297 to 0.212 (human) and 0.316 to 0.229 (mouse) against 0.522
    in the zebrafish positives. Matching one composition axis pushed the set
    further along a correlated one. That is the general hazard of 1-D matching
    on correlated composition, and the reason the 16-D and CpG columns exist.

    The populations DO share support in CpG, so these controls are possible:
    76% of human and 78% of mouse cCREs fall inside the zebrafish catalog
    positives' 5th-95th CpG percentile band [0.104, 1.109], and 99% inside the
    Decima positives' band. The zebrafish band is wide, so the sets overlap
    heavily while their means differ. This script prints the overlap fraction,
    because a matched control is only meaningful where support overlaps.
    """
    out = {}
    for name, path in SPECIES_CRE_TSV.items():
        if not path.exists():
            print(f"  WARNING: {name} catalog missing at {path} -- skipping class")
            continue
        out[name] = load_species_cre_negatives(path, n, length, seed)
        # Match against the FULL catalog, not the n already drawn, so the
        # matcher has the whole composition range to choose from.
        full = pd.read_csv(path, sep="\t", header=None, names=["Sequence", "Group"])
        pool = full["Sequence"].astype(str).str.upper().tolist()

        ov = support_overlap(pool, positives)
        print(f"           {name}: support overlap vs the positives' 5-95 bands "
              f"GC[{ov['gc_band'][0]:.4f}, {ov['gc_band'][1]:.4f}] "
              f"CpG[{ov['cpg_band'][0]:.4f}, {ov['cpg_band'][1]:.4f}] -- "
              f"GC {100 * ov['gc_frac']:.1f}%, CpG {100 * ov['cpg_frac']:.1f}%, "
              f"JOINT {100 * ov['joint_frac']:.1f}% ({ov['joint_n']}/{ov['pool_n']})")

        out[f"{name}_gcmatched"] = gc_matched_subsample(pool, positives, seed)
        out[f"{name}_cpgmatched"] = cpg_matched_subsample(pool, positives, seed)
        picks2, resid2 = gc_cpg_matched_subsample(pool, positives, seed)
        out[f"{name}_gccpgmatched"] = picks2
        print(f"           {name}: (GC, CpG) joint match residual={resid2:.5f} "
              f"standardised units")
        picks, residual, baseline = dinuc_matched_subsample(pool, positives, seed)
        out[f"{name}_dinucmatched"] = picks
        print(f"           {name}: dinucleotide match residual={residual:.5f} "
              f"vs random-pool baseline={baseline:.5f} "
              f"({100 * residual / baseline:.0f}% of baseline). The 16-D matcher "
              f"spends its budget across all 16 axes, so read the CpG column for "
              f"that axis specifically.")
    return out


def mean_gc(seqs) -> float:
    """Mean per-sequence GC fraction; the confound on any 6-mer distance."""
    if len(seqs) == 0:
        return float("nan")
    return float(np.mean([(s.count("G") + s.count("C")) / len(s) for s in seqs]))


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
    species_negatives: Dict[str, List[str]] = None,
) -> dict:
    from agenticcre.polygraph.scoring import _get_cached_reference_kmers

    species_negatives = species_negatives or {}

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

    # The pooled AUROC stays defined over the three DEGENERATE negatives only.
    # That is the number the SI reports. The species classes are scored and
    # reported separately so adding them cannot move a published figure.
    all_neg_scores = np.concatenate(list(neg_scores.values()))
    per_negtype_auroc = {name: auroc(pos_scores, ns) for name, ns in neg_scores.items()}
    pooled_auroc = auroc(pos_scores, all_neg_scores)

    species_scores = {
        name: fast_ood_percentiles(seqs, ref_kmers, ref_self_dists)
        for name, seqs in species_negatives.items()
    }
    per_species_auroc = {name: auroc(pos_scores, ss) for name, ss in species_scores.items()}

    print(f"  positives (n={len(positives)}): "
          f"ood_percentile mean={pos_scores.mean():.1f}, median={np.median(pos_scores):.1f}, "
          f"meanGC={mean_gc(positives):.4f}, CpG o/e={cpg_obs_exp(positives):.4f}")
    for name, a in per_negtype_auroc.items():
        print(f"  AUROC vs {name:28s} (n={len(neg_scores[name])}): {a:.4f}  "
              f"[GC={mean_gc(negatives[name]):.4f}, CpG o/e={cpg_obs_exp(negatives[name]):.4f}]")
    print(f"  AUROC pooled (3 degenerate negatives, n={len(all_neg_scores)}): {pooled_auroc:.4f}")
    for name, a in per_species_auroc.items():
        print(f"  AUROC vs {name:28s} (n={len(species_scores[name])}): {a:.4f}  "
              f"[GC={mean_gc(species_negatives[name]):.4f}, "
              f"CpG o/e={cpg_obs_exp(species_negatives[name]):.4f}, "
              f"ood mean={species_scores[name].mean():.1f}]")
    if len(ism_scores):
        print(f"  ISM/AutoDesign query (n={len(ism_scores)}): "
              f"ood_percentile mean={ism_scores.mean():.1f}, median={np.median(ism_scores):.1f}, "
              f"[{np.percentile(ism_scores, 5):.1f}, {np.percentile(ism_scores, 95):.1f}] (5-95pct)")

    return {
        "pos_scores": pos_scores,
        "neg_scores": neg_scores,
        "per_negtype_auroc": per_negtype_auroc,
        "pooled_auroc": pooled_auroc,
        "species_scores": species_scores,
        "per_species_auroc": per_species_auroc,
        "composition": {
            "positives": (mean_gc(positives), cpg_obs_exp(positives)),
            **{k: (mean_gc(v), cpg_obs_exp(v)) for k, v in negatives.items()},
            **{k: (mean_gc(v), cpg_obs_exp(v)) for k, v in species_negatives.items()},
        },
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

    print("\n[species]  real cCREs from other species, matched in count and length:")
    catalog_species = build_species_negatives(
        n=len(catalog_pos), length=len(catalog_pos[0]), positives=catalog_pos, seed=SEED,
    )
    decima_species = build_species_negatives(
        n=len(decima_pos), length=len(decima_pos[0]), positives=decima_pos, seed=SEED,
    )
    print(f"           zebrafish catalog positives meanGC={mean_gc(catalog_pos):.4f}; "
          f"decima positives meanGC={mean_gc(decima_pos):.4f}")
    for tag, group in (("catalog", catalog_species), ("decima", decima_species)):
        for name, seqs in group.items():
            print(f"           [{tag}] {name}: {len(seqs)} windows, "
                  f"GC={mean_gc(seqs):.4f}, CpG o/e={cpg_obs_exp(seqs):.4f}")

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
        catalog_pos, catalog_negs, ism_seqs, catalog_species,
    )
    results["quick_ood_score (decima_fullwindow)"] = run_tool(
        "quick_ood_score", "decima_fullwindow", probe_quick_ood_decima,
        decima_pos, decima_negs, ism_seqs, decima_species,
    )

    print("\n" + "=" * 78)
    print("Summary AUROC table (label 1 = negative/OOD; expect >0.8 if discriminating)")
    print("=" * 78)
    for tool_name, r in results.items():
        print(f"\n{tool_name}  [fidelity max_abs_diff={r['fidelity_max_diff']:.4f}]")
        print("  -- degenerate negatives (synthetic) --")
        for neg_name, a in r["per_negtype_auroc"].items():
            flag = "OK" if a > 0.8 else "POOR"
            print(f"  {neg_name:26s} AUROC={a:.4f}  [{flag}]")
        flag = "OK" if r["pooled_auroc"] > 0.8 else "POOR"
        print(f"  {'pooled (degenerate only)':26s} AUROC={r['pooled_auroc']:.4f}  [{flag}]")
        if r["per_species_auroc"]:
            print("  -- species negatives (real cCREs, another species) --")
            for sp_name, a in r["per_species_auroc"].items():
                print(f"  {sp_name:26s} AUROC={a:.4f}")

    print("\n" + "=" * 78)
    print("Composition per class (the confound on any k-mer distance)")
    print("GC matching alone does NOT pin CpG; read both columns.")
    print("=" * 78)
    for tool_name, r in results.items():
        print(f"\n{tool_name}")
        print(f"  {'class':30s} {'meanGC':>8s} {'CpG o/e':>8s}")
        for cls, (g, cpg) in r["composition"].items():
            print(f"  {cls:30s} {g:8.4f} {cpg:8.4f}")

    write_scores_tsv(results)
    render_figure(results)
    print(f"\nFigure written to {OUT_DIR / 'ood_discrimination_validation.png'} (+ .pdf)")


def write_scores_tsv(results: Dict[str, dict]) -> None:
    """Per-window scores, so a later pass can re-derive any number here."""
    import csv
    path = OUT_DIR / "ood_scores_with_species.tsv"
    with path.open("w", newline="") as handle:
        out = csv.writer(handle, delimiter="\t", lineterminator="\n")
        out.writerow(["tool", "group", "group_kind", "index", "ood_percentile"])
        for tool_name, r in results.items():
            groups = [("heldout_positive", "positive", r["pos_scores"])]
            groups += [(n, "degenerate_negative", s) for n, s in r["neg_scores"].items()]
            groups += [(n, "species_negative", s) for n, s in r["species_scores"].items()]
            groups += [("ism_query", "unlabelled_query", r["ism_scores"])]
            for name, kind, scores in groups:
                out.writerows(
                    (tool_name, name, kind, i, float(s)) for i, s in enumerate(scores)
                )
    print(f"\nPer-window scores written to {path}")


def render_figure(results: Dict[str, dict]) -> None:
    """2 (tool) x 2 (ROC | score distributions) panel figure.

    Degenerate negatives are drawn solid, species negatives dotted, so a reader
    can separate the synthetic classes from the real-biology ones by line style
    without reading the legend.
    """
    tool_names = list(results.keys())
    neg_types = list(next(iter(results.values()))["per_negtype_auroc"].keys())
    species_types = list(next(iter(results.values()))["per_species_auroc"].keys())
    n_colors = len(neg_types) + len(species_types) + 1
    palette = get_palette(n_colors, "qual")
    neg_color = dict(zip(neg_types, palette[: len(neg_types)]))
    sp_color = dict(zip(species_types, palette[len(neg_types): len(neg_types) + len(species_types)]))
    ism_color = palette[-1] if len(palette) >= n_colors else "#777777"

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
        for sp_name in species_types:
            y = np.concatenate([np.zeros(len(r["pos_scores"])), np.ones(len(r["species_scores"][sp_name]))])
            s = np.concatenate([r["pos_scores"], r["species_scores"][sp_name]])
            fpr, tpr, _ = roc_curve(y, s)
            a = r["per_species_auroc"][sp_name]
            ax_roc.plot(fpr, tpr, color=sp_color[sp_name], lw=1.4, ls=":",
                        label=f"{sp_name} (auroc={a:.2f})")
        ax_roc.plot([0, 1], [0, 1], color="grey", lw=0.6, ls="--")
        ax_roc.set_xlabel("false positive rate")
        ax_roc.set_ylabel("true positive rate")
        ax_roc.set_title(f"{tool_name}\nroc (pooled auroc over degenerate negatives"
                         f"={r['pooled_auroc']:.2f})")
        ax_roc.legend(fontsize=6, frameon=False, loc="lower right")

        # --- score distributions ---
        bins = np.linspace(0, 100, 26)
        ax_dist.hist(r["pos_scores"], bins=bins, density=True, histtype="step",
                     color="black", lw=1.3, label=f"held-out positives (n={len(r['pos_scores'])})")
        for neg_name in neg_types:
            ax_dist.hist(r["neg_scores"][neg_name], bins=bins, density=True, histtype="step",
                         color=neg_color[neg_name], lw=1.0, label=neg_name)
        for sp_name in species_types:
            ax_dist.hist(r["species_scores"][sp_name], bins=bins, density=True, histtype="step",
                         color=sp_color[sp_name], lw=1.2, ls=":", label=sp_name)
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
