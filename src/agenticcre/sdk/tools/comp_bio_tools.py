"""
Comp-biologist motif scanning + TF role classification tools (PR-E.2 +
revised motif-DB priority 2026-05-08).

Exposes two tool functions consumed by the comp-biologist sub-agent's MCP
wrappers in ``src/agenticcre/mcp/analysis_server.py``:

- ``fimo_scan(sequence, motif_db, p_threshold, organism, tf_filter)``
  Motif scan with **organism-aware default** (per revised §3.1 of the
  human curation review):

  - ``organism="zebrafish"`` -> ``motif_db`` defaults to ``"cisbp"``
    (CellOracle's CisBP_ver2_Danio_rerio dataset; 5,298 PWMs with
    explicit zebrafish coverage including OTX/EN/GBX/LMX/DMBX/IRX MHB
    drivers — exactly the gap that JASPAR2024 has via ortholog
    inference).
  - ``organism="human" | "mouse"`` -> ``motif_db`` defaults to
    ``"jaspar_2024"`` (community standard with broad mammalian TF
    coverage). HOCOMOCO v12 is a secondary option for fine-grained
    cell-line-specific scans.

  All four databases (cisbp, jaspar_2024, hocomoco_v12, vierstra_v2)
  remain explicitly selectable via the ``motif_db`` parameter.

  IMPORTANT — negative-motif-evidence caveat (§3.2 of the curation review,
  cross-cutting concern #3 in role-based-agent-refactor-DECISIONS.md):
  absence of a motif hit at a given threshold/database does NOT mean the
  TF cannot bind. PWMs are imperfect summaries of in-vitro selection
  data, and TF binding depends on chromatin context, cooperative
  interactions, and post-translational modifications no scan captures.
  The tool encodes this caveat in the return schema's
  ``metadata.coverage_caveat`` field; consumers MUST surface the caveat
  rather than asserting "TF X does not bind."

- ``classify_tfs(tf_list, organism, celltype)``
  Classifies each TF as ``general-activator`` / ``general-repressor`` /
  ``celltype-specific`` / ``unknown`` against
  ``src/agenticcre/data/tf_roles.yaml`` (D-7). Falls back to a PubMed
  WebFetch for TFs not in the YAML — fabricating a classification is
  forbidden, ``class="unknown"`` is the correct response when evidence
  is absent.

  Returns NO literature citations. ``tf_roles.yaml`` schema v1 carried a
  ``citations`` PMID list of 160 citations over 94 unique PMIDs. Resolving
  all 94 against PubMed found 2 PMIDs with no PubMed record, and for 145 of
  the 160 citations the cited record never names the citing gene, so the
  field was removed in schema v2 (2026-09-11) rather than re-curated. The
  role annotations were kept and every response now carries
  ``evidence_basis`` + ``ROLE_EVIDENCE_CAVEAT`` saying they are uncited
  curated assertions. ``ROLE_EVIDENCE_CAVEAT`` states the rule behind the
  145 and names the script that reproduces it.

Statistical honesty
-------------------
Neither tool applies any multiple-testing correction, and ``fimo_scan``'s
PWM null model assumes a uniform 0.25-per-base background. Both facts are
stated in ``STATISTICS_CAVEAT`` and returned in every ``fimo_scan``
payload (``metadata.multiple_testing_correction`` is always ``"none"``).
A search of ``src/`` for any FDR or multiple-comparison symbol (q-value,
Benjamini-Hochberg, statsmodels' correction helper) finds nothing. That is
the accurate state of the package, not an oversight to paper over. The
wording here deliberately avoids the literal identifiers so that such a
search stays a reliable audit of the code rather than of this comment.

Decisions enforced
------------------
- D-7 (top-150 TF roles file)
- §3.1 (revised 2026-05-08) motif-database hierarchy:
  zebrafish -> CisBP default; human/mouse -> JASPAR2024 default;
  HOCOMOCO v12 secondary; Vierstra v2 additional option.
- §3.2 negative-motif-evidence caveat
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from agenticcre.data import paths

# One statement of the ambiguous-base rule for both scan paths. It lives in
# jaspar_tools because that module owns the path where a hit is dropped;
# importing it here keeps the two payloads from drifting apart. jaspar_tools
# imports nothing from this module, so this is not circular.
from agenticcre.sdk.tools.jaspar_tools import AMBIGUOUS_BASE_POLICY


# ---------------------------------------------------------------------------
# Caveat strings (single source of truth — referenced from tool schema +
# docstrings + tests). §3.2 of docs/reference/human-curation-review.md is binding here.
# ---------------------------------------------------------------------------

COVERAGE_CAVEAT = (
    "Absence of a motif hit at this threshold/database does NOT mean the "
    "TF cannot bind. PWMs are imperfect summaries of in-vitro selection "
    "data; TF binding depends on chromatin context, cooperative "
    "interactions, and PTMs no scan captures. Database coverage gaps "
    "compound the risk: JASPAR2024 lacks explicit zebrafish motifs for "
    "OTX/EN/GBX/LMX/DMBX/IRX families (covered by CisBP via "
    "CellOracle), and HOCOMOCO v12 / Vierstra v2 are derived from "
    "human ChIP-seq with imperfect ortholog mapping for non-mammals. "
    "If a TF you care about isn't in this DB, re-scan with a different "
    "motif_db. (See docs/reference/human-curation-review.md §3 for the "
    "full caveat.)"
)

#: Statistical caveat attached to every ``fimo_scan`` response. Both
#: limitations named here are real and unfixed: the null model assumes a
#: uniform base composition, and no multiple-testing correction is applied
#: to the reported p-values. A caller that treats ``p_value`` as an
#: FDR-corrected q-value will over-call motifs, and one that compares hit
#: counts between sequences of different GC content will see a difference
#: that the background model alone can produce.
STATISTICS_CAVEAT = (
    "P-VALUES ARE RAW AND UNCORRECTED. No multiple-testing correction "
    "(Bonferroni, Benjamini-Hochberg, or any other) is applied anywhere in "
    "this tool: metadata.multiple_testing_correction is always 'none'. One "
    "scan tests metadata.n_tests hypotheses, one per (motif, start window, "
    "strand), summed over the scanned motifs using each motif's own length; "
    "metadata.n_tests_basis states the computation. Divide your threshold "
    "by n_tests yourself if you need a family-wise bound. When n_tests is "
    "null the count could not be computed and no family-wise bound can be "
    "derived from this payload; n_tests_basis says why. "
    "The null model also assumes a UNIFORM 0.25-per-base background, "
    "not the base composition of the organism or of the scanned sequence. "
    "Uniform-background log-odds over-score GC-rich windows, so hit counts "
    "rise with the GC content of the input and are NOT comparable between "
    "sequences of different GC content. The p-value resolution is bounded "
    "below by 4**-L for a motif of length L; it is never zero."
)

#: Evidence status of every ``classify_tfs`` role annotation. Schema v1 of
#: ``tf_roles.yaml`` carried a ``citations`` list of PMIDs on all 150
#: entries. The field was removed rather than re-curated. The role
#: annotations are kept, and this string is what the tool says about them.
#:
#: The caveat quotes two measured quantities, both produced by
#: ``scripts/maintenance/verify_tf_roles_citations.py`` against the schema-v1
#: file (``git show release/v1-public:src/agenticcre/data/tf_roles.yaml``).
#: Run of 2026-09-17: 150 entries, 160 citation instances, 94 unique PMIDs;
#: 2 unique PMIDs return no PubMed record (11906410, 14595371, covering 5
#: instances); 145 of the 160 instances cite a record that never names the
#: citing gene. "Names the gene" is the script's stated rule: the gene
#: symbol, or an alias NCBI Gene lists for that symbol in that organism,
#: occurs as a whole token in the record's title, abstract, author keywords
#: or MeSH descriptors. That rule is a proxy, not a verdict on whether a
#: paper supports an annotation, so the caveat quotes the rule with the
#: number. The 160 instances split 145 naming no gene, 10 producing a token
#: match, and 5 sitting on the two PMIDs with no record. 3 of those 10
#: matches rest on a token that does not identify the citing gene: "not"
#: for mouse Noto, matched inside a Drosophila Bicoid paper, and "p53" for
#: human TP53 and for mouse Trp53, both matched in PMID 1614537, which is
#: an MDM2 paper. The token rule is therefore generous: it counts matches a
#: reader would reject, so the 145 is a floor on the number of citations
#: that do not support their annotation, not a ceiling. The script prints
#: all 10 matches so a reader can judge each one.
ROLE_EVIDENCE_CAVEAT = (
    "UNCITED CURATED ASSERTION. The class and celltypes values come from "
    "tf_roles.yaml, a hand-curated prior with NO per-entry literature "
    "citation. Schema v1 of that file carried 160 PMID citations over 94 "
    "unique PMIDs. Resolving all 94 against PubMed found 2 PMIDs with no "
    "PubMed record, and for 145 of the 160 citations the cited record never "
    "names the citing gene (its symbol or an NCBI Gene alias, in the title, "
    "abstract, keywords or MeSH terms), so the whole citation field was "
    "removed in schema v2. Reproduce with "
    "scripts/maintenance/verify_tf_roles_citations.py. This tool therefore "
    "returns no citations and cannot supply one. Do not present a "
    "classification from this tool as literature-supported; cite a paper "
    "you have read."
)

#: Per-classification form of ``ROLE_EVIDENCE_CAVEAT``. The full string is
#: 728 characters. Repeating it on every classification AND again in
#: metadata put 4368 of the 6448 characters of a 5-TF payload in the caveat;
#: stating it once brings that payload to 3803 characters. Measured with
#: json.dumps on classify_tfs(["gata1a", "pax2a", "myod1", "sox2",
#: "FAKE_TF_XYZ123"], organism="zebrafish").
#: A consumer may read one classification out of the list, so
#: the item keeps the claim it must not lose — that the annotation carries
#: no citation — and points at the one full copy for the rest. The
#: disclosure is not reduced, only stated once.
ROLE_EVIDENCE_CAVEAT_SHORT = (
    "UNCITED CURATED ASSERTION. No literature citation exists for this "
    "classification and this tool cannot supply one. Do not present it as "
    "literature-supported. Full disclosure: metadata.evidence_caveat."
)

#: Field names that would present a literature claim. The YAML loader drops
#: any of these so no unsourced citation can reach a caller, even if a
#: future edit re-adds one to tf_roles.yaml. See ROLE_EVIDENCE_CAVEAT.
CITATION_FIELD_NAMES = frozenset(
    {
        "citation",
        "citations",
        "doi",
        "dois",
        "pmid",
        "pmids",
        "pubmed",
        "reference",
        "references",
        "refs",
    }
)

#: The ``motif_db`` label that claims a real JASPAR 2024 scan. Blocker B1b:
#: ``_scan_via_jaspar`` used to stamp this string on every result including
#: ``jaspar_scan``'s consensus-regex fallback. It now assigns this label at
#: exactly one place, downstream of the ``database_is_real`` and
#: ``p_values_available`` gates, so a fallback can never wear it. Grep for
#: the constant, not the string, to audit where the claim is made.
JASPAR_2024_DB_LABEL = "jaspar_2024"

#: Set of valid motif_db identifiers (kept centralized so signature
#: validation, defaults, and tests all reference the same source).
SUPPORTED_MOTIF_DBS = ("cisbp", JASPAR_2024_DB_LABEL, "hocomoco_v12", "vierstra_v2")

#: ``motif_db`` label for a refusal that read no database at all. Used when
#: ``jaspar_scan`` returns an error: the motif matrices failed to load, or
#: the scan raised, so nothing was read and no database name is earned.
#: Naming the requested release here would repeat the mislabelling this
#: work order removed, on the one branch that still had it.
NO_DATABASE_READ_LABEL = "none_no_database_read"

#: Per-organism default motif_db (revised §3.1, 2026-05-08).
#: Zebrafish -> CisBP (5,298 PWMs with native zebrafish coverage incl. MHB
#: drivers). Human/mouse -> JASPAR2024 (community standard, broad coverage).
DEFAULT_MOTIF_DB_BY_ORGANISM: Dict[str, str] = {
    "zebrafish": "cisbp",
    "human": "jaspar_2024",
    "mouse": "jaspar_2024",
}

#: Organisms each motif_db currently supports. CisBP via CellOracle ships
#: only the zebrafish PFM for now; expansion (human/mouse CisBP files)
#: needs separate filepath wiring.
MOTIF_DB_ORGANISM_SUPPORT: Dict[str, set[str]] = {
    "cisbp": {"zebrafish"},  # zebrafish-only initially per CellOracle data on disk
    "jaspar_2024": {"zebrafish", "human", "mouse"},
    "hocomoco_v12": {"zebrafish", "human", "mouse"},
    "vierstra_v2": {"zebrafish", "human", "mouse"},
}

#: Env vars that point at PWM / motif data directories. None of these are
#: shipped with the repo — the tool errors helpfully when they are unset.
#: For CisBP, the env var should point at the CellOracle motif_data
#: directory containing CisBP_ver2_<species>.pfm + .motif2factors.txt.
PWM_ENV_VARS: Dict[str, str] = {
    "cisbp": "AGENTICCRE_CISBP_PWM_DIR",
    "hocomoco_v12": "AGENTICCRE_HOCOMOCO_V12_PWM_DIR",
    "vierstra_v2": "AGENTICCRE_VIERSTRA_V2_PWM_DIR",
}

#: Fallback directories resolved via env / configs/paths.yaml. Env vars still
#: take precedence; this only prevents zebrafish CisBP from degrading to
#: JASPAR/basic mode when a CellOracle motif_data directory is configured.
DEFAULT_PWM_DIRS: Dict[str, Tuple[str, ...]] = {
    "cisbp": (lambda _d: (_d,) if _d else ())(paths.resolve("cisbp_pwm_dir")),
}

#: Public install URLs for each database (cited in the missing-data error).
DB_INSTALL_URLS: Dict[str, str] = {
    "cisbp": (
        "CellOracle ships CisBP_ver2_<species>.pfm + .motif2factors.txt; "
        "see https://morris-lab.github.io/CellOracle.documentation/."
    ),
    "hocomoco_v12": (
        "https://hocomoco12.autosome.org/downloads/HOCOMOCOv12_H_full_meme.txt"
    ),
    "vierstra_v2": (
        "https://resources.altius.org/~jvierstra/projects/motif-clustering-v2.0beta/"
    ),
}

#: CisBP species code mapping (matches CellOracle's filename convention).
CISBP_SPECIES_FILE: Dict[str, str] = {
    "zebrafish": "Danio_rerio",
    "human": "Homo_sapiens",      # not yet on disk; reserved for future expansion
    "mouse": "Mus_musculus",      # not yet on disk; reserved for future expansion
}


# ---------------------------------------------------------------------------
# Sequence helpers
# ---------------------------------------------------------------------------

_BASE_TO_INDEX = {"A": 0, "C": 1, "G": 2, "T": 3}
_COMPLEMENT = str.maketrans("ACGTNacgtn", "TGCANtgcan")


def _validate_sequence(sequence: str) -> str:
    """Uppercase + validate a DNA sequence; raises ValueError on invalid bases."""
    if not isinstance(sequence, str):
        raise ValueError("sequence must be a string")
    seq = sequence.upper()
    invalid = set(seq) - set("ACGTN")
    if invalid:
        raise ValueError(
            f"Invalid characters in sequence: {sorted(invalid)} "
            "(allowed: A, C, G, T, N)"
        )
    return seq


def _reverse_complement(sequence: str) -> str:
    return sequence.translate(_COMPLEMENT)[::-1]


# ---------------------------------------------------------------------------
# fimo_scan — main entry point
# ---------------------------------------------------------------------------

def fimo_scan(
    sequence: str,
    motif_db: Optional[str] = None,
    p_threshold: float = 1e-4,
    organism: str = "zebrafish",
    tf_filter: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Scan a DNA sequence against a motif database with **organism-aware
    default** (revised §3.1, 2026-05-08).

    STATISTICAL LIMITATIONS — both real, both unfixed, both returned in the
    payload so a caller cannot miss them:

    1. **No multiple-testing correction.** Every ``p_value`` is RAW.
       Nothing in this package applies Bonferroni, Benjamini-Hochberg, or
       any FDR procedure. A search of ``src/`` for any q-value or
       multiple-comparison symbol finds none, and that is the accurate
       state of the code. One call tests ``metadata.n_tests`` hypotheses,
       one per (motif, start window, strand) summed over the scanned
       motifs using each motif's own length, reported so you can correct
       the threshold yourself. ``metadata.n_tests_basis`` states the
       computation, and ``metadata.n_tests`` is ``None`` when the count
       could not be derived.
       ``metadata.multiple_testing_correction`` is always ``"none"``.
       Do not read ``p_value`` as a q-value.
    2. **Uniform background.** The PWM log-odds are taken against a
       hardcoded 0.25-per-base background, not the base composition of the
       organism or of the scanned sequence. Uniform-background log-odds
       over-score GC-rich windows, so the hit rate rises with the GC
       content of the input and hit counts are NOT comparable between
       sequences of different GC content. Reported as
       ``metadata.background_model``.

    The p-value is also bounded below by ``4 ** -L`` for a motif of length
    L (``metadata.p_value_floor``), which is the smallest value a uniform
    i.i.d. null can support. It is never zero.

    Wiring a real FIMO binary or a genomic background is out of scope
    here; the point of these fields is that the limitation travels with
    the number.

    Args:
        sequence: DNA sequence (A/C/G/T/N). Length ≥ 1.
        motif_db: One of ``"cisbp"``, ``"jaspar_2024"``,
            ``"hocomoco_v12"``, ``"vierstra_v2"``. If ``None`` (default),
            picks per ``DEFAULT_MOTIF_DB_BY_ORGANISM``: zebrafish ->
            ``"cisbp"``; human / mouse -> ``"jaspar_2024"``.
        p_threshold: PWM p-value threshold for reporting matches.
        organism: ``"zebrafish"`` (default), ``"human"``, ``"mouse"`` --
            drives the organism-aware default and (where the DB supports
            it) per-organism PWM filtering. CisBP currently ships only
            zebrafish PFMs in CellOracle's data tree; requesting
            ``motif_db="cisbp"`` for human / mouse raises
            ``ValueError``.
        tf_filter: Optional list of TF names; only matches with these TF
            names are returned (case-insensitive). If ``None``, all PWMs
            in the DB are scanned.

    Returns:
        Dict with two top-level keys::

            {
              "matches": [
                {
                  "motif_id":         str,    # database-specific PWM ID (e.g. "CisBP.M00056_2.00")
                  "tf_name":          str,    # canonical gene symbol
                  "position":         int,    # 0-based start
                  "strand":           "+"|"-",
                  "score":            float,  # PWM log-odds, uniform background
                  "p_value":          float,  # RAW, uncorrected, >= 4**-L
                  "matched_sequence": str,
                },
                ...
              ],
              "metadata": {
                # The resolved DB name (after default lookup). On a
                # refusal this names whatever produced the response
                # instead — NO_DATABASE_READ_LABEL when nothing was read —
                # and motif_db_is_real is False.
                "motif_db":           str,
                "motif_db_default":   bool,   # True if motif_db was None and we picked
                "motif_db_is_real":   bool,   # False => this is not a database scan
                "p_threshold":        float,
                "organism":           str,
                "n_motifs_scanned":   int,
                "n_matches":          int,
                "sequence_length":    int,
                "coverage_caveat":    str,    # §3.2 negative-evidence wording
                # --- statistical provenance (blocker B1c) ---
                "multiple_testing_correction": "none",  # always
                # One hypothesis per (motif, start window, strand), summed
                # over the scanned motifs using each one's own length.
                # None when a motif length was not available; the basis
                # string then says why.
                "n_tests":            Optional[int],
                "n_tests_basis":      str,
                "background_model":   str,    # names the uniform assumption
                "p_value_basis":      str,
                "p_value_floor":      float,  # 4**-L of the longest PWM
                "statistics_caveat":  str,    # STATISTICS_CAVEAT
                # --- ambiguous bases: present on EVERY path, refusals
                # included ---
                "ambiguous_base_policy": str,  # AMBIGUOUS_BASE_POLICY
                "n_ambiguous_bases":  int,    # count of N in the input
                # int, or None on a refusal whose scan never completed,
                # which measured no drop.
                "n_hits_dropped_ambiguous_base": Optional[int],
              }
            }

    Ambiguous bases:
        No match is ever returned over a window containing an N, on
        either scan path. All three ambiguous-base keys are present in
        ``metadata`` on every path, a refusal included.
        ``metadata.ambiguous_base_policy`` states the rule and
        ``metadata.n_ambiguous_bases`` says how much of the input it
        applied to; both are always populated.
        ``metadata.n_hits_dropped_ambiguous_base`` is an int when a scan
        ran and ``None`` on a refusal that never completed one. An absent
        hit over an N is not negative evidence: nothing was tested there,
        and ``metadata.n_tests`` excludes those windows on both paths.

    Raises:
        ValueError: invalid sequence, unsupported ``motif_db``,
            organism / motif_db combination not supported (e.g.
            ``motif_db="cisbp"`` for ``organism="human"``), or no readable
            MEME motifs in a HOCOMOCO / Vierstra directory.
        FileNotFoundError: PWM data directory env var is unset or invalid,
            or a HOCOMOCO / Vierstra directory contains no ``.meme`` files.
    """
    seq = _validate_sequence(sequence)

    # Resolve organism-aware default if motif_db is None.
    motif_db_was_default = False
    if motif_db is None:
        if organism not in DEFAULT_MOTIF_DB_BY_ORGANISM:
            raise ValueError(
                f"No default motif_db for organism={organism!r}. "
                f"Supported: {sorted(DEFAULT_MOTIF_DB_BY_ORGANISM)}."
            )
        motif_db = DEFAULT_MOTIF_DB_BY_ORGANISM[organism]
        motif_db_was_default = True

    if motif_db not in SUPPORTED_MOTIF_DBS:
        raise ValueError(
            f"Unsupported motif_db {motif_db!r}; expected one of "
            f"{list(SUPPORTED_MOTIF_DBS)}."
        )

    # Reject (motif_db, organism) combinations the database doesn't cover.
    supported_organisms = MOTIF_DB_ORGANISM_SUPPORT.get(motif_db, set())
    if organism not in supported_organisms:
        raise ValueError(
            f"motif_db={motif_db!r} does not currently support "
            f"organism={organism!r}. Supported organisms for this DB: "
            f"{sorted(supported_organisms)}. "
            f"For {organism}, the recommended default is "
            f"{DEFAULT_MOTIF_DB_BY_ORGANISM.get(organism, '<see DEFAULT_MOTIF_DB_BY_ORGANISM>')!r}."
        )

    # JASPAR path -- delegate to the existing jaspar_tools to avoid
    # duplicating PWM loading code. We renormalize the return shape to
    # match the fimo_scan contract.
    if motif_db == "jaspar_2024":
        result = _scan_via_jaspar(seq, p_threshold, organism, tf_filter)
        result["metadata"]["motif_db_default"] = motif_db_was_default
        return result

    # CisBP path -- combined .pfm + .motif2factors.txt loader.
    if motif_db == "cisbp":
        pwm_dir = _resolve_pwm_dir("cisbp")
        motifs = _load_cisbp_directory(pwm_dir, organism=organism)
    else:
        # HOCOMOCO / Vierstra path -- one MEME file per motif.
        pwm_dir = _resolve_pwm_dir(motif_db)
        motifs = _load_pwm_directory(pwm_dir, organism=organism)

    if tf_filter is not None:
        wanted = {t.upper() for t in tf_filter}
        motifs = [m for m in motifs if m["tf_name"].upper() in wanted]

    matches = _scan_with_pwms(seq, motifs, p_threshold)

    # Hypotheses actually tested: one per (motif, start position, strand).
    # A caller needing a family-wise bound divides p_threshold by this; the
    # tool does not do it, and says so in multiple_testing_correction.
    #
    # `_scan_with_pwms` skips a window containing an N, so such a window is
    # not a test and must not be counted as one. `n_prefix` is the prefix
    # sum of the N indicator, so the count of N in the window starting at s
    # is n_prefix[s + L] - n_prefix[s], and a window is tested when that is
    # zero.
    # The count is the same on the reverse-complement strand, whose N
    # positions are the mirror image, hence the factor 2.
    n_prefix = np.concatenate(
        ([0], np.cumsum(np.fromiter((b == "N" for b in seq), dtype=np.int64,
                                    count=len(seq))))
    )
    n_tests = 0
    longest_pwm = 0
    for m in motifs:
        L = int(m["pwm"].shape[0])
        if L == 0 or L > len(seq):
            continue
        longest_pwm = max(longest_pwm, L)
        n_in_window = n_prefix[L:] - n_prefix[:-L]
        n_tests += int(np.count_nonzero(n_in_window == 0)) * 2

    return {
        "matches": matches,
        "metadata": {
            "motif_db": motif_db,
            "motif_db_default": motif_db_was_default,
            "motif_db_is_real": True,
            "p_threshold": p_threshold,
            "organism": organism,
            "n_motifs_scanned": len(motifs),
            "n_matches": len(matches),
            "sequence_length": len(seq),
            "coverage_caveat": COVERAGE_CAVEAT,
            # --- statistical provenance (blocker B1c) ---
            "multiple_testing_correction": "none",
            "n_tests": n_tests,
            "n_tests_basis": (
                "sum over scanned motifs of the start windows that contain "
                "no N, times 2 for the two strands. A motif of length L is "
                "scored at start positions 0 .. len(sequence)-L, which is "
                "len(sequence)-L+1 windows per strand. Motif lengths come "
                "from the loaded PWMs, so a short motif and a long one "
                "contribute different counts."
            ),
            "background_model": (
                "uniform (0.25 per base) — NOT the base composition of the "
                "organism or of the scanned sequence; the hit rate rises "
                "with the GC content of the input"
            ),
            "p_value_basis": (
                "exact discrete PWM score null under a uniform i.i.d. "
                f"background, binned at {PWM_PVALUE_BIN_WIDTH} log2 units "
                "per position; conservative (an upper bound on the true "
                "p-value)"
            ),
            "p_value_floor": _pvalue_floor(longest_pwm),
            "statistics_caveat": STATISTICS_CAVEAT,
            # Ambiguous-base handling. This path skips an N-containing
            # window before scoring it, so no hit is produced and none is
            # dropped; n_tests above already excludes those windows.
            "ambiguous_base_policy": AMBIGUOUS_BASE_POLICY,
            "n_ambiguous_bases": seq.count("N"),
            "n_hits_dropped_ambiguous_base": 0,
        },
    }


# ---------------------------------------------------------------------------
# JASPAR delegation path
# ---------------------------------------------------------------------------

def _scan_via_jaspar(
    sequence: str,
    p_threshold: float,
    organism: str,
    tf_filter: Optional[List[str]],
) -> Dict[str, Any]:
    """
    Thin adapter that reuses ``jaspar_tools.jaspar_scan``.

    Blocker B1b: this adapter used to stamp ``motif_db="jaspar_2024"`` on
    whatever came back, including ``jaspar_scan``'s consensus-regex
    fallback, which at the time fired for every call and carried a
    hardcoded ``pvalue = 0.0001``. It now REFUSES a result that is not a
    real database scan instead of relabelling it: a fallback reaches the
    caller as an empty match list plus an explicit error, never as a
    2024-database result.
    """
    from agenticcre.sdk.tools.jaspar_tools import jaspar_scan as _jaspar_scan

    def _refuse(
        error: str, db_label: str, raw_result: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Return an empty, explicitly-failed result.

        ``db_label`` names what produced the response, never a database
        this call did not read. Pass ``NO_DATABASE_READ_LABEL`` when
        nothing was read at all. ``motif_db_is_real`` is False here in
        every case, by construction rather than by comparison: a refusal
        returns no matches, so there is no database result to claim, and
        the old ``db_label == JASPAR_2024_DB_LABEL`` test let the
        argument decide the claim. ``tests/unit/test_jaspar_real_api.py``
        parses this function's call sites and rejects any that passes
        ``JASPAR_2024_DB_LABEL``.

        The refusal carries the same ambiguous-base keys as a successful
        scan, because the docstring promises them unconditionally and a
        caller on this path needs the limitation as much as one on the
        happy path. ``n_ambiguous_bases`` is read off the input, so it is
        always an int. ``n_hits_dropped_ambiguous_base`` comes from
        ``raw_result`` when the underlying scan reported one and is
        ``None`` otherwise: a scan that never completed measured no drop,
        and 0 would assert that no N-window hit existed.
        """
        dropped = None
        if raw_result is not None and "n_hits_dropped_ambiguous_base" in raw_result:
            dropped = int(raw_result["n_hits_dropped_ambiguous_base"])
        return {
            "matches": [],
            "metadata": {
                "motif_db": db_label,
                "motif_db_is_real": False,
                "p_threshold": p_threshold,
                "organism": organism,
                "n_motifs_scanned": 0,
                "n_matches": 0,
                "sequence_length": len(sequence),
                "coverage_caveat": COVERAGE_CAVEAT,
                "statistics_caveat": STATISTICS_CAVEAT,
                "multiple_testing_correction": "none",
                "n_tests": 0,
                "n_tests_basis": (
                    "no window was scored: this response is a refusal, not "
                    "a scan"
                ),
                "background_model": "uniform (0.25 per base)",
                "p_value_basis": "no p-values returned",
                "p_value_floor": None,
                "ambiguous_base_policy": AMBIGUOUS_BASE_POLICY,
                "n_ambiguous_bases": sequence.count("N"),
                "n_hits_dropped_ambiguous_base": dropped,
                "error": error,
            },
        }

    raw = _jaspar_scan(
        sequence=sequence,
        database="JASPAR2024_CORE_vertebrates",
        pval_threshold=p_threshold,
        top_n=10000,  # large; we filter by tf_filter ourselves
        return_positions=True,
    )

    if "error" in raw:
        # jaspar_scan errored: the sequence was rejected, the matrices
        # failed to load, or the scan itself raised. No database was read
        # to completion in any of those cases, so the refusal must not
        # carry a database name. The requested release is named inside
        # `error` instead, where it reads as a request, not a result.
        return _refuse(raw["error"], NO_DATABASE_READ_LABEL)

    # Refuse to present a non-database result as a database scan. A
    # missing flag is treated as not-real: an older or patched
    # jaspar_scan that does not declare provenance gets no benefit of the
    # doubt here.
    if not raw.get("database_is_real", False):
        return _refuse(
            "jaspar_scan did not return a real motif-database result "
            f"(database={raw.get('database')!r}, "
            f"database_is_real={raw.get('database_is_real')!r}). "
            "fimo_scan refuses to relabel a fallback as a real database. "
            + str(raw.get("warning", "")),
            str(raw.get("database", "unknown")),
            raw,
        )
    if not raw.get("p_values_available", False):
        return _refuse(
            "jaspar_scan returned no p-values "
            f"(p_values_available={raw.get('p_values_available')!r}), so "
            "fimo_scan cannot populate the p_value field it documents.",
            str(raw.get("database", "unknown")),
            raw,
        )

    wanted = {t.upper() for t in (tf_filter or [])}
    matches: List[Dict[str, Any]] = []
    for hit in raw.get("motifs", []):
        tf = hit.get("tf_name", "")
        if wanted and tf.upper() not in wanted:
            continue
        matches.append(
            {
                "motif_id": f"JASPAR2024.{hit.get('motif_id', '')}",
                "tf_name": tf,
                "position": int(hit.get("start", 0)),
                "strand": hit.get("strand", "+"),
                "score": float(hit.get("score", 0.0)),
                "p_value": float(hit.get("pvalue")),
                "matched_sequence": hit.get("matched_seq", ""),
            }
        )

    n_motifs_scanned = int(raw.get("n_motifs_in_db", 0) or len(matches))
    # jaspar_scan counts the hypotheses from each matrix's own length. This
    # used to be n_motifs_scanned * len(sequence) * 2, which charges every
    # matrix the whole sequence length: a motif of length L is scored over
    # start windows, not bases, and JASPAR matrix lengths vary (5 to 33 bp
    # over the 879 matrices of JASPAR2024 CORE vertebrates, measured), so
    # one len(sequence) factor was wrong for every motif.
    # The caveat tells a caller to divide p_threshold by this count, so a
    # wrong count yields a wrong correction. None when jaspar_scan could
    # not compute it; n_tests_basis then says why.
    n_tests = raw.get("n_tests")
    n_tests_basis = raw.get(
        "n_tests_basis",
        "not computed: jaspar_scan did not report a hypothesis count",
    )
    return {
        "matches": matches,
        "metadata": {
            # Reached only past the database_is_real + p_values_available
            # gates above. This is the ONLY assignment of the real-database
            # label in this function.
            "motif_db": JASPAR_2024_DB_LABEL,
            "motif_db_is_real": True,
            "jaspar_release": raw.get("database"),
            "p_threshold": p_threshold,
            "organism": organism,
            "n_motifs_scanned": n_motifs_scanned,
            "n_matches": len(matches),
            "sequence_length": len(sequence),
            "coverage_caveat": COVERAGE_CAVEAT,
            "statistics_caveat": STATISTICS_CAVEAT,
            "multiple_testing_correction": "none",
            # Hypotheses this scan could report a hit for: one per (motif,
            # start window, strand). Divide p_threshold by this for a
            # family-wise bound; the tool does not do it for you.
            "n_tests": n_tests,
            "n_tests_basis": n_tests_basis,
            "background_model": (
                "uniform (FIMO default, 0.25 per base) — NOT the base "
                "composition of the organism or of the scanned sequence"
            ),
            "p_value_basis": "grelu_fimo_uniform_background",
            # gReLU's FIMO does its own score binning, and this module has
            # not derived its resolution limit, so there is no single
            # floor to report for the whole scan. What IS enforced:
            # jaspar_scan clamps any p-value that underflowed to 0.0 up to
            # 4**-L for that hit's own length, and counts the clamps here.
            "p_value_floor": None,
            "n_p_values_floored": int(raw.get("n_p_values_floored", 0)),
            # Ambiguous-base handling. jaspar_scan drops any hit whose
            # window contains an N, so this path and the PWM path in
            # fimo_scan return the same thing for N-containing input: no
            # hit.
            "ambiguous_base_policy": AMBIGUOUS_BASE_POLICY,
            "n_ambiguous_bases": sequence.count("N"),
            "n_hits_dropped_ambiguous_base": int(
                raw.get("n_hits_dropped_ambiguous_base", 0)
            ),
        },
    }


# ---------------------------------------------------------------------------
# HOCOMOCO / Vierstra path: env-var resolution + PWM scanning
# ---------------------------------------------------------------------------

def _resolve_pwm_dir(motif_db: str) -> Path:
    """Return the configured PWM directory for ``motif_db`` or raise."""
    env_var = PWM_ENV_VARS[motif_db]
    raw = os.environ.get(env_var, "").strip()
    checked: List[str] = []
    if raw:
        path = Path(raw)
        checked.append(f"{env_var}={raw}")
        if path.is_dir():
            return path
        raise FileNotFoundError(
            f"{env_var}={raw!r} but that path is not a directory."
        )

    for default in DEFAULT_PWM_DIRS.get(motif_db, ()):  # lab-local fallback
        path = Path(default)
        checked.append(str(path))
        if path.is_dir():
            return path

    raise FileNotFoundError(
        f"Motif database {motif_db!r} requires PWM data, but the "
        f"environment variable {env_var} is unset and no lab-local fallback "
        f"directory was found. Checked: {checked or '<none>'}.\n"
        f"  1. Download the database from: "
        f"{DB_INSTALL_URLS.get(motif_db, '<see HOCOMOCO/Vierstra docs>')}\n"
        f"  2. Extract PWMs as one MEME-format file per TF "
        f"(<tf_name>.meme) in a directory.\n"
        f"  3. Export {env_var}=<that directory>.\n"
        f"  Alternatively, retry with motif_db='jaspar_2024' (covers "
        f"most vertebrate TFs but lacks zebrafish OTX/EN/GBX/LMX/DMBX/"
        f"IRX -- see coverage_caveat in the response metadata)."
    )


def _load_pwm_directory(
    pwm_dir: Path, organism: str
) -> List[Dict[str, Any]]:
    """
    Load all PWMs from ``pwm_dir``.

    Expected layout: one MEME-format ``.meme`` file per motif; the
    filename stem is the motif ID, and the first ``MOTIF`` header line
    contains the canonical TF name. Lines starting with ``# organism:``
    in the meme header (if present) are used to filter by organism.

    Returns a list of dicts ``{motif_id, tf_name, pwm}`` where ``pwm``
    is an ``np.ndarray`` of shape ``(L, 4)`` (probability per ACGT,
    rows sum to ~1). An empty list means readable motifs existed but none
    matched the organism filter. Missing files or an entirely unreadable
    database raise instead of being reported as a scan with no hits.
    """
    # Unlike glob, iterdir propagates directory read errors.
    meme_paths = sorted(path for path in pwm_dir.iterdir() if path.suffix == ".meme")
    if not meme_paths:
        raise FileNotFoundError(
            f"No .meme files found in PWM data directory {pwm_dir}. "
            "Expected one MEME-format .meme file per motif."
        )

    motifs: List[Dict[str, Any]] = []
    n_parsed = 0
    first_failure = ""
    for meme_path in meme_paths:
        try:
            parsed = _parse_meme_file(meme_path)
        except (OSError, ValueError) as exc:
            if not first_failure:
                first_failure = f"{meme_path.name}: {type(exc).__name__}: {exc}"
            continue  # A bad file need not prevent scanning other readable motifs.
        n_parsed += 1
        # Optional per-organism filter. Count successful loads before it:
        # no matching organism is different from a database load failure.
        if parsed.get("organism") and parsed["organism"] != organism:
            continue
        motifs.append(parsed)

    if n_parsed == 0:
        raise ValueError(
            f"No readable MEME motifs found in PWM data directory {pwm_dir}: "
            f"all {len(meme_paths)} .meme files failed to load. "
            f"First failure: {first_failure}. "
            "Check file permissions and MEME-format PWM data."
        )
    return motifs


def _load_cisbp_directory(
    pwm_dir: Path, organism: str
) -> List[Dict[str, Any]]:
    """
    Load CisBP PFMs (CellOracle's ``CisBP_ver2_<species>.pfm`` +
    ``.motif2factors.txt``) for ``organism`` and expand to one entry per
    (motif × factor) so ``tf_filter`` works correctly.

    Expected layout (matches CellOracle's ``motif_data/`` directory)::

        <pwm_dir>/
          CisBP_ver2_Danio_rerio.pfm
          CisBP_ver2_Danio_rerio.motif2factors.txt

    The ``.pfm`` file uses simple FASTA-like blocks::

        >MOTIF_ID
        a c g t       # one row per position; 4 floats summing to ~1
        a c g t
        ...

    The ``.motif2factors.txt`` is tab-separated with header
    ``Motif\\tFactor\\tEvidence\\tCurated`` and maps each motif to one or
    more TFs (paralogs / heterodimer partners typically share a motif).

    Returns a list of dicts ``{motif_id, tf_name, organism, pwm}`` —
    one entry per (motif, TF) pair; the ``pwm`` arrays are shared
    references but each entry has the canonical TF name in ``tf_name``.
    Empty list if the species file is missing or has no parseable
    motifs.
    """
    species_token = CISBP_SPECIES_FILE.get(organism)
    if not species_token:
        return []  # no CisBP file for this organism

    pfm_path = pwm_dir / f"CisBP_ver2_{species_token}.pfm"
    m2f_path = pwm_dir / f"CisBP_ver2_{species_token}.motif2factors.txt"

    if not pfm_path.exists():
        raise FileNotFoundError(
            f"CisBP PFM file not found at {pfm_path}. CellOracle's "
            f"motif_data directory should contain "
            f"CisBP_ver2_{species_token}.pfm. Verify "
            f"{PWM_ENV_VARS['cisbp']} points at the correct directory."
        )

    motif_to_pwm = _parse_cisbp_pfm_file(pfm_path)
    motif_to_factors = _parse_cisbp_motif2factors(m2f_path) if m2f_path.exists() else {}

    motifs: List[Dict[str, Any]] = []
    for motif_id, pwm in motif_to_pwm.items():
        factors = motif_to_factors.get(motif_id, [motif_id])  # fallback: motif_id as tf_name
        for tf_name in factors:
            motifs.append({
                "motif_id": f"CisBP.{motif_id}",
                "tf_name": tf_name,
                "organism": organism,
                "pwm": pwm,
            })
    return motifs


def _parse_cisbp_pfm_file(path: Path) -> Dict[str, np.ndarray]:
    """Parse a CisBP .pfm file (simple ``>MOTIF_ID`` + 4-col PFM rows).

    Returns ``{motif_id: pwm}`` where ``pwm`` is shape ``(L, 4)`` of
    probabilities summing to ~1 per row.
    """
    motifs: Dict[str, List[List[float]]] = {}
    current_id: Optional[str] = None
    for line in path.read_text().splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith(">"):
            current_id = s[1:].strip()
            motifs[current_id] = []
            continue
        if current_id is None:
            continue  # data before any header — ignore
        toks = s.split()
        if len(toks) < 4:
            continue
        try:
            row = [float(toks[i]) for i in range(4)]
        except ValueError:
            continue
        motifs[current_id].append(row)

    return {
        mid: np.array(rows, dtype=np.float64)
        for mid, rows in motifs.items()
        if rows  # drop empty motifs
    }


def _parse_cisbp_motif2factors(path: Path) -> Dict[str, List[str]]:
    """Parse a CisBP motif2factors.txt; returns ``{motif_id: [tf_names]}``."""
    mapping: Dict[str, List[str]] = {}
    text = path.read_text()
    for i, line in enumerate(text.splitlines()):
        if i == 0 and line.lower().startswith("motif"):
            continue  # header
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        motif_id = parts[0].strip()
        factor = parts[1].strip()
        if not motif_id or not factor:
            continue
        mapping.setdefault(motif_id, []).append(factor)
    return mapping


def _parse_meme_file(path: Path) -> Dict[str, Any]:
    """Minimal MEME parser: read MOTIF header + PWM matrix block."""
    text = path.read_text()
    motif_id = path.stem
    tf_name = path.stem
    organism: Optional[str] = None
    pwm_rows: List[List[float]] = []

    in_pwm = False
    for line in text.splitlines():
        s = line.strip()
        if s.lower().startswith("# organism:"):
            organism = s.split(":", 1)[1].strip().lower() or None
        elif s.startswith("MOTIF"):
            parts = s.split()
            if len(parts) >= 2:
                motif_id = parts[1]
            if len(parts) >= 3:
                tf_name = parts[2]
        elif s.lower().startswith("letter-probability matrix"):
            in_pwm = True
            continue
        elif in_pwm:
            if not s or s.startswith("URL") or s.startswith("MOTIF"):
                in_pwm = False
                continue
            tok = s.split()
            if len(tok) < 4:
                in_pwm = False
                continue
            try:
                row = [float(x) for x in tok[:4]]
            except ValueError:
                in_pwm = False
                continue
            pwm_rows.append(row)

    if not pwm_rows:
        raise ValueError(f"No PWM data found in {path}")

    pwm = np.array(pwm_rows, dtype=np.float64)
    return {
        "motif_id": motif_id,
        "tf_name": tf_name,
        "organism": organism,
        "pwm": pwm,
    }


#: Bin width, in log2-odds units, for the discrete PWM score null
#: distribution. Smaller means finer p-value resolution and a longer
#: convolution; the cost is paid once per motif, not once per window.
PWM_PVALUE_BIN_WIDTH = 0.01

#: Alphabet size of the uniform background. Also fixes the smallest
#: p-value any exact uniform null can produce for a length-L PWM:
#: ``PWM_ALPHABET_SIZE ** -L``.
PWM_ALPHABET_SIZE = 4


def _pwm_log_odds(pwm: np.ndarray, pseudocount: float = 1e-3) -> np.ndarray:
    """
    Convert a probability PWM to log2-odds against a UNIFORM background.

    The background is hardcoded at 0.25 per base. This is a real
    limitation, not a modelling nicety: a uniform background over-scores
    GC-rich windows relative to any genome with a GC content below 50%, so
    hit counts are not comparable between sequences of different GC
    content. It is stated in ``STATISTICS_CAVEAT`` and returned in
    ``fimo_scan``'s ``metadata.background_model``. Wiring a genomic
    background is deliberately out of scope here.
    """
    p = pwm + pseudocount
    p = p / p.sum(axis=1, keepdims=True)
    return np.log2(p / (1.0 / PWM_ALPHABET_SIZE))


def _pwm_score_null(
    log_odds: np.ndarray, bin_width: float = PWM_PVALUE_BIN_WIDTH
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Exact discrete null distribution of PWM scores under a uniform
    background. Computed once per motif.

    Returns ``(row_bins, sf)``:

    * ``row_bins`` — integer array, shape (L, 4). The discretized score of
      an L-mer whose base indices are ``b`` is
      ``row_bins[arange(L), b].sum()``, an integer in
      ``[0, len(sf) - 1]``.
    * ``sf`` — survival function: ``sf[k]`` is the probability that a
      uniformly random L-mer has discretized score >= k.

    Each row is floored to its bin and then shifted to start at zero, so
    the support of the convolution is exactly ``sum(row maxima) + 1`` and
    NO probability mass is discarded. That is the bug this replaces: the
    previous implementation sized the array as
    ``ceil((bin_max - bin_min) / bin_width) + 1`` from the summed float
    extrema, then shifted rows with ``np.roll`` and zeroed whatever rolled
    past the end. Each row's shift was ``int(round(v / bin_width))``, and
    rounding up cost bins the array did not have. Measured on a length-10
    PWM with 0.99 on the consensus base at ``bin_width = 0.05``: the
    per-row excess is 0.376 bins, the array holds 1569 bins, and the
    maximal 10-mer needs index 1571 — 3 bins past the end. Their mass was
    dropped, so the best possible 10-mer of a length-10 PWM scored
    ``p = 0.0`` exactly. Checked against brute-force enumeration of all
    ``4 ** L`` L-mers, the old code was anti-conservative on 21 of 21
    test windows (see ``tests/unit/test_pwm_pvalue.py``).

    Flooring each row makes the discretized score a lower bound on the
    real score, so the tail probability read off ``sf`` is an upper bound
    on the true p-value. The approximation is therefore conservative, and
    its resolution is ``bin_width`` per position.
    """
    L, n_letters = log_odds.shape
    if L == 0:
        return np.zeros((0, n_letters), dtype=np.int64), np.ones(1)

    row_bins = np.floor(log_odds / bin_width).astype(np.int64)
    row_bins = row_bins - row_bins.min(axis=1, keepdims=True)

    per_letter = 1.0 / n_letters
    pmf = np.ones(1)
    for row in row_bins:
        row_pmf = np.zeros(int(row.max()) + 1)
        for b in row:
            row_pmf[int(b)] += per_letter
        pmf = np.convolve(pmf, row_pmf)

    # sf[k] = P(score >= k)
    sf = np.cumsum(pmf[::-1])[::-1]
    return row_bins, sf


def _pvalue_floor(length: int) -> float:
    """
    Smallest p-value a length-``length`` PWM can justify under a uniform
    i.i.d. background: ``4 ** -length``.

    At least one L-mer — the observed one — scores >= the observed score,
    and each L-mer has probability ``4 ** -L``, so the true p-value is at
    least that. A returned p-value below this floor, zero included, is not
    a tighter estimate; it is a number the null model cannot support.
    """
    if length <= 0:
        return 1.0
    return float(PWM_ALPHABET_SIZE) ** (-int(length))


def _pwm_pvalue_from_null(
    row_bins: np.ndarray, sf: np.ndarray, window: np.ndarray
) -> float:
    """
    p-value of one window, read off the precomputed null (exact, given the
    binning) and clamped to ``[_pvalue_floor(L), 1.0]``.

    Cannot return 0: ``sf`` is a survival function whose last entry is the
    probability of the top bin, which is at least ``4 ** -L``, and the
    clamp enforces that bound regardless.
    """
    L = int(row_bins.shape[0])
    if L == 0 or sf.size == 0:
        return 1.0
    idx = int(row_bins[np.arange(L), window].sum())
    idx = min(max(idx, 0), sf.size - 1)
    p = float(sf[idx])
    return min(1.0, max(p, _pvalue_floor(L)))


def _scan_with_pwms(
    sequence: str, motifs: List[Dict[str, Any]], p_threshold: float
) -> List[Dict[str, Any]]:
    """
    Score every (motif, position, strand) and return matches at or below
    the p-value threshold.

    The p-value is the exact probability, under a uniform 0.25-per-base
    i.i.d. background, that a random L-mer's discretized score is at least
    the observed window's. Two properties matter to a caller:

    * It is never zero. It is clamped to ``_pvalue_floor(L) = 4 ** -L``,
      the smallest value the null model can support.
    * It is RAW. No multiple-testing correction is applied here or
      anywhere in this package, even though one call to this function
      tests ``len(motifs) x positions x 2`` hypotheses. ``fimo_scan``
      reports that count as ``metadata.n_tests`` and sets
      ``metadata.multiple_testing_correction`` to ``"none"``.
    """
    if not motifs:
        return []

    # Pre-encode sequence as int index per base (N maps to the sentinel index 4).
    seq_idx = np.array(
        [_BASE_TO_INDEX.get(b, 4) for b in sequence], dtype=np.int8
    )
    rc_idx = np.array(
        [_BASE_TO_INDEX.get(b, 4) for b in _reverse_complement(sequence)],
        dtype=np.int8,
    )

    matches: List[Dict[str, Any]] = []
    for motif in motifs:
        pwm: np.ndarray = motif["pwm"]
        L = pwm.shape[0]
        if L == 0 or L > len(sequence):
            continue
        log_odds = _pwm_log_odds(pwm)  # (L, 4)
        # The null depends only on the PWM, so build it once per motif
        # rather than once per window. The old code rebuilt the whole
        # distribution inside the position loop.
        row_bins, sf = _pwm_score_null(log_odds)
        positions = np.arange(L)

        for strand_label, idx_array in (("+", seq_idx), ("-", rc_idx)):
            for start in range(0, len(sequence) - L + 1):
                window = idx_array[start:start + L]
                if (window == 4).any():
                    continue  # skip windows containing N
                score = float(log_odds[positions, window].sum())
                p = _pwm_pvalue_from_null(row_bins, sf, window)
                if p > p_threshold:
                    continue
                if strand_label == "+":
                    pos = start
                    matched = sequence[start:start + L]
                else:
                    pos = len(sequence) - start - L
                    matched = sequence[pos:pos + L]
                matches.append(
                    {
                        "motif_id": motif["motif_id"],
                        "tf_name": motif["tf_name"],
                        "position": int(pos),
                        "strand": strand_label,
                        "score": score,
                        "p_value": p,
                        "matched_sequence": matched,
                    }
                )

    matches.sort(key=lambda m: m["p_value"])
    return matches


# ---------------------------------------------------------------------------
# classify_tfs
# ---------------------------------------------------------------------------

#: Default path to the curated YAML; importable for tests.
DEFAULT_TF_ROLES_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "tf_roles.yaml"
)

#: Threshold for PubMed fallback: at least this many search hits to call
#: a TF "celltype-specific" via WebFetch evidence.
PUBMED_FALLBACK_THRESHOLD = 5


@lru_cache(maxsize=4)
def _load_tf_roles_cached(path_str: str) -> Tuple[Dict[Tuple[str, str], Dict[str, Any]], Dict[str, Any]]:
    """
    Load the TF roles YAML and return ``(index, metadata)``.

    ``index`` keys are ``(organism, tf.lower())`` tuples; ``metadata`` is
    a small dict with ``yaml_version`` and entry counts. The lru_cache
    wrapper takes a string (Path is unhashable across Python versions in
    some setups) and is keyed per file path.

    Every field named in ``CITATION_FIELD_NAMES`` is stripped from each
    entry here, at the only point where the YAML enters the process. The
    shipped schema-v2 file has no such field; the strip exists so that a
    future edit re-adding one cannot leak an unverified literature claim
    into a tool response. ``metadata["n_citation_fields_dropped"]`` counts
    what was stripped, so a caller can tell the difference between "the
    file is clean" and "the file was dirty and the loader caught it".
    """
    import yaml

    path = Path(path_str)
    if not path.is_file():
        return {}, {
            "yaml_version": "missing",
            "n_entries": 0,
            "n_citation_fields_dropped": 0,
            "path": str(path),
        }
    with path.open("r") as fh:
        data = yaml.safe_load(fh) or []

    index: Dict[Tuple[str, str], Dict[str, Any]] = {}
    n_dropped = 0
    for entry in data:
        if not isinstance(entry, dict):
            continue
        tf = str(entry.get("tf", "")).strip()
        org = str(entry.get("organism", "")).strip()
        if not tf or not org:
            continue
        clean = {}
        for key, value in entry.items():
            if str(key).strip().lower() in CITATION_FIELD_NAMES:
                n_dropped += 1
                continue
            clean[key] = value
        index[(org, tf.lower())] = clean

    return index, {
        # Schema v2 (2026-09-11): the `citations` field was removed after
        # resolving its 94 unique PMIDs against PubMed found 2 with no
        # PubMed record and 145 of its 160 citations pointing at a record
        # that never names the citing gene. See ROLE_EVIDENCE_CAVEAT.
        "yaml_version": "2",
        "n_entries": len(data),
        "n_citation_fields_dropped": n_dropped,
        "path": str(path),
    }


def _lookup_tf_in_roles(
    tf: str, organism: str, roles_path: Optional[Path] = None
) -> Optional[Dict[str, Any]]:
    """Return the YAML entry for (organism, tf) or ``None`` if missing."""
    path_str = str(roles_path or DEFAULT_TF_ROLES_PATH)
    index, _ = _load_tf_roles_cached(path_str)
    return index.get((organism, tf.lower()))


def classify_tfs(
    tf_list: List[str],
    organism: str = "zebrafish",
    celltype: Optional[str] = None,
    roles_path: Optional[Path] = None,
    webfetch: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Classify each TF as ``general-activator`` / ``general-repressor`` /
    ``celltype-specific`` / ``unknown`` against ``tf_roles.yaml`` (D-7).

    EVIDENCE STATUS — this tool returns NO literature citations, and it
    cannot supply one. Every class / celltypes value is an uncited curated
    assertion from ``tf_roles.yaml``. Schema v1 of that file carried a
    ``citations`` PMID list on all 150 entries — 160 citations over 94
    unique PMIDs. Resolving all 94 against PubMed found 2 PMIDs with no
    PubMed record, and for 145 of the 160 citations the cited record never
    names the citing gene, so the field was removed rather than re-curated
    (schema v2, 2026-09-11).
    Every returned classification carries ``evidence_basis`` and
    ``evidence_caveat`` saying so, and ``metadata.evidence_caveat``
    carries the full disclosure once. Do not present a classification from
    this tool as literature-supported.

    Args:
        tf_list: TF gene symbols. Lookup is case-insensitive but we
            preserve the user's casing in the output.
        organism: One of ``"zebrafish"``, ``"human"``, ``"mouse"``.
        celltype: Optional celltype context; when provided, every entry
            with this celltype in ``celltypes`` is flagged
            ``matched_celltype=True``.
        roles_path: Override path to tf_roles.yaml (test hook).
        webfetch: Optional callable ``webfetch(url) -> dict`` for the
            PubMed fallback. Default is to skip the fallback (returns
            ``class="unknown"`` for missing TFs). Tests inject a mock.

    Returns:
        Dict with two top-level keys::

            {
              "classifications": [
                {
                  "tf":                str,
                  "organism":          str,
                  "class":             str,
                  "celltypes":         List[str],
                  # No citation field. `evidence_basis` names what the
                  # classification actually rests on; `evidence_caveat`
                  # is ROLE_EVIDENCE_CAVEAT_SHORT, which states the claim
                  # and points at metadata.evidence_caveat for the full
                  # ROLE_EVIDENCE_CAVEAT.
                  "evidence_basis":    "uncited_curated_assertion"
                                       | "pubmed_hit_count_only"
                                       | "no_evidence",
                  "evidence_caveat":   str,
                  "source":            "tf_roles_yaml" | "pubmed_webfetch" | "unknown",
                  "matched_celltype":  bool,
                  "notes":             str,
                },
                ...
              ],
              "metadata": {
                "yaml_version":              str,   # "2" — no citation field
                "organism":                  str,
                "n_in_yaml":                 int,
                "n_pubmed_fallback":         int,
                "n_unknown":                 int,
                "citations_available":       False, # always; see above
                "evidence_caveat":           str,   # full ROLE_EVIDENCE_CAVEAT,
                                                    # emitted once per call
                "n_citation_fields_dropped": int,   # 0 for a clean YAML
              }
            }

    Per §3.2 of the human curation review: never fabricate a
    classification. ``class="unknown"`` is the correct return when there's
    no curated or PubMed evidence.
    """
    path_str = str(roles_path or DEFAULT_TF_ROLES_PATH)
    _, yaml_meta = _load_tf_roles_cached(path_str)

    classifications: List[Dict[str, Any]] = []
    n_in_yaml = 0
    n_pubmed = 0
    n_unknown = 0

    # Cache PubMed lookups within the call to avoid duplicate fetches
    # when ``tf_list`` has repeats.
    pubmed_cache: Dict[Tuple[str, str, Optional[str]], Dict[str, Any]] = {}

    for raw_tf in tf_list:
        tf = str(raw_tf).strip()
        entry = _lookup_tf_in_roles(tf, organism, roles_path=roles_path)

        if entry is not None:
            n_in_yaml += 1
            yaml_celltypes = list(entry.get("celltypes", []) or [])
            matched = bool(
                celltype is not None
                and celltype in yaml_celltypes
            )
            classifications.append(
                {
                    "tf": tf,
                    "organism": organism,
                    "class": str(entry.get("class", "unknown")),
                    "celltypes": yaml_celltypes,
                    "evidence_basis": "uncited_curated_assertion",
                    "evidence_caveat": ROLE_EVIDENCE_CAVEAT_SHORT,
                    "source": "tf_roles_yaml",
                    "matched_celltype": matched,
                    "notes": str(entry.get("notes", "")),
                }
            )
            continue

        # Not in YAML -- try PubMed fallback if a webfetch hook is provided.
        if webfetch is not None:
            cache_key = (tf.lower(), organism, celltype)
            if cache_key in pubmed_cache:
                pubmed_result = pubmed_cache[cache_key]
            else:
                pubmed_result = _pubmed_fallback(
                    tf=tf,
                    organism=organism,
                    celltype=celltype,
                    webfetch=webfetch,
                )
                pubmed_cache[cache_key] = pubmed_result

            if pubmed_result is not None and pubmed_result.get(
                "hit_count", 0
            ) >= PUBMED_FALLBACK_THRESHOLD:
                n_pubmed += 1
                classifications.append(
                    {
                        "tf": tf,
                        "organism": organism,
                        "class": "celltype-specific",
                        "celltypes": [celltype] if celltype else [],
                        "evidence_basis": "pubmed_hit_count_only",
                        "evidence_caveat": ROLE_EVIDENCE_CAVEAT_SHORT,
                        "source": "pubmed_webfetch",
                        "matched_celltype": bool(celltype),
                        "notes": (
                            f"PubMed ESearch returned a HIT COUNT of "
                            f"{pubmed_result['hit_count']} for the query "
                            f"{tf} + {organism}"
                            + (f" + {celltype}" if celltype else "")
                            + f" (threshold {PUBMED_FALLBACK_THRESHOLD}). "
                            "A hit count is not a citation and not evidence "
                            "of a regulatory role: no paper was retrieved, "
                            "no PMID is available, and the count includes "
                            "any paper mentioning the terms for any reason. "
                            "Treat this class as a weak search-derived guess "
                            "and verify it before use. Curated evidence is "
                            "missing -- consider adding an entry to "
                            "tf_roles.yaml."
                        ),
                    }
                )
                continue

        # Final fallback: unknown.
        n_unknown += 1
        classifications.append(
            {
                "tf": tf,
                "organism": organism,
                "class": "unknown",
                "celltypes": [],
                "evidence_basis": "no_evidence",
                "evidence_caveat": ROLE_EVIDENCE_CAVEAT_SHORT,
                "source": "unknown",
                "matched_celltype": False,
                "notes": (
                    "No entry in tf_roles.yaml; "
                    + (
                        "PubMed fallback returned no hits or below threshold."
                        if webfetch is not None
                        else "PubMed fallback skipped (no webfetch hook)."
                    )
                ),
            }
        )

    return {
        "classifications": classifications,
        "metadata": {
            "yaml_version": yaml_meta.get("yaml_version", "missing"),
            "organism": organism,
            "n_in_yaml": n_in_yaml,
            "n_pubmed_fallback": n_pubmed,
            "n_unknown": n_unknown,
            # Structurally always False: tf_roles.yaml schema v2 has no
            # citation field and the loader strips one if it reappears.
            "citations_available": False,
            "evidence_caveat": ROLE_EVIDENCE_CAVEAT,
            "n_citation_fields_dropped": int(
                yaml_meta.get("n_citation_fields_dropped", 0)
            ),
        },
    }


def _pubmed_fallback(
    tf: str,
    organism: str,
    celltype: Optional[str],
    webfetch: Any,
) -> Optional[Dict[str, Any]]:
    """
    Query PubMed via the injected ``webfetch`` callable.

    Args:
        tf: TF gene symbol.
        organism: ``"zebrafish"`` / ``"human"`` / ``"mouse"``.
        celltype: Optional celltype context.
        webfetch: Callable ``(url: str) -> dict`` returning the PubMed
            ESearch JSON. Tests inject a mock; production code injects
            an SDK ``WebFetch`` wrapper.

    Returns:
        ``{"hit_count": int, "raw": <esearch_json>}`` on success, or
        ``None`` on failure (network error, empty response, parse error).
    """
    terms = [tf, organism]
    if celltype:
        terms.append(celltype)
    query = "+AND+".join(re.sub(r"\s+", "+", t) for t in terms)
    url = (
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
        f"?db=pubmed&term={query}&retmode=json"
    )
    try:
        result = webfetch(url)
    except Exception:
        return None
    if not isinstance(result, dict):
        return None
    # Standard ESearch JSON has esearchresult.count
    er = result.get("esearchresult") or {}
    raw_count = er.get("count")
    try:
        hit_count = int(raw_count) if raw_count is not None else 0
    except (TypeError, ValueError):
        hit_count = 0
    return {"hit_count": hit_count, "raw": result}
