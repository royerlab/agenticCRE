"""
JASPAR Motif Scanning Tools for Claude Agent SDK Integration.

This module provides tools for scanning DNA sequences against the JASPAR
database of transcription factor binding site motifs. It uses the gReLU
library's motif scanning capabilities.

Key functions:
- jaspar_scan: Scan a sequence for JASPAR motifs
- get_jaspar_motif_info: Get information about a specific motif

Usage:
    from agenticcre.sdk.tools.jaspar_tools import jaspar_scan

    result = jaspar_scan(
        sequence="ATCGATCG...",
        pval_threshold=0.0001,
        top_n=50
    )
    for motif in result["motifs"]:
        print(f"{motif['tf_name']}: {motif['score']:.2f} at {motif['start']}")

Which gReLU API this uses, and why it changed (blocker B1b, 2026-09-11)
----------------------------------------------------------------------
This module used to import ``get_motif_database`` from
``grelu.interpret.motifs``. That function does not exist in any published
gReLU release (checked against gReLU 1.1.0, whose ``motifs`` module exports
``compare_motifs``, ``motifs_to_strings``, ``read_meme_file``,
``run_tomtom``, ``scan_sequences``, ``score_motifs``, ``score_sites`` and
``trim_pwm``). The import therefore raised ``ImportError`` on every call,
every call fell through to ``_scan_with_fallback``, and that fallback
regex-matched three hardcoded consensus strings and stamped every hit with
``pvalue = 0.0001`` marked in-code as a stand-in. So 100% of users,
authors included, received three fabricated p-values, and ``comp_bio_tools._scan_via_jaspar``
relabelled the result ``jaspar_2024`` on the way out.

The real API is two calls:

  * ``grelu.io.motifs.get_jaspar(release=, collection=, tax_group=)``
    returns ``{name: PPM}`` for a real JASPAR release. It reads pyjaspar's
    bundled SQLite releases, so it needs no network.
  * ``grelu.interpret.motifs.scan_sequences(seqs=, motifs=, pthresh=)``
    returns a DataFrame of FIMO hits with the columns ``motif``,
    ``sequence``, ``seq_idx``, ``start``, ``end``, ``strand``,
    ``fimo_score`` and ``fimo_p-value``. Note the column names: gReLU's own
    docstring still advertises ``score`` / ``pval``, which the installed
    version does not emit.

Every result now carries ``database_is_real`` and ``p_values_available``.
The consensus-regex fallback sets both to ``False``, reports
``database="fallback_consensus_regex"``, and emits ``pvalue: None`` — it no
longer invents a number. ``comp_bio_tools._scan_via_jaspar`` refuses a
result with ``database_is_real=False`` rather than relabelling it.
"""

from functools import lru_cache
from typing import Any, Dict, List, Optional

import numpy as np

#: Public ``database`` values mapped onto real ``grelu.io.motifs.get_jaspar``
#: query arguments. Keys are the only accepted ``database`` values; a value
#: with no ``tax_group`` means the whole collection for that release.
JASPAR_DATABASE_QUERIES: Dict[str, Dict[str, str]] = {
    "JASPAR2024_CORE_vertebrates": {
        "release": "JASPAR2024",
        "collection": "CORE",
        "tax_group": "vertebrates",
    },
    "JASPAR2024_CORE_all": {
        "release": "JASPAR2024",
        "collection": "CORE",
    },
    "JASPAR2022_CORE_vertebrates": {
        "release": "JASPAR2022",
        "collection": "CORE",
        "tax_group": "vertebrates",
    },
}

#: ``database`` label the consensus-regex fallback reports. Deliberately not
#: a JASPAR name: no code path may present the fallback as a real database.
FALLBACK_DATABASE_LABEL = "fallback_consensus_regex"

#: ``database`` values that denote an actual motif database. Anything not in
#: here (i.e. the fallback) must not be presented as a database scan.
#: ``comp_bio_tools._scan_via_jaspar`` gates on ``database_is_real``, which
#: is derived from this set.
REAL_MOTIF_DATABASES = frozenset(JASPAR_DATABASE_QUERIES)

#: Alphabet size of the uniform background FIMO assumes.
PWM_ALPHABET_SIZE = 4

#: What every scan path in this package does with an ambiguous base, and
#: why. Both ``jaspar_scan`` and ``comp_bio_tools.fimo_scan`` return this
#: string so the policy reaches a caller with the numbers it governs.
#:
#: gReLU's FIMO one-hot-encodes N as all-zero, so every position of an
#: N-only window contributes 0 to the log-odds sum and the window scores
#: exactly 0.0 — the score of an average window, which clears a loose
#: threshold. Measured on gReLU 1.1.0 / memelite 0.2.0 with JASPAR2024
#: CORE vertebrates, 500 bp of N at pthresh=1e-3: 139,020 hits, every one
#: with a fimo_score of exactly 0.0, over a sequence carrying no base
#: information at all. Their p-values are not one value: the same run
#: returns 206 distinct p-values from 2.10e-06 to 9.88e-04, because a
#: p-value depends on the matrix as well as the score. The score is what
#: makes the case: a window of pure assembly gap scores like an average
#: window and is reported as a hit.
AMBIGUOUS_BASE_POLICY = (
    "Windows containing an ambiguous base (N) are not scored. A PWM "
    "log-odds score and its uniform-background p-value are defined over "
    "A/C/G/T only, so a window overlapping an assembly gap yields no "
    "score, no p-value and no hit. The two scan paths reach that same "
    "result differently: the PWM path (CisBP / HOCOMOCO / Vierstra) skips "
    "an N-containing window before scoring it, and the gReLU JASPAR path "
    "lets FIMO score it and then drops the hit, counting the drops in "
    "n_hits_dropped_ambiguous_base. A dropped hit is NOT evidence that "
    "the TF does not bind there; nothing was tested at that position."
)


#: How ``n_tests`` is computed on the gReLU JASPAR path, returned beside it
#: so a caller can see the count is per motif rather than one length for
#: all of them.
N_TESTS_BASIS = (
    "sum over scanned motifs of the start windows that contain no N, "
    "times 2 for the two strands. A motif of length L is scored at start "
    "positions 0 .. len(sequence)-L-1, which is len(sequence)-L windows "
    "per strand -- one fewer than the len(sequence)-L+1 windows the motif "
    "fits in, because memelite does not score the final start. Motif "
    "lengths come from the loaded JASPAR matrices, so a short motif and a "
    "long one contribute different counts."
)

#: Emitted in place of ``n_tests`` when a motif width could not be read.
N_TESTS_UNAVAILABLE_BASIS = (
    "not computed: at least one scanned motif did not expose a matrix "
    "width, so the per-motif window count is unknown. No hypothesis count "
    "is reported rather than one derived from a single assumed length."
)


def _motif_width(ppm: Any) -> Optional[int]:
    """
    Return the length in base pairs of one JASPAR matrix, or ``None``.

    ``grelu.io.motifs.get_jaspar`` returns each matrix as a 2-D array with
    the alphabet on one axis and position on the other. Verified against
    gReLU 1.1.0 / JASPAR2024 CORE vertebrates: the arrays are
    ``(4, L)`` and every column sums to 1. The transposed layout is
    accepted too, so the width is whichever axis is not the alphabet.
    ``None`` means the width could not be read, which is not the same as a
    width of zero and must not be counted as one.
    """
    try:
        shape = np.asarray(ppm).shape
    except Exception:
        return None
    if len(shape) != 2:
        return None
    rows, cols = shape
    if rows == PWM_ALPHABET_SIZE:
        return int(cols)
    if cols == PWM_ALPHABET_SIZE:
        return int(rows)
    return None


def _count_tested_windows(
    sequence: str, motif_ppms: Dict[str, Any]
) -> Optional[int]:
    """
    Count the hypotheses one scan of ``sequence`` can report a hit for.

    One hypothesis is one (motif, start window, strand). The count uses
    each motif's own length, so it is not ``n_motifs x len(sequence) x 2``:
    a single sequence-length factor is wrong for every motif whose length
    is not 0. Matrix widths measured over the three declared releases:
    JASPAR2024 CORE vertebrates 5-33 bp over 879 matrices, JASPAR2024 CORE
    all 4-33 bp over 2346, JASPAR2022 CORE vertebrates 6-35 bp over 841.

    Measured on gReLU 1.1.0 / memelite 0.2.0 at ``pthresh=1.0``, the number
    of distinct start positions scored per strand was ``len(sequence) - L``
    for all eight combinations tried: sequence lengths 50, 137, 200 and 512
    against the 6 bp MA0004.1 and the 17 bp MA0159.1 matrices, four lengths
    times two matrices. memelite drops the final start window, hence
    ``len(sequence) - L`` and not ``len(sequence) - L + 1``.
    ``TestJasparNTestsUsesRealMotifLengths`` pins that rule against the
    installed gReLU.

    A window containing an N is excluded. ``jaspar_scan`` drops any hit
    over such a window, so it can never report one, and counting it would
    inflate the Bonferroni divisor a caller reads off ``n_tests``.

    Returns ``None`` if any motif width could not be read, because a
    partial count would understate the divisor.
    """
    n_prefix = np.concatenate((
        [0],
        np.cumsum(
            np.fromiter(
                (base == "N" for base in sequence),
                dtype=np.int64,
                count=len(sequence),
            )
        ),
    ))

    n_tests = 0
    for ppm in motif_ppms.values():
        width = _motif_width(ppm)
        if width is None:
            return None
        n_windows = len(sequence) - width
        if n_windows <= 0:
            continue
        n_in_window = n_prefix[width:width + n_windows] - n_prefix[:n_windows]
        n_tests += int(np.count_nonzero(n_in_window == 0)) * 2
    return n_tests


def _pvalue_floor(length: int) -> float:
    """
    Smallest p-value a length-``length`` motif can justify under a uniform
    i.i.d. background: ``4 ** -length``.

    At least one L-mer — the observed one — scores at least the observed
    score, and each L-mer has probability ``4 ** -L``, so the true p-value
    is never below this. Duplicated from
    ``comp_bio_tools._pvalue_floor`` rather than imported: comp_bio_tools
    imports this module, and the reverse import would be circular.
    """
    if length <= 0:
        return 1.0
    return float(PWM_ALPHABET_SIZE) ** (-int(length))


def _hits_by_significance(hits: Any) -> List[Any]:
    """
    Rows of a gReLU / memelite scan frame, most significant first.

    ``scan_sequences`` concatenates its output per matrix, so the frame
    arrives in the JASPAR database's own matrix order. That order carries
    no significance signal, so truncating it to ``top_n`` kept an
    arbitrary subset of the hits and dropped stronger ones.

    The key is the p-value this module reports, which is FIMO's value
    raised to the ``4 ** -L`` floor. Ranking on the raw value instead
    would put a clamped hit above a hit whose reported p-value is smaller.
    The clamp and the match length are read the same way as the scan loop
    in ``jaspar_scan``; the two must stay in step.

    Ties break on ``(motif, start, strand)``, so the same hits in a
    different row order give the same answer.
    """
    ordered = []
    for _, hit in hits.iterrows():
        matched_seq = str(hit.get("matched_seq", "") or "")
        start = int(hit["start"])
        end = int(hit["end"])
        motif_len = len(matched_seq) or max(end - start, 0)
        pvalue = max(float(hit["fimo_p-value"]), _pvalue_floor(motif_len))
        key = (pvalue, str(hit["motif"]), start, str(hit["strand"]))
        ordered.append((key, hit))

    # Sort on the key alone. Two rows of a frame do not compare, so a
    # fallback to the second element of the tuple would raise.
    ordered.sort(key=lambda item: item[0])
    return [hit for _, hit in ordered]


@lru_cache(maxsize=4)
def _load_jaspar_motifs(database: str) -> Dict[str, "np.ndarray"]:
    """
    Load one JASPAR release as ``{name: PPM}`` via gReLU, cached per name.

    pyjaspar reads its bundled SQLite file on every call. Three uncached
    loads of JASPAR2024 CORE vertebrates (879 matrices) took 3.67, 2.98 and
    2.86 s on this host, and the cached second call returns in microseconds.
    Callers such as ``motif_window_tools.score_motif_windows`` scan many
    sequences in a loop, so without this cache the load dominates.

    Returns the cached dict itself, not a copy. Treat it as read-only;
    ``grelu.interpret.motifs.scan_sequences`` does.

    Raises:
        ImportError: gReLU / pyjaspar not installed.
        KeyError: ``database`` is not in ``JASPAR_DATABASE_QUERIES``.
    """
    from grelu.io.motifs import get_jaspar

    return get_jaspar(**JASPAR_DATABASE_QUERIES[database])


def jaspar_scan(
    sequence: str,
    database: str = "JASPAR2024_CORE_vertebrates",
    pval_threshold: float = 0.0001,
    top_n: int = 50,
    return_positions: bool = True,
) -> Dict[str, Any]:
    """
    Scan a DNA sequence for JASPAR transcription factor binding motifs.

    Uses position weight matrices (PWMs) from the JASPAR database to identify
    potential TF binding sites in the input sequence.

    Args:
        sequence: DNA sequence to scan (A, T, G, C only)
        database: JASPAR database to use. Options:
                 - "JASPAR2024_CORE_vertebrates" (default)
                 - "JASPAR2024_CORE_all"
                 - "JASPAR2022_CORE_vertebrates"
        pval_threshold: P-value threshold for motif hits (default: 0.0001)
        top_n: Maximum number of motifs to return (default: 50). Hits are
               ranked by p-value before the cap applies, so the returned
               motifs are the most significant ones, in ascending p-value
               order. ``n_hits_before_top_n`` reports how many hits passed
               ``pval_threshold``. The fallback path computes no p-value
               and cannot rank its hits.
        return_positions: If True, include hit positions (default: True)

    Returns:
        Dict with:
            - motifs: List of motif hit dicts, each containing:
                - tf_name: Transcription factor name
                - tf_family: TF family (e.g., "bHLH", "Homeodomain")
                - motif_id: JASPAR matrix ID (e.g., "MA0499.3")
                - score: FIMO log-odds score
                - pvalue: FIMO p-value of the match, or ``None`` on the
                  fallback path, which computes no p-value at all
                - pvalue_basis: ``"grelu_fimo_uniform_background"`` or
                  ``"not_computed"``
                - start: Start position in sequence
                - end: End position in sequence
                - strand: Strand (+/-)
                - matched_seq: Matched sequence fragment
            - n_motifs: Total number of motif HITS returned. The cap is
              ``top_n`` and the hits kept are the most significant ones.
            - n_motifs_in_db: Number of PWMs actually scanned
            - n_hits_before_top_n: Rows in the frame that
              ``scan_sequences`` returns, one per hit at
              ``pval_threshold`` or below. The count comes before the
              ``top_n`` cap and before the drop of hits over an
              ambiguous base. It can exceed ``n_motifs`` when ``top_n``
              cut nothing. A value above ``n_motifs`` plus
              ``n_hits_dropped_ambiguous_base`` means the function
              stopped reading ranked hits at ``top_n`` and left some
              unread. Those hits rank below every returned hit. The
              fallback path does not return this key.
            - n_tests: Hypotheses this scan could report a hit for, one per
              (motif, start window, strand), computed from each matrix's own
              length. ``None`` when a matrix width could not be read.
            - n_tests_basis: How ``n_tests`` was computed, or why it is
              ``None``.
            - unique_tfs: Number of unique TFs among the returned motifs
            - tf_summary: Dict mapping TF name to hit count, over the
              returned motifs only
            - sequence_length: Length of input sequence
            - database: The resolved database label. On the fallback path
              this is ``FALLBACK_DATABASE_LABEL``, never a JASPAR name.
            - database_is_real: True only for an actual JASPAR scan.
            - p_values_available: True only when ``pvalue`` is a real number.
            - n_hits_dropped_ambiguous_base: hits FIMO returned over a
              window containing an N, dropped before they reached
              ``motifs``. See ``ambiguous_base_policy``.
            - ambiguous_base_policy: ``AMBIGUOUS_BASE_POLICY``.
            - multiple_testing_correction: always ``"none"`` — see below.

    Ambiguous bases:
        A window containing an N is never reported. gReLU's FIMO scores
        such a window (it encodes N as all-zero, so N positions add 0 to
        the log-odds sum) and this function drops the hit afterwards.
        ``AMBIGUOUS_BASE_POLICY`` states the rule and the measurement
        behind it.

    Statistical caveats (both real, both unfixed):
        * The p-values are RAW. No multiple-testing correction is applied,
          here or anywhere in this package. One scan tests ``n_tests``
          hypotheses, summed over the scanned motifs from each one's own
          length. ``n_motifs_in_db x positions x 2`` is not that number:
          it charges every matrix the full sequence length regardless of
          how many windows the matrix fits in.
        * FIMO's null model assumes a uniform base composition. Hit counts
          rise with the GC content of the input, so they are not comparable
          between sequences of different GC content.

    Example:
        >>> result = jaspar_scan("ATCGATCG" * 50, pval_threshold=0.001)
        >>> for m in result["motifs"][:5]:
        ...     print(f"{m['tf_name']}: p={m['pvalue']}")
    """
    # Validate sequence
    sequence = sequence.upper()
    valid_bases = set("ATGCN")
    # Both validation failures declare provenance like every other return.
    # The module promises that every result carries database_is_real and
    # p_values_available, and a caller that has to check whether the key is
    # there before reading it cannot enforce the promise: an absent key
    # reads as "not True" just as False does.
    if not all(b in valid_bases for b in sequence):
        invalid = set(sequence) - valid_bases
        return {
            "error": f"Invalid characters in sequence: {invalid}",
            "sequence_length": len(sequence),
            "database": database,
            # The docstring's rule for this flag is "True only for an
            # actual JASPAR scan". The sequence was rejected before any
            # matrix was loaded, so no scan happened.
            "database_is_real": False,
            "p_values_available": False,
        }

    if database not in JASPAR_DATABASE_QUERIES:
        return {
            "error": (
                f"Unknown database {database!r}. Supported: "
                f"{sorted(JASPAR_DATABASE_QUERIES)}."
            ),
            "sequence_length": len(sequence),
            "database": database,
            # The name is not one of this module's real databases, so no
            # result from it may claim to be a database scan.
            "database_is_real": False,
            "p_values_available": False,
        }

    try:
        # Real gReLU API. `scan_sequences` runs memelite's FIMO.
        from grelu.interpret.motifs import scan_sequences
    except ImportError as exc:
        return _scan_with_fallback(
            sequence,
            pval_threshold,
            top_n,
            return_positions,
            reason=(
                f"gReLU is not importable ({exc}), so no real JASPAR "
                f"database could be loaded."
            ),
        )

    try:
        motif_ppms = _load_jaspar_motifs(database)
    except ImportError as exc:
        return _scan_with_fallback(
            sequence,
            pval_threshold,
            top_n,
            return_positions,
            reason=(
                f"gReLU / pyjaspar is not importable ({exc}), so no real "
                f"JASPAR database could be loaded."
            ),
        )
    except Exception as e:
        return {
            "error": (
                f"Could not load {database!r}: {type(e).__name__}: {e}"
            ),
            "database": database,
            "database_is_real": True,
            "p_values_available": False,
            "sequence_length": len(sequence),
        }

    try:
        hits = scan_sequences(
            seqs=[sequence],
            motifs=motif_ppms,
            pthresh=pval_threshold,
        )
    except Exception as e:
        # A real database was requested and could not be scanned. Say so;
        # do NOT quietly substitute the fallback for a named JASPAR release.
        return {
            "error": (
                f"JASPAR scan against {database!r} failed: "
                f"{type(e).__name__}: {e}"
            ),
            "database": database,
            "database_is_real": True,
            "p_values_available": False,
            "sequence_length": len(sequence),
        }

    motifs: List[Dict[str, Any]] = []
    tf_counts: Dict[str, int] = {}
    n_floored = 0
    n_dropped_ambiguous = 0

    # Rank before the cap applies, so `top_n` keeps the `top_n` most
    # significant hits. The frame itself arrives in JASPAR matrix order.
    for hit in _hits_by_significance(hits):
        if len(motifs) >= top_n:
            break

        # gReLU 1.1.0 keys motifs as "<matrix_id>_<tf_name>", e.g.
        # "MA0499.3_MYOD1". Split on the FIRST underscore only: TF names
        # contain underscores and "::" for heterodimers.
        raw_name = str(hit["motif"])
        motif_id, _, tf_name = raw_name.partition("_")
        if not tf_name:
            motif_id, tf_name = "", raw_name

        score = float(hit["fimo_score"])
        pvalue = float(hit["fimo_p-value"])
        start = int(hit["start"])
        end = int(hit["end"])
        strand = str(hit["strand"])

        # The scanned window, read back off the input sequence. memelite
        # reports start/end in the forward frame for a hit on either
        # strand, so this is the right slice either way, and it resolves
        # whether or not `return_positions` was asked for.
        #
        # Measured, not assumed. gReLU 1.1.0 / memelite 0.2.0, JASPAR2024
        # CORE vertebrates, 200 bp random sequence (numpy default_rng seed
        # 11) at pthresh=1e-3: 249 hits, 142 on the `-` strand. For all 142,
        # matched_seq == sequence[start:end]; for 0 of 142 it equalled
        # revcomp(sequence[start:end]). end - start equalled the matrix
        # width for every hit on both strands.
        # TestReverseStrandAmbiguousBaseMapping re-measures that against
        # the installed gReLU and holds a fixture that fails if this slice
        # is ever mirrored for the reverse strand.
        window = sequence[start:end]

        # Drop a hit over an ambiguous base. gReLU's FIMO one-hot-encodes
        # N as all-zero, which contributes 0 to the log-odds sum, so an
        # N-containing window gets a score and a p-value drawn from
        # positions that carry no base information. `comp_bio_tools.
        # _scan_with_pwms` already skips such a window before scoring; this
        # is the same rule applied to a path that scores it first. See
        # AMBIGUOUS_BASE_POLICY for the measurement that motivated it.
        if "N" in window:
            n_dropped_ambiguous += 1
            continue

        matched_seq = str(hit.get("matched_seq", "") or "")
        if return_positions and not matched_seq:
            matched_seq = window

        # memelite's FIMO reports p = 0.0 for some hits. Measured on gReLU
        # 1.1.0 / memelite 0.2.0 with JASPAR2024 CORE vertebrates at
        # pthresh=1e-3, over 2 kb sequences drawn with numpy default_rng
        # seed 3: the uniform sequence gave 5 hits with p == 0.0 out of
        # 2970 (matched length 5 bp), and an 80%-GC sequence gave 13 out of
        # 4227 (matched lengths 5 and 6 bp). Those counts depend on the
        # draw, so the seed is stated. What does not depend on the draw is
        # that zeros occur and that the shortest matrices produce them.
        # Zero is not a p-value any finite null can produce, so clamp to
        # 4**-L: the probability of one specific L-mer under a uniform
        # i.i.d. background, hence a provable lower bound on the true
        # p-value. The same clamp catches any non-zero value below the
        # floor, which is equally unjustifiable, because only 4**L distinct
        # L-mers exist. On both seeded fixtures every clamp was an exact
        # zero and neither produced a non-zero value under the floor.
        # Each clamp is flagged per hit so a floored value is never
        # mistaken for a derived one.
        motif_len = len(matched_seq) or max(end - start, 0)
        floor = _pvalue_floor(motif_len)
        pvalue_basis = "grelu_fimo_uniform_background"
        if pvalue < floor:
            pvalue = floor
            pvalue_basis = "grelu_fimo_clamped_to_4**-L_floor"
            n_floored += 1

        motif_dict: Dict[str, Any] = {
            "tf_name": tf_name,
            "tf_family": _infer_tf_family(tf_name),
            "motif_id": motif_id,
            "score": score,
            "pvalue": pvalue,
            "pvalue_basis": pvalue_basis,
            "strand": strand,
        }

        if return_positions:
            motif_dict.update({
                "start": start,
                "end": end,
                "matched_seq": matched_seq,
            })

        motifs.append(motif_dict)
        tf_counts[tf_name] = tf_counts.get(tf_name, 0) + 1

    n_tests = _count_tested_windows(sequence, motif_ppms)
    return {
        "motifs": motifs,
        "n_motifs": len(motifs),
        "n_motifs_in_db": len(motif_ppms),
        "n_hits_before_top_n": int(len(hits)),
        # Hypotheses this scan could report a hit for, one per (motif,
        # start window, strand), computed from each matrix's own length.
        # None when a width could not be read. See _count_tested_windows.
        "n_tests": n_tests,
        "n_tests_basis": (
            N_TESTS_BASIS if n_tests is not None else N_TESTS_UNAVAILABLE_BASIS
        ),
        "unique_tfs": len(tf_counts),
        "tf_summary": tf_counts,
        "sequence_length": len(sequence),
        "pval_threshold": pval_threshold,
        "database": database,
        "database_is_real": True,
        "p_values_available": True,
        # Hits whose FIMO p-value underflowed to 0.0 and were clamped to
        # 4**-L. Each such hit says so in its own `pvalue_basis`.
        "n_p_values_floored": n_floored,
        # Hits FIMO returned over a window containing an N, dropped before
        # they reached `motifs`. See AMBIGUOUS_BASE_POLICY.
        "n_hits_dropped_ambiguous_base": n_dropped_ambiguous,
        "ambiguous_base_policy": AMBIGUOUS_BASE_POLICY,
        "multiple_testing_correction": "none",
        "background_model": "uniform (FIMO default); hit counts rise with GC content",
    }


def _infer_tf_family(tf_name: str) -> str:
    """Infer TF family from TF name (simplified heuristic)."""
    tf_lower = tf_name.lower()

    # Common TF families and their characteristic names
    family_patterns = {
        "bHLH": ["myod", "myog", "twist", "hand", "neurod", "ascl", "tcf", "myc", "max"],
        "Homeodomain": ["hox", "pax", "otx", "dlx", "lhx", "msx", "nkx", "emx", "pbx"],
        "Zinc finger": ["sp1", "klf", "egr", "zic", "gfi", "snai", "zeb", "gli"],
        "bZIP": ["jun", "fos", "atf", "creb", "cebp", "maf", "nrf", "bach"],
        "Nuclear receptor": ["rxr", "rar", "nr", "ppar", "thr", "vdr", "er"],
        "MADS-box": ["mef2", "srf"],
        "ETS": ["ets", "elk", "gabp", "fli", "erg"],
        "FOX": ["fox", "foxa", "foxo", "foxp"],
        "SOX": ["sox", "sry"],
        "Runt": ["runx"],
        "T-box": ["tbx", "brachyury"],
    }

    for family, patterns in family_patterns.items():
        if any(p in tf_lower for p in patterns):
            return family

    return "Unknown"


def _scan_with_fallback(
    sequence: str,
    pval_threshold: float,
    top_n: int,
    return_positions: bool,
    reason: str = "gReLU is not available.",
) -> Dict[str, Any]:
    """
    Last-resort consensus-string matcher for environments without gReLU.

    This is NOT a motif database scan. It regex-matches three hardcoded
    IUPAC consensus strings and computes no statistics of any kind:

    * ``pvalue`` is ``None`` and ``pvalue_basis`` is ``"not_computed"``.
      This function previously stamped every hit with
      a hardcoded ``pvalue = 0.0001``, which is where blocker B1b's
      fabricated p-value came from. There is no PWM and no null model
      here, so there is no p-value to report.
    * ``score`` is the matched string's LENGTH, not a log-odds score. It
      is reported as ``score_basis="match_length"`` so it cannot be read
      as a PWM score.
    * ``database`` is ``FALLBACK_DATABASE_LABEL`` and
      ``database_is_real`` is ``False``. No caller may relabel this as a
      JASPAR release.
    * ``motif_id`` is a local ``consensus:<name>`` identifier. These hits
      carry NO JASPAR accession. They used to claim ``MA0499.2``,
      ``MA0052.4`` and ``MA0083.3``; the consensus strings were never
      derived from those matrices, and two of the three accessions do not
      even exist in JASPAR 2024 (MyoD is MA0499.3 and MEF2A is MA0052.5
      in the CORE vertebrates set actually shipped by pyjaspar).

    ``pval_threshold`` is accepted for signature compatibility and is
    recorded in the response as ``pval_threshold_ignored``. It cannot be
    applied: nothing here produces a p-value to compare it against.
    """
    # Three textbook IUPAC consensus strings. Not a database, not a
    # substitute for one — a smoke-test path only. No JASPAR accession is
    # asserted: the `consensus:` prefix marks these as local identifiers.
    BASIC_MOTIFS = {
        "MyoD": {
            "consensus": "CANNTG",
            "family": "bHLH",
            "motif_id": "consensus:MyoD_CANNTG",
        },
        "Mef2": {
            "consensus": "YTAWWWWTAR",
            "family": "MADS-box",
            "motif_id": "consensus:Mef2_YTAWWWWTAR",
        },
        "SRF": {
            "consensus": "CCWWWWWWGG",
            "family": "MADS-box",
            "motif_id": "consensus:SRF_CCWWWWWWGG",
        },
    }

    import re

    motifs = []
    tf_counts = {}

    for tf_name, motif_info in BASIC_MOTIFS.items():
        # Convert IUPAC to regex
        iupac_to_regex = {
            'A': 'A', 'T': 'T', 'G': 'G', 'C': 'C',
            'R': '[AG]', 'Y': '[CT]', 'S': '[GC]', 'W': '[AT]',
            'K': '[GT]', 'M': '[AC]', 'B': '[CGT]', 'D': '[AGT]',
            'H': '[ACT]', 'V': '[ACG]', 'N': '[ATGC]',
        }

        pattern = ''.join(iupac_to_regex.get(c, c) for c in motif_info["consensus"])

        # Search both strands
        for strand in ['+', '-']:
            search_seq = sequence if strand == '+' else _reverse_complement(sequence)

            for match in re.finditer(pattern, search_seq):
                start = match.start()
                end = match.end()

                if strand == '-':
                    # Adjust coordinates for reverse strand
                    start = len(sequence) - end
                    end = len(sequence) - match.start()

                if len(motifs) >= top_n:
                    break

                motif_dict = {
                    "tf_name": tf_name,
                    "tf_family": motif_info["family"],
                    "motif_id": motif_info["motif_id"],
                    # Match length, NOT a PWM log-odds score.
                    "score": float(len(match.group())),
                    "score_basis": "match_length",
                    # No PWM, no null model, therefore no p-value.
                    "pvalue": None,
                    "pvalue_basis": "not_computed",
                    "strand": strand,
                }

                if return_positions:
                    motif_dict.update({
                        "start": start,
                        "end": end,
                        "matched_seq": sequence[start:end],
                    })

                motifs.append(motif_dict)
                tf_counts[tf_name] = tf_counts.get(tf_name, 0) + 1

    return {
        "motifs": motifs,
        "n_motifs": len(motifs),
        "n_motifs_in_db": len(BASIC_MOTIFS),
        "unique_tfs": len(tf_counts),
        "tf_summary": tf_counts,
        "sequence_length": len(sequence),
        "pval_threshold_ignored": pval_threshold,
        "database": FALLBACK_DATABASE_LABEL,
        "database_is_real": False,
        "p_values_available": False,
        "multiple_testing_correction": "none",
        "warning": (
            "NOT A MOTIF DATABASE SCAN. "
            f"{reason} "
            f"This response comes from a consensus-string regex over "
            f"{len(BASIC_MOTIFS)} hardcoded IUPAC patterns "
            f"({', '.join(BASIC_MOTIFS)}), not from JASPAR or any other "
            "motif database. No p-value was computed: every hit reports "
            "pvalue=None. `score` is the matched string's length, not a "
            "log-odds score. Do not report these hits as a JASPAR result, "
            "and do not compare them to a real scan. Install gReLU "
            "(grelu.io.motifs.get_jaspar + "
            "grelu.interpret.motifs.scan_sequences) for a real scan."
        ),
    }


def _reverse_complement(sequence: str) -> str:
    """Get reverse complement of DNA sequence."""
    complement = {'A': 'T', 'T': 'A', 'G': 'C', 'C': 'G', 'N': 'N'}
    return ''.join(complement.get(b, 'N') for b in reversed(sequence.upper()))


def get_jaspar_motif_info(
    motif_id: str,
    database: str = "JASPAR2024_CORE_vertebrates",
) -> Dict[str, Any]:
    """
    Get information about a specific JASPAR motif.

    Args:
        motif_id: JASPAR matrix ID (e.g., "MA0499.3"). Matching is exact
            on the matrix ID, including the version suffix.
        database: One of ``JASPAR_DATABASE_QUERIES``.

    Returns:
        Dict with ``motif_id``, ``tf_name``, ``consensus`` (the per-position
        argmax of the PPM, IUPAC single letters only), ``family`` (inferred
        by ``_infer_tf_family``, a name heuristic — not a JASPAR field),
        ``length``, ``pwm`` (the position probability matrix as a nested
        list, shape (L, 4), A/C/G/T columns) and ``database``.

        ``tf_class`` and ``species`` are NOT returned. gReLU's
        ``get_jaspar`` hands back only ``{name: PPM}``, so this module has
        no access to JASPAR's structural class or species annotations;
        returning an invented value for them would be fabrication. Query
        the JASPAR REST API directly if you need those fields.
    """
    if database not in JASPAR_DATABASE_QUERIES:
        return {
            "error": (
                f"Unknown database {database!r}. Supported: "
                f"{sorted(JASPAR_DATABASE_QUERIES)}."
            ),
            "motif_id": motif_id,
        }

    try:
        motif_ppms = _load_jaspar_motifs(database)
    except ImportError as exc:
        return {
            "error": f"gReLU is not importable ({exc}); cannot read JASPAR.",
            "motif_id": motif_id,
        }
    except Exception as e:
        return {
            "error": (
                f"Could not load {database!r}: {type(e).__name__}: {e}"
            ),
            "motif_id": motif_id,
        }

    for raw_name, ppm in motif_ppms.items():
        this_id, _, tf_name = str(raw_name).partition("_")
        if this_id != motif_id:
            continue
        # gReLU returns PPMs of shape (4, L) with A/C/G/T rows.
        arr = np.asarray(ppm, dtype=float)
        if arr.ndim != 2 or 4 not in arr.shape:
            return {
                "error": f"Unexpected PPM shape {arr.shape} for {motif_id}.",
                "motif_id": motif_id,
            }
        if arr.shape[0] == 4 and arr.shape[1] != 4:
            arr = arr.T  # -> (L, 4)
        consensus = "".join("ACGT"[int(i)] for i in arr.argmax(axis=1))
        return {
            "motif_id": motif_id,
            "tf_name": tf_name or raw_name,
            "consensus": consensus,
            "family": _infer_tf_family(tf_name or raw_name),
            "length": int(arr.shape[0]),
            "pwm": arr.tolist(),
            "database": database,
        }

    return {
        "error": f"Motif {motif_id} not found in {database}",
        "motif_id": motif_id,
        "n_motifs_searched": len(motif_ppms),
    }


def summarize_motif_hits(
    motifs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Summarize motif hits by TF family and name.

    Args:
        motifs: List of motif dicts from jaspar_scan

    Returns:
        Summary dict with counts and distributions
    """
    if not motifs:
        return {"error": "No motifs to summarize", "n_motifs": 0}

    tf_counts = {}
    family_counts = {}

    for m in motifs:
        tf = m.get("tf_name", "Unknown")
        family = m.get("tf_family", "Unknown")

        tf_counts[tf] = tf_counts.get(tf, 0) + 1
        family_counts[family] = family_counts.get(family, 0) + 1

    # Sort by count
    top_tfs = sorted(tf_counts.items(), key=lambda x: x[1], reverse=True)[:10]
    top_families = sorted(family_counts.items(), key=lambda x: x[1], reverse=True)

    return {
        "n_motifs": len(motifs),
        "unique_tfs": len(tf_counts),
        "unique_families": len(family_counts),
        "top_tfs": top_tfs,
        "family_distribution": dict(top_families),
        "tf_counts": tf_counts,
    }


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

JASPAR_TOOL_SCHEMAS = [
    {
        "name": "jaspar_scan",
        "description": (
            "Scan a DNA sequence for transcription factor binding motifs using the "
            "JASPAR database. Returns list of motif hits with TF names, scores, "
            "p-values, and positions. Useful for identifying what TFs might bind "
            "to a designed regulatory sequence."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {
                    "type": "string",
                    "description": "DNA sequence to scan (A, T, G, C only)"
                },
                "database": {
                    "type": "string",
                    "description": "JASPAR database to use",
                    "enum": ["JASPAR2024_CORE_vertebrates", "JASPAR2024_CORE_all",
                             "JASPAR2022_CORE_vertebrates"],
                    "default": "JASPAR2024_CORE_vertebrates"
                },
                "pval_threshold": {
                    "type": "number",
                    "description": "P-value threshold for motif hits",
                    "default": 0.0001
                },
                "top_n": {
                    "type": "integer",
                    "description": (
                        "Maximum number of motifs to return. Hits are "
                        "ranked by p-value first, so the most significant "
                        "ones are kept. n_hits_before_top_n reports how "
                        "many hits passed pval_threshold."
                    ),
                    "default": 50
                }
            },
            "required": ["sequence"]
        }
    },
    {
        "name": "summarize_motif_hits",
        "description": (
            "Summarize motif hits by transcription factor and family. "
            "Shows distribution of TF binding sites in a sequence."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "motifs": {
                    "type": "array",
                    "description": "List of motif dicts from jaspar_scan"
                }
            },
            "required": ["motifs"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

JASPAR_TOOL_FUNCTIONS = {
    "jaspar_scan": jaspar_scan,
    "get_jaspar_motif_info": get_jaspar_motif_info,
    "summarize_motif_hits": summarize_motif_hits,
}


def handle_jaspar_tool_call(
    tool_name: str,
    tool_input: Dict[str, Any]
) -> Dict[str, Any]:
    """Dispatch a JASPAR motif tool call."""
    if tool_name not in JASPAR_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available: {list(JASPAR_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return JASPAR_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
