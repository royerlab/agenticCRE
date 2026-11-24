"""
Motif Validation Tools for Claude Agent SDK Integration.

This module provides tools for validating TF motifs by cross-referencing
with known cell-type markers from biological databases like ZFIN
(Zebrafish Information Network) and literature.

Key functions:
- validate_motifs: Cross-reference motifs with known markers
- get_known_markers: Get known marker TFs for a cell type

Usage:
    from agenticcre.sdk.tools.motif_validate_tools import validate_motifs

    result = validate_motifs(
        motifs=[{"tf_name": "MyoD", ...}, ...],
        target_celltype="myotome",
        species="zebrafish"
    )
    for m in result["validated_motifs"]:
        print(f"{m['tf_name']}: known_marker={m['known_marker']}")
"""

import difflib
import re
from typing import Any, Dict, List, Optional

import requests


# Known cell-type marker TFs (curated from literature)
# This serves as a fallback when ZFIN API is unavailable
KNOWN_MARKERS = {
    "zebrafish": {
        "myotome": {
            "markers": ["myod1", "myog", "myf5", "myf6", "mef2a", "mef2c", "mef2d",
                       "myh1", "acta1", "tnni2", "tnnc1", "tpm3"],
            "tf_families": ["bHLH", "MADS-box"],
            "evidence": "ZFIN expression patterns, literature"
        },
        "neural_crest": {
            "markers": ["sox10", "sox9a", "sox9b", "foxd3", "snai1a", "snai1b", "snai2",
                       "tfap2a", "tfap2c", "twist1a", "twist1b", "dlx2a", "dlx5a"],
            "tf_families": ["SOX", "Fox", "Zinc finger", "bHLH", "Homeodomain"],
            "evidence": "ZFIN expression patterns"
        },
        "notochord": {
            "markers": ["ta", "tbxta", "tbx6", "ntla", "noto", "foxa2", "shha", "col2a1a"],
            "tf_families": ["T-box", "Fox"],
            "evidence": "ZFIN, Stemple lab publications"
        },
        "neural_tube": {
            "markers": ["pax6a", "pax6b", "sox2", "sox3", "neurog1", "neurod1", "neurod4",
                       "ascl1a", "ascl1b", "olig2", "nkx2.2a"],
            "tf_families": ["Homeodomain", "SOX", "bHLH"],
            "evidence": "ZFIN expression patterns"
        },
        "blood_progenitors": {
            "markers": ["gata1a", "gata2a", "tal1", "lmo2", "runx1", "myb", "spi1a", "spi1b"],
            "tf_families": ["GATA", "bHLH", "Runt", "ETS"],
            "evidence": "ZFIN, Davidson lab publications"
        },
        "heart": {
            "markers": ["nkx2.5", "gata4", "gata5", "gata6", "tbx5a", "tbx5b", "mef2ca",
                       "hand2", "tbx20"],
            "tf_families": ["Homeodomain", "GATA", "T-box", "MADS-box", "bHLH"],
            "evidence": "ZFIN, Stainier lab publications"
        },
        "endoderm": {
            "markers": ["sox17", "foxa1", "foxa2", "foxa3", "gata5", "gata6", "hhex"],
            "tf_families": ["SOX", "Fox", "GATA", "Homeodomain"],
            "evidence": "ZFIN expression patterns"
        },
        "epidermis": {
            "markers": ["tp63", "dlx3b", "gata3", "krt4", "krt5"],
            "tf_families": ["p53", "Homeodomain", "GATA"],
            "evidence": "ZFIN expression patterns"
        },
        "lens_placode": {
            "markers": ["pax6a", "pax6b", "six3a", "six3b", "mab21l1", "prox1a", "foxe3"],
            "tf_families": ["Homeodomain", "Six", "Fox"],
            "evidence": "ZFIN, Fuhrmann lab publications"
        },
        "retina": {
            "markers": ["vsx2", "rx1", "rx2", "rx3", "six3a", "six6a", "pax6a", "crx"],
            "tf_families": ["Homeodomain", "Six"],
            "evidence": "ZFIN expression patterns"
        },
        "optic_cup": {
            "markers": ["pax6a", "pax6b", "sox2", "rax", "rx1", "rx2", "rx3", "six3a", "six3b",
                       "otx2", "otx2b", "vsx2", "lhx2b", "mab21l1", "mab21l2"],
            "tf_families": ["Homeodomain", "SOX", "Six", "LIM"],
            "evidence": "ZFIN expression patterns, eye development literature"
        },
        "eye": {
            "markers": ["pax6a", "pax6b", "sox2", "rax", "rx1", "rx2", "rx3", "six3a", "six3b",
                       "otx2", "otx2b", "vsx2", "lhx2b", "crx", "nr2e3", "nrl"],
            "tf_families": ["Homeodomain", "SOX", "Six", "Nuclear receptor"],
            "evidence": "ZFIN expression patterns"
        },
        # ---------- Somitogenesis and mesoderm ----------
        "somite": {
            "markers": ["mesp-a", "mesp-b", "mesp-ba", "mesp-bb", "tbx6", "tbx6l", "her1", "her7",
                       "ripply1", "ripply2", "msgn1", "tbx24", "myf5", "myod1", "pax3a", "pax7a",
                       "dmrt2a", "foxc1a", "foxc1b", "mespaa", "mespab"],
            "tf_families": ["bHLH", "T-box", "Homeodomain", "Fox", "DMRT"],
            "evidence": "ZFIN expression patterns, Oates lab somitogenesis clock publications"
        },
        "presomitic_mesoderm": {
            "markers": ["msgn1", "tbx6", "tbx6l", "her1", "her7", "hes6", "deltaC", "deltaD",
                       "notch1a", "tbx16", "spt", "ntla", "fgf8a", "wnt3a", "cdx4", "cdx1a",
                       "draculin", "eve1", "mixl1", "eomesa"],
            "tf_families": ["bHLH", "T-box", "Homeodomain", "Notch pathway"],
            "evidence": "ZFIN expression patterns, segmentation clock literature"
        },
        "tailbud": {
            "markers": ["ntla", "ta", "tbxta", "tbx16", "spt", "cdx4", "cdx1a", "wnt3a", "wnt8a",
                       "fgf8a", "eve1", "msgn1", "brachyury", "sox2", "noto", "tbx6", "flh",
                       "mixl1", "eomesa", "draculin"],
            "tf_families": ["T-box", "Homeodomain", "SOX", "bHLH"],
            "evidence": "ZFIN expression patterns, posterior body formation literature"
        },
        # ---------- Brain regions ----------
        "hindbrain": {
            "markers": ["krox20", "egr2b", "hoxb1a", "hoxb1b", "hoxb2a", "hoxb3a", "hoxb4a",
                       "hoxa2b", "hoxa3a", "mafba", "valentino", "pax2a", "fgf3", "fgf8a",
                       "gbx1", "gbx2", "irx3a", "irx7", "en2a", "en2b", "atoh1a", "ptf1a"],
            "tf_families": ["Homeodomain", "Hox", "Zinc finger", "bHLH", "MAF"],
            "evidence": "ZFIN expression patterns, rhombomere patterning literature"
        },
        "forebrain": {
            "markers": ["emx1", "emx2", "emx3", "foxg1a", "foxg1b", "dlx1a", "dlx2a", "dlx5a",
                       "dlx6a", "nkx2.1a", "nkx2.1b", "lhx6a", "lhx8a", "six3a", "six3b",
                       "pax6a", "pax6b", "otx2", "otx2b", "arxa", "gsx2", "fezf2"],
            "tf_families": ["Homeodomain", "Fox", "Zinc finger", "LIM"],
            "evidence": "ZFIN expression patterns, telencephalon development literature"
        },
        "midbrain": {
            "markers": ["pax2a", "pax2b", "en2a", "en2b", "otx2", "otx2b", "wnt1", "fgf8a",
                       "gbx1", "gbx2", "irx1a", "irx1b", "lmx1ba", "lmx1bb", "her5", "dbx1a",
                       "pax5", "pax8", "nr4a2b", "pitx3"],
            "tf_families": ["Homeodomain", "bHLH", "LIM", "Nuclear receptor"],
            "evidence": "ZFIN expression patterns, midbrain-hindbrain boundary literature"
        },
        # ---------- Endodermal organ progenitors ----------
        "liver_progenitor": {
            "markers": ["prox1a", "prox1b", "hhex", "foxa1", "foxa2", "foxa3", "gata6", "gata4",
                       "nr5a2", "onecut1", "onecut3", "hnf4a", "tbx3a", "sox17", "cebpa",
                       "hlx1", "nr1h4"],
            "tf_families": ["Homeodomain", "Fox", "GATA", "Nuclear receptor", "bZIP"],
            "evidence": "ZFIN expression patterns, Stainier lab liver development publications"
        },
        "pancreas_progenitor": {
            "markers": ["pdx1", "ptf1a", "sox9b", "nkx2.2a", "nkx6.1", "pax6b", "mnx1", "hb9",
                       "neurod1", "insm1a", "insm1b", "arxa", "hnf1ba", "isl1", "gata6",
                       "hnf4a", "onecut1", "foxa2", "foxa3", "rfx6"],
            "tf_families": ["Homeodomain", "bHLH", "SOX", "GATA", "Fox"],
            "evidence": "ZFIN expression patterns, Stainier lab pancreas development publications"
        },
        # ---------- Specialized cell types ----------
        "ionocyte": {
            "markers": ["foxi3a", "foxi3b", "gcm2", "atp1a1a.4", "atp1b1b", "slc12a10.2",
                       "ca2", "ca15a", "trpv6", "kcnj1a.1", "clcn2c", "foxi1", "grhl2b",
                       "dlc", "jagged1b", "notch3"],
            "tf_families": ["Fox", "GCM", "Zinc finger", "Grainyhead"],
            "evidence": "ZFIN expression patterns, Bhatt lab ionocyte publications"
        },
        "pharyngeal_arch": {
            "markers": ["dlx2a", "dlx2b", "dlx3b", "dlx4a", "dlx4b", "dlx5a", "dlx6a",
                       "hand2", "msx1a", "msx1b", "msx2a", "msx2b", "nkx3.2", "barx1",
                       "sox9a", "sox9b", "runx2a", "runx2b", "twist1a", "twist1b",
                       "tfap2a", "hoxa2b", "hoxb2a", "bapx1", "gsc", "pitx1", "pitx2"],
            "tf_families": ["Homeodomain", "bHLH", "SOX", "Runt", "Hox", "AP-2"],
            "evidence": "ZFIN expression patterns, Nusslein-Volhard/Kimmel pharyngeal arch literature"
        },
        # ---------- Pronephros / hatching gland ----------
        # 'pronephros' is armA_Z4's own target label and 'hatching gland cell'
        # is armA_C3's; both returned an error before this table carried them.
        #
        # lhx1a and wt1a are deliberately NOT in this panel even though they
        # are genuine pronephros markers. utils/gene_lookup.py reads
        # KNOWN_MARKERS as Source 1 under first-writer-wins (:60), so claiming
        # them here would move lookup_target_celltype('lhx1a') and ('wt1a')
        # from kidney_cell to pronephros, and utils/explore.py:82-93 feeds that
        # value straight into decima_filter_tasks. The two Decima heads do not
        # share timepoints ('kidney cell' only at 10dpf, 'pronephros' at 16hpf
        # and 19hpf), so the auto-selected head AND the available design
        # timepoints would change for a gene target on either symbol. That
        # reassignment is unrelated to the missing crosswalk this table fixes.
        "pronephros": {
            "markers": ["pax2a", "pax2b", "pax8", "hnf1ba", "hnf1bb", "wt1b",
                        "osr1", "gata3", "emx2", "sim1a", "irx3b"],
            "tf_families": ["Homeodomain", "Paired box", "LIM", "GATA", "Zinc finger"],
            "evidence": "ZFIN expression patterns, zebrafish pronephros development literature"
        },
        "hatching_gland": {
            "markers": ["he1a", "he1b", "ctslb", "hgg1", "gsc"],
            "tf_families": ["Homeodomain"],
            "evidence": "ZFIN expression patterns (he1a/he1b hatching enzymes, "
                        "ctslb/hgg1, gsc polster)"
        },
        # ---------- Lateral plate mesoderm ----------
        "lateral_plate_mesoderm": {
            "markers": ["drl", "hand2", "tbx5a", "foxf1", "eomesa", "foxh1", "mixl1",
                       "gata5", "gata6", "lmo2"],
            "tf_families": ["Zinc finger", "T-box", "Forkhead", "Homeodomain", "GATA"],
            "evidence": "Mosimann 2015, Prummel 2019, tissue groups JSON"
        },
    },
    "human": {
        "muscle": {
            "markers": ["MYOD1", "MYOG", "MYF5", "MYF6", "MEF2A", "MEF2C", "MEF2D"],
            "tf_families": ["bHLH", "MADS-box"],
            "evidence": "GTEx, ENCODE"
        },
        # 'pancreatic beta cell' closes the one human hole the run3 defect
        # register names (type B pancreatic cell, armA_X1 idx 80).
        # 'cardiomyocyte' and 'hepatocyte' cover CRE-DesignBench items X3
        # (human cardiomyocytes) and X4 (human hepatocytes). Neither X3 nor X4
        # ever reached this tool in run3, which is why neither appears in the
        # register. X2 and X5 remain uncovered.
        "pancreatic beta cell": {
            "markers": ["PDX1", "NKX6-1", "NKX2-2", "PAX6", "PAX4", "MAFA", "NEUROD1",
                        "INSM1", "ISL1", "FOXA2", "RFX6", "HNF1A"],
            "tf_families": ["Homeodomain", "bHLH", "bZIP", "Paired box", "RFX", "Fox", "LIM"],
            "evidence": "Pancreatic islet development literature "
                        "(CL:0000169 type B pancreatic cell)"
        },
        "cardiomyocyte": {
            "markers": ["NKX2-5", "GATA4", "GATA6", "TBX5", "TBX20", "MEF2A", "MEF2C",
                        "HAND2", "SRF", "MYOCD"],
            "tf_families": ["Homeodomain", "GATA", "T-box", "MADS-box", "bHLH"],
            "evidence": "ENCODE, GTEx, cardiac development literature "
                        "(CL:0000746 cardiac muscle cell)"
        },
        "hepatocyte": {
            "markers": ["HNF4A", "HNF1A", "FOXA1", "FOXA2", "FOXA3", "CEBPA", "NR1H4",
                        "NR5A2", "ONECUT1", "PROX1", "XBP1"],
            "tf_families": ["Nuclear receptor", "Fox", "bZIP", "Homeodomain", "CUT"],
            "evidence": "ENCODE, GTEx, liver development literature (CL:0000182 hepatocyte)"
        },
    },
}


#: Crosswalk from oracle vocabulary to curated panel keys.
#:
#: The Decima head table and CZ CELLxGENE Census hand back labels that are not
#: keys of KNOWN_MARKERS ("cardiac muscle cell", "primitive erythroid",
#: "type B pancreatic cell"). Each row names the panel that answers for such a
#: label, plus how the PANEL population relates to the REQUESTED one:
#:   exact    - the same population under a different name
#:   broader  - the panel covers a superset of the requested population
#:   narrower - the panel covers a subset of the requested population
#:   related  - a neighbouring population; the panel is indicative only
#: The relationship is returned to the caller and carried into the per-motif
#: numbers, so a widened validation is reported rather than applied silently.
#:
#: Three rows exist to hold resolution parity rather than to add coverage.
#: 'hindbrain neural tube' and 'mesoderm' both already resolved before this
#: crosswalk existed, to hindbrain and presomitic_mesoderm; the normalizer
#: below turns key underscores into spaces, which would otherwise let
#: 'neural tube' win 'hindbrain neural tube' on insertion order. 'lateral
#: mesoderm' is the single label a name-token tier would have bought across the
#: whole 154-label oracle vocabulary, so it is a declared row instead.
CELLTYPE_ALIASES = {
    "zebrafish": {
        "cardiac muscle cell": ("heart", "broader"),
        "cardiomyocyte": ("heart", "broader"),
        # The heart panel is the superset: myocardium is part of the heart.
        "myocardium": ("heart", "broader"),
        "spinal cord neural tube": ("neural_tube", "exact"),
        "spinal cord": ("neural_tube", "broader"),
        "hindbrain neural tube": ("hindbrain", "narrower"),
        "intestine": ("endoderm", "broader"),
        "intestinal epithelium": ("endoderm", "broader"),
        "gut": ("endoderm", "broader"),
        "primitive erythroid": ("blood_progenitors", "broader"),
        "erythroid": ("blood_progenitors", "broader"),
        "blood island": ("blood_progenitors", "broader"),
        "adaxial cell": ("myotome", "broader"),
        "slow muscle": ("myotome", "broader"),
        "fast muscle": ("myotome", "broader"),
        "skeletal muscle": ("myotome", "exact"),
        "hatching gland cell": ("hatching_gland", "exact"),
        "pronephric duct": ("pronephros", "broader"),
        # The pronephros IS the zebrafish embryonic kidney, so the panel is a
        # subset of the requested tissue, not a neighbour of it.
        "kidney": ("pronephros", "narrower"),
        "mesoderm": ("presomitic_mesoderm", "related"),
        "lateral mesoderm": ("lateral_plate_mesoderm", "narrower"),
    },
    "human": {
        "type b pancreatic cell": ("pancreatic beta cell", "exact"),
        "beta cell": ("pancreatic beta cell", "exact"),
        "islet beta cell": ("pancreatic beta cell", "exact"),
        "pancreatic islet": ("pancreatic beta cell", "narrower"),
        "cardiac muscle cell": ("cardiomyocyte", "exact"),
        "heart": ("cardiomyocyte", "narrower"),
        "liver": ("hepatocyte", "narrower"),
        "skeletal muscle": ("muscle", "exact"),
        "skeletal muscle cell": ("muscle", "exact"),
        "skeletal muscle fiber": ("muscle", "exact"),
        "myotube": ("muscle", "broader"),
    },
}


#: Species strings that name a tier this module actually has. There is no
#: mouse tier, so no row may point at one -- CRE-DesignBench X2 and X5 are
#: uncovered and a caller asking for mouse gets an error naming the two tiers
#: that exist.
_SPECIES_ALIASES = {
    "danio rerio": "zebrafish",
    "zebra fish": "zebrafish",
    "homo sapiens": "human",
}


_SCOPE_NOTES = {
    "exact": "the panel covers the same population under a different name",
    "broader": "the panel covers a BROADER population than the one requested",
    "narrower": "the panel covers a NARROWER population than the one requested",
    "related": "the panel covers a neighbouring population, not the requested one",
    "uncertain": "the panel was matched on name overlap only - confirm it before use",
}

#: relevance_score awarded to a marker credited through a panel that is not the
#: requested population. An exact panel scores 1.0. Without this, a broader
#: panel produced output numerically identical to an exact one: spi1b, a
#: myeloid TF, scored 1.0 against 'primitive erythroid' because the
#: blood_progenitors panel answered.
_NON_EXACT_PANEL_RELEVANCE = 0.6


#: Declared orthologue / historical-alias groups. Each tuple names ONE gene
#: under every symbol it is known by, so that a scanned PWM name can match a
#: curated marker written under a different symbol. Matching is exact
#: normalized equality, either directly or within one of these groups.
#:
#: This map exists because marker matching used to be a bidirectional
#: substring test (``normalized_name in m or m in normalized_name``). The
#: zebrafish notochord marker list contains the two-letter gene symbol
#: ``ta`` (the old name for ``tbxta``), so on the real 879-PWM JASPAR2024
#: CORE vertebrates set that test credited 23 names as known notochord
#: markers with relevance_score 1.0 and evidence "ZFIN, Stemple lab
#: publications". Only FOXA2, NOTO, Tbx6 and TBXT were genuine; GATA1-6,
#: STAT1-6, TAL1 and DMRTA1/2 all collided on "ta".
#:
#: Add an entry only for an orthologue or historical rename you can cite.
#: Equality plus this map is the ONLY partial matching allowed here.
TF_ALIAS_GROUPS: tuple = (
    # Brachyury. Human TBXT (historical symbol T) == zebrafish tbxta,
    # previously named ta / ntla.
    ("tbxt", "t", "tbxta", "ta", "ntla", "brachyury"),
    # MyoD. JASPAR names the PWM "MyoD"; marker lists use myod1.
    ("myod1", "myod", "myf3"),
)

#: normalized symbol -> the full alias group it belongs to.
_ALIAS_LOOKUP: Dict[str, frozenset] = {
    name: frozenset(group)
    for group in TF_ALIAS_GROUPS
    for name in group
}


def _normalize_tf_name(tf_name: str) -> str:
    """Normalize a TF name for comparison.

    Lowercasing only. It does NOT strip paralogue suffixes -- the old suffix
    loop here ``break``ed without modifying anything, so it never did -- and
    callers must not rely on it to bridge symbol differences. Use
    ``_matching_markers`` for that.
    """
    return tf_name.strip().lower()


def _matching_markers(tf_name: str, known_markers) -> set:
    """Return the normalized markers in ``known_markers`` that ``tf_name`` is.

    Exact normalized equality, widened only by the declared alias groups in
    ``TF_ALIAS_GROUPS``. Never a substring test: a substring test credits
    every PWM whose name happens to contain a short marker symbol.
    """
    normalized = _normalize_tf_name(tf_name)
    candidates = _ALIAS_LOOKUP.get(normalized, frozenset([normalized]))
    return set(candidates) & set(known_markers)


def _normalize_celltype(name: str) -> str:
    """Comparison form for a cell-type label: lowercase, punctuation to space."""
    return re.sub(r"[^a-z0-9]+", " ", str(name).lower()).strip()


def _celltype_tokens(name: str) -> frozenset:
    """Token set with a crude singular fold. Used only by _nearest_celltypes."""
    tokens = set()
    for token in _normalize_celltype(name).split():
        if len(token) > 3 and token.endswith("s"):
            token = token[:-1]
        tokens.add(token)
    return frozenset(tokens)


def _resolve_species(species: str) -> str:
    """Map a species string onto a KNOWN_MARKERS tier."""
    normalized = _normalize_celltype(species)
    return _SPECIES_ALIASES.get(normalized, normalized)


def _resolve_celltype(target_celltype: str, species: str):
    """Resolve a requested cell-type label onto a curated panel key.

    Three tiers, in order: the panel keys themselves, the declared crosswalk in
    CELLTYPE_ALIASES, then bare substring. The substring tier is reported with
    scope "uncertain" and is the behaviour this function inherited.

    The substring tier returns the FIRST match in KNOWN_MARKERS insertion
    order, which is what the pre-crosswalk code did. A longest-matching-key
    tie-break looks more principled and is not: it re-answers labels that
    already resolved, moving 'mesoderm' from presomitic_mesoderm to
    lateral_plate_mesoderm. Any label whose insertion-order answer is wrong
    belongs in CELLTYPE_ALIASES as a declared row.

    Returns:
        (panel_key, resolved_via, panel_scope), or (None, "miss", None) when no
        panel answers for the label.
    """
    species_markers = KNOWN_MARKERS[species]
    requested = _normalize_celltype(target_celltype)

    by_norm = {_normalize_celltype(key): key for key in species_markers}
    if requested in by_norm:
        return by_norm[requested], "exact", "exact"

    for alias, (panel_key, scope) in CELLTYPE_ALIASES.get(species, {}).items():
        if _normalize_celltype(alias) == requested and panel_key in species_markers:
            return panel_key, "alias", scope

    for key in species_markers:
        key_norm = _normalize_celltype(key)
        if key_norm in requested or requested in key_norm:
            return key, "substring", "uncertain"

    return None, "miss", None


def _nearest_celltypes(target_celltype: str, species_markers: Dict[str, Any],
                       n: int = 5) -> List[str]:
    """Panel keys closest to a label that no panel answers for."""
    by_norm = {_normalize_celltype(key): key for key in species_markers}
    close = difflib.get_close_matches(
        _normalize_celltype(target_celltype), list(by_norm), n=n, cutoff=0.4
    )
    if close:
        return [by_norm[match] for match in close]

    requested_tokens = _celltype_tokens(target_celltype)
    scored = sorted(
        ((len(requested_tokens & _celltype_tokens(key)), key) for key in species_markers),
        key=lambda pair: (-pair[0], pair[1]),
    )
    return [key for overlap, key in scored if overlap > 0][:n]


def get_known_markers(
    target_celltype: str,
    species: str = "zebrafish",
) -> Dict[str, Any]:
    """
    Get known marker transcription factors for a cell type.

    Args:
        target_celltype: Target cell type name (e.g., 'myotome')
        species: Species name (default: 'zebrafish')

    Returns:
        Dict with:
            - markers: List of known marker TF names
            - tf_families: List of TF families enriched in this cell type
            - evidence: Source of information
            - n_markers: Number of markers
            - panel_celltype: Panel the answer came from
            - panel_scope: How the panel population relates to the request
              (exact / broader / narrower / related / uncertain)
            - resolved_via: exact / alias / substring
            - warning: Present whenever panel_celltype is not the request
        On a miss the dict carries ok=False, an error, and nearest_celltypes.
    """
    species_key = _resolve_species(species)

    if species_key not in KNOWN_MARKERS:
        return {
            "ok": False,
            "error": f"Species '{species}' not in database",
            "available_species": list(KNOWN_MARKERS.keys()),
        }

    species_markers = KNOWN_MARKERS[species_key]
    panel_key, resolved_via, panel_scope = _resolve_celltype(target_celltype, species_key)

    if panel_key is None:
        return {
            "ok": False,
            "error": (
                f"No curated marker panel for cell type '{target_celltype}' "
                f"in the {species_key} table"
            ),
            "requested_celltype": target_celltype,
            "nearest_celltypes": _nearest_celltypes(target_celltype, species_markers),
            "available_celltypes": list(species_markers.keys()),
            "species": species_key,
            "note": (
                "Marker panels are hand-curated and do not cover every oracle "
                "label. Do not swap in another cell type silently: to validate "
                "against a related panel, call this tool with that panel's name "
                "and report the substitution and its scope in your findings."
            ),
        }

    info = species_markers[panel_key]
    result = {
        "ok": True,
        "celltype": panel_key,
        "requested_celltype": target_celltype,
        "panel_celltype": panel_key,
        "resolved_via": resolved_via,
        "panel_scope": panel_scope,
        "species": species_key,
        "markers": info["markers"],
        "tf_families": info["tf_families"],
        "evidence": info["evidence"],
        "n_markers": len(info["markers"]),
    }

    if resolved_via != "exact":
        result["matched_from"] = target_celltype
        result["warning"] = (
            f"No panel is curated for '{target_celltype}'. Answered with the "
            f"'{panel_key}' panel: {_SCOPE_NOTES[panel_scope]}. Report this "
            f"substitution alongside the validation."
        )

    return result


def validate_motifs(
    motifs: List[Dict[str, Any]],
    target_celltype: str,
    species: str = "zebrafish",
    query_zfin: bool = True,
) -> Dict[str, Any]:
    """
    Validate motifs by cross-referencing with known cell-type markers.

    This function checks whether discovered TF motifs correspond to known
    marker genes for the target cell type. This provides biological validation
    that the designed sequence contains relevant regulatory elements.

    Args:
        motifs: List of motif dicts, each with at least 'tf_name' key
               (e.g., from jaspar_scan or tfmodisco_discover)
        target_celltype: Target cell type (e.g., 'myotome')
        species: Species name (default: 'zebrafish')
        query_zfin: If True, query ZFIN API for additional validation

    Returns:
        Dict with:
            - validated_motifs: List of validated motif dicts, each with:
                - tf_name: TF name from input
                - known_marker: True if TF is a known marker
                - marker_for: List of cell types this TF is a marker for
                - evidence: Source of evidence
                - relevance_score: 0-1 score of relevance to target
            - unexpected_motifs: Motifs not known as markers (may be novel)
            - missing_expected: Expected markers not found in motifs
            - summary: Text summary of validation
            - validation_stats: Statistics about the validation
            - panel_celltype / panel_scope / resolved_via: which curated panel
              answered and how its population relates to target_celltype
            - panel_warning: Present when the panel is not the requested type
        A marker credited through a non-exact panel scores
        _NON_EXACT_PANEL_RELEVANCE rather than 1.0, and every row plus
        validation_stats carries panel_scope, so a widened validation is
        distinguishable from an exact one in the numbers and not only in prose.
        When no panel answers for target_celltype the dict carries ok=False, an
        error, and an EMPTY validated_motifs list - a failed validation is never
        shaped like a completed one.

        The honesty lives inside the payload. analysis_server.py only
        json.dumps this dict, so the MCP tool call is still recorded with
        ok=true at the envelope level; a caller has to read ok here.

    Example:
        >>> motifs = jaspar_scan(sequence)["motifs"]
        >>> result = validate_motifs(motifs, "myotome", "zebrafish")
        >>> print(result["summary"])
        "8 of 15 motifs are known myotome markers"
    """
    if not motifs:
        return {
            "ok": False,
            "error": "No motifs provided for validation",
            "validated_motifs": [],
        }

    # Get known markers for target cell type
    markers_info = get_known_markers(target_celltype, species)

    if "error" in markers_info:
        # Can't validate without a marker panel. Return no per-motif rows: a
        # list of N stubs is indistinguishable from a completed validation, and
        # that is exactly how run3 agents read it.
        return {
            "ok": False,
            "error": markers_info["error"],
            "validated_motifs": [],
            "n_motifs_submitted": len(motifs),
            "target_celltype": target_celltype,
            "requested_celltype": target_celltype,
            "nearest_celltypes": markers_info.get("nearest_celltypes", []),
            "available_celltypes": markers_info.get("available_celltypes", []),
            "note": (
                "Validation was NOT performed - no curated marker panel for "
                f"'{target_celltype}'. None of the {len(motifs)} submitted "
                "motifs was checked. Call get_known_markers with one of "
                "nearest_celltypes, or with a panel name from "
                "available_celltypes, and report the substitution and its "
                "scope. Do not re-send this call unchanged: it returns the "
                "same answer."
            ),
        }

    panel_celltype = markers_info["panel_celltype"]
    panel_scope = markers_info["panel_scope"]
    known_marker_relevance = (
        1.0 if panel_scope == "exact" else _NON_EXACT_PANEL_RELEVANCE
    )

    known_markers = set(_normalize_tf_name(m) for m in markers_info["markers"])
    expected_families = set(markers_info["tf_families"])

    # Validate each motif
    validated_motifs = []
    unexpected_motifs = []
    found_markers = set()

    for motif in motifs:
        tf_name = motif.get("tf_name", "Unknown")
        tf_family = motif.get("tf_family", "Unknown")

        # Check if this TF is a known marker. Exact equality, widened only
        # by the declared alias groups -- see TF_ALIAS_GROUPS.
        matched = _matching_markers(tf_name, known_markers)
        is_known_marker = bool(matched)

        # Check if family is expected
        is_expected_family = tf_family in expected_families

        # Calculate relevance score. A marker credited through a panel that is
        # not the requested population scores below 1.0, so the substitution is
        # visible to a consumer that reads only the numbers.
        if is_known_marker:
            relevance_score = known_marker_relevance
            # Record the MARKER that matched, not the scanned name, so
            # missing_expected stays honest across alias groups.
            found_markers.update(matched)
        elif is_expected_family:
            relevance_score = 0.5
        else:
            relevance_score = 0.1

        validated_motif = {
            "tf_name": tf_name,
            "tf_family": tf_family,
            "known_marker": is_known_marker,
            "expected_family": is_expected_family,
            "relevance_score": relevance_score,
            "panel_celltype": panel_celltype,
            "panel_scope": panel_scope,
        }

        # Add position info if present
        for key in ["start", "end", "strand", "score", "pvalue"]:
            if key in motif:
                validated_motif[key] = motif[key]

        if is_known_marker:
            validated_motif["evidence"] = markers_info["evidence"]
            # The PANEL, not the request: a heart panel validating a
            # cardiomyocyte target used to read as a cardiomyocyte validation.
            validated_motif["marker_for"] = [panel_celltype]
            validated_motifs.append(validated_motif)
        else:
            unexpected_motifs.append(validated_motif)

    # Find missing expected markers
    missing_expected = [
        m for m in markers_info["markers"]
        if _normalize_tf_name(m) not in found_markers
    ]

    # Compute statistics
    n_validated = len(validated_motifs)
    n_total = len(motifs)
    validation_rate = n_validated / n_total if n_total > 0 else 0

    # Summary
    summary = f"{n_validated} of {n_total} motifs are known {panel_celltype} markers"
    if _normalize_celltype(panel_celltype) != _normalize_celltype(target_celltype):
        summary += (
            f" (panel '{panel_celltype}' stood in for requested "
            f"'{target_celltype}': {_SCOPE_NOTES[panel_scope]})"
        )
    if missing_expected:
        summary += f". Missing expected: {', '.join(missing_expected[:5])}"
        if len(missing_expected) > 5:
            summary += f" (+{len(missing_expected) - 5} more)"

    # Query ZFIN for additional information (if enabled and available)
    zfin_info = None
    if query_zfin and species == "zebrafish":
        try:
            zfin_info = _query_zfin_markers(target_celltype)
        except Exception:
            zfin_info = {"note": "ZFIN query failed"}

    result = {
        "ok": True,
        "validated_motifs": validated_motifs,
        "unexpected_motifs": unexpected_motifs,
        "missing_expected": missing_expected,
        "target_celltype": target_celltype,
        "requested_celltype": target_celltype,
        "panel_celltype": panel_celltype,
        "panel_scope": panel_scope,
        "resolved_via": markers_info["resolved_via"],
        "species": markers_info["species"],
        "summary": summary,
        "validation_stats": {
            "n_validated": n_validated,
            "n_unexpected": len(unexpected_motifs),
            "n_total": n_total,
            "validation_rate": validation_rate,
            "n_missing_expected": len(missing_expected),
            "panel_celltype": panel_celltype,
            "panel_scope": panel_scope,
            "max_known_marker_relevance": known_marker_relevance,
        },
        "zfin_info": zfin_info,
    }

    if "warning" in markers_info:
        result["panel_warning"] = markers_info["warning"]

    return result


def _query_zfin_markers(
    celltype: str,
    timeout: int = 10,
) -> Dict[str, Any]:
    """
    Query ZFIN API for cell-type specific marker genes.

    Note: This is a simplified implementation. Full ZFIN API integration
    would require more sophisticated queries.
    """
    try:
        # ZFIN API endpoint for gene expression
        # This is a placeholder - actual ZFIN API requires different approach
        base_url = "https://zfin.org/action/marker/search"

        # For now, return placeholder
        return {
            "source": "ZFIN",
            "query": celltype,
            "note": "Direct ZFIN API integration pending. Using curated database.",
        }

    except Exception as e:
        return {
            "error": f"ZFIN query failed: {str(e)}",
        }


def compare_to_literature(
    tf_name: str,
    target_celltype: str,
    species: str = "zebrafish",
) -> Dict[str, Any]:
    """
    Get literature evidence for a TF's role in a cell type.

    Args:
        tf_name: Transcription factor name
        target_celltype: Cell type of interest
        species: Species name

    Returns:
        Dict with literature evidence and relevance assessment
    """
    # Simplified implementation - would integrate with PubMed/ZFIN in production
    markers_info = get_known_markers(target_celltype, species)
    if "error" in markers_info:
        return {
            "ok": False,
            "error": markers_info["error"],
            "tf_name": tf_name,
            "target_celltype": target_celltype,
            "nearest_celltypes": markers_info.get("nearest_celltypes", []),
        }

    known_markers = {_normalize_tf_name(m) for m in markers_info["markers"]}

    # Same guard as validate_motifs. Fixing only one of the two copies moves
    # the substring bug rather than removing it.
    is_known = bool(_matching_markers(tf_name, known_markers))

    result = {
        "ok": True,
        "tf_name": tf_name,
        "target_celltype": target_celltype,
        "panel_celltype": markers_info["panel_celltype"],
        "panel_scope": markers_info["panel_scope"],
        "is_known_marker": is_known,
        "evidence_source": markers_info["evidence"] if is_known else "No direct evidence",
        "expected_tf_families": markers_info.get("tf_families", []),
        "suggestion": "See ZFIN or relevant literature for detailed evidence" if is_known else
                     "Consider experimental validation for this TF",
    }

    if "warning" in markers_info:
        result["panel_warning"] = markers_info["warning"]

    return result


# =============================================================================
# TOOL SCHEMAS FOR ANTHROPIC API
# =============================================================================

MOTIF_VALIDATE_TOOL_SCHEMAS = [
    {
        "name": "validate_motifs",
        "description": (
            "Validate discovered TF motifs by cross-referencing with known cell-type "
            "marker databases (ZFIN for zebrafish). Checks whether motifs in a designed "
            "sequence correspond to known regulatory factors for the target cell type. "
            "Returns validation status and relevance scores for each motif."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "motifs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "tf_name": {"type": "string"},
                            "tf_family": {"type": "string"}
                        },
                        "required": ["tf_name"]
                    },
                    "description": "List of motifs from jaspar_scan or tfmodisco_discover"
                },
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type (e.g., 'myotome')"
                },
                "species": {
                    "type": "string",
                    "description": "Species name",
                    "default": "zebrafish",
                    "enum": ["zebrafish", "human", "mouse"]
                }
            },
            "required": ["motifs", "target_celltype"]
        }
    },
    {
        "name": "get_known_markers",
        "description": (
            "Get list of known marker transcription factors for a cell type. "
            "Returns TF names and families that are known to be active in the "
            "specified cell type based on literature and databases."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {
                    "type": "string",
                    "description": "Target cell type name"
                },
                "species": {
                    "type": "string",
                    "description": "Species name",
                    "default": "zebrafish"
                }
            },
            "required": ["target_celltype"]
        }
    }
]


# =============================================================================
# TOOL DISPATCHER
# =============================================================================

MOTIF_VALIDATE_TOOL_FUNCTIONS = {
    "validate_motifs": validate_motifs,
    "get_known_markers": get_known_markers,
    "compare_to_literature": compare_to_literature,
}


def handle_motif_validate_tool_call(
    tool_name: str,
    tool_input: Dict[str, Any]
) -> Dict[str, Any]:
    """Dispatch a motif validation tool call."""
    if tool_name not in MOTIF_VALIDATE_TOOL_FUNCTIONS:
        raise ValueError(
            f"Unknown tool: {tool_name}. "
            f"Available: {list(MOTIF_VALIDATE_TOOL_FUNCTIONS.keys())}"
        )

    try:
        return MOTIF_VALIDATE_TOOL_FUNCTIONS[tool_name](**tool_input)
    except Exception as e:
        return {
            "error": str(e),
            "tool_name": tool_name,
            "tool_input": tool_input,
        }
