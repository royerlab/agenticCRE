#!/usr/bin/env python3
"""
TF Cross-Reference Module — biological validation of enriched TF motifs.

Takes motif enrichment results (from motif_scanner.py) and cross-references
each TF against three evidence layers:

  1. Curated zebrafish TF-tissue database (instant, offline)
  2. ZFIN gene expression summaries (web fetch, zebrafish-specific)
  3. PubMed literature co-occurrence (NCBI E-utilities API)

Outputs an annotated report scoring each TF's biological relevance to the
target tissue type.

Usage:
    # Basic: annotate enrichment results for MHB target
    python tf_cross_reference.py \\
        --enrichment results/motif_scan/mhb_piglet/motif_enrichment.csv \\
        --target-tissue "midbrain hindbrain boundary" \\
        --output-dir results/motif_scan/mhb_piglet/

    # With web lookups enabled (slower but richer)
    python tf_cross_reference.py \\
        --enrichment results/motif_scan/mhb_piglet/motif_enrichment.csv \\
        --target-tissue "midbrain hindbrain boundary" \\
        --query-zfin --query-pubmed \\
        --output-dir results/motif_scan/mhb_piglet/

    # Top N motifs only
    python tf_cross_reference.py \\
        --enrichment enrichment.csv \\
        --target-tissue adaxial \\
        --top-n 15 --query-pubmed \\
        --output-dir results/motifs/adaxial/
"""

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.etree import ElementTree

import pandas as pd


# =============================================================================
# Curated Zebrafish TF-Tissue Database
# =============================================================================
# Mapping: Vierstra TF family → zebrafish gene names + known expression domains.
# Sources: ZFIN curated data, motif_celltype_eval.py, published literature.
# Coverage: DanioDecima cell types at 16hpf.

ZEBRAFISH_TF_DB = {
    # --- Sox family ---
    "Sox": {
        "genes": {
            "sox2":  {"zfin_id": "ZDB-GENE-001103-1", "tissues": ["neural tube", "brain", "eye", "MHB", "spinal cord"]},
            "sox3":  {"zfin_id": "ZDB-GENE-001004-1", "tissues": ["neural tube", "brain", "MHB", "spinal cord"]},
            "sox9a": {"zfin_id": "ZDB-GENE-001103-2", "tissues": ["neural crest", "cartilage", "brain"]},
            "sox9b": {"zfin_id": "ZDB-GENE-060825-62", "tissues": ["neural crest", "otic vesicle"]},
            "sox10": {"zfin_id": "ZDB-GENE-011207-1", "tissues": ["neural crest", "melanocyte", "glia"]},
            "sox17": {"zfin_id": "ZDB-GENE-991213-3", "tissues": ["endoderm", "gut"]},
            "sox19a":{"zfin_id": "ZDB-GENE-010608-2", "tissues": ["ubiquitous early", "neural tube"]},
            "sox19b":{"zfin_id": "ZDB-GENE-010608-1", "tissues": ["ubiquitous early"]},
        },
        "generic_tissues": ["neural tube", "brain", "eye", "neural crest", "endoderm"],
    },
    # --- Homeodomain ---
    "Homeodomain": {
        "genes": {
            "pax2a": {"zfin_id": "ZDB-GENE-990415-8",  "tissues": ["MHB", "eye", "pronephros", "otic vesicle"]},
            "pax6a": {"zfin_id": "ZDB-GENE-990415-200", "tissues": ["eye", "brain", "neural tube"]},
            "pax6b": {"zfin_id": "ZDB-GENE-020507-1",   "tissues": ["eye", "brain"]},
            "otx2a": {"zfin_id": "ZDB-GENE-990415-48",  "tissues": ["forebrain", "midbrain", "eye"]},
            "otx2b": {"zfin_id": "ZDB-GENE-030131-2780","tissues": ["forebrain", "midbrain"]},
            "en2a":  {"zfin_id": "ZDB-GENE-980526-526", "tissues": ["MHB", "cerebellum"]},
            "gbx2":  {"zfin_id": "ZDB-GENE-990415-59",  "tissues": ["MHB", "hindbrain"]},
            "six3a": {"zfin_id": "ZDB-GENE-980526-561", "tissues": ["forebrain", "eye", "lens"]},
            "six3b": {"zfin_id": "ZDB-GENE-030131-2779","tissues": ["forebrain", "eye"]},
            "rx3":   {"zfin_id": "ZDB-GENE-980604-1",   "tissues": ["eye", "forebrain"]},
            "vsx2":  {"zfin_id": "ZDB-GENE-030425-1",   "tissues": ["retina", "eye"]},
            "dlx2a": {"zfin_id": "ZDB-GENE-980526-234", "tissues": ["forebrain", "pharyngeal arch"]},
            "nkx2.5":{"zfin_id": "ZDB-GENE-980526-411", "tissues": ["heart"]},
        },
        "generic_tissues": ["brain", "eye", "neural tube", "MHB", "forebrain", "hindbrain"],
    },
    # --- bHLH ---
    "bHLH": {
        "genes": {
            "myod1": {"zfin_id": "ZDB-GENE-980526-561", "tissues": ["somite", "myotome", "adaxial"]},
            "myog":  {"zfin_id": "ZDB-GENE-990415-108", "tissues": ["somite", "myotome", "muscle"]},
            "myf5":  {"zfin_id": "ZDB-GENE-990415-107", "tissues": ["somite", "adaxial", "myotome"]},
            "neurod1":{"zfin_id": "ZDB-GENE-990415-165","tissues": ["brain", "neural tube", "retina"]},
            "neurog1":{"zfin_id": "ZDB-GENE-990415-164","tissues": ["neural tube", "brain"]},
            "ascl1a":{"zfin_id": "ZDB-GENE-000816-1",   "tissues": ["neural tube", "brain"]},
            "twist1a":{"zfin_id": "ZDB-GENE-000823-1",  "tissues": ["neural crest", "mesenchyme"]},
            "hand2": {"zfin_id": "ZDB-GENE-000511-1",   "tissues": ["heart", "lateral plate mesoderm"]},
            "her5":  {"zfin_id": "ZDB-GENE-990415-52",  "tissues": ["MHB", "neural tube"]},
            "atoh1a":{"zfin_id": "ZDB-GENE-030616-47",  "tissues": ["cerebellum", "hindbrain"]},
        },
        "generic_tissues": ["somite", "myotome", "neural tube", "brain", "heart"],
    },
    # --- MADS-box ---
    "MADS_box": {
        "genes": {
            "mef2ca":{"zfin_id": "ZDB-GENE-030131-4690","tissues": ["somite", "myotome", "heart", "muscle"]},
            "mef2aa":{"zfin_id": "ZDB-GENE-040426-857", "tissues": ["somite", "muscle"]},
            "mef2d": {"zfin_id": "ZDB-GENE-050913-78",  "tissues": ["somite", "muscle"]},
        },
        "generic_tissues": ["somite", "myotome", "heart", "muscle"],
    },
    # --- GATA ---
    "GATA": {
        "genes": {
            "gata1a":{"zfin_id": "ZDB-GENE-980536-268", "tissues": ["blood", "erythrocyte", "hematopoietic"]},
            "gata2a":{"zfin_id": "ZDB-GENE-990415-181", "tissues": ["blood", "hematopoietic", "endothelium"]},
            "gata3": {"zfin_id": "ZDB-GENE-990415-182", "tissues": ["pronephros", "neural"]},
            "gata4": {"zfin_id": "ZDB-GENE-980526-476", "tissues": ["heart", "endoderm"]},
            "gata5": {"zfin_id": "ZDB-GENE-990415-183", "tissues": ["heart", "endoderm"]},
            "gata6": {"zfin_id": "ZDB-GENE-050105-3",   "tissues": ["heart", "gut", "endoderm"]},
        },
        "generic_tissues": ["blood", "hematopoietic", "heart", "endoderm"],
    },
    # --- Forkhead ---
    "Forkhead": {
        "genes": {
            "foxa1": {"zfin_id": "ZDB-GENE-980526-332", "tissues": ["endoderm", "liver", "gut"]},
            "foxa2": {"zfin_id": "ZDB-GENE-980526-325", "tissues": ["notochord", "endoderm", "floor plate"]},
            "foxa3": {"zfin_id": "ZDB-GENE-980526-305", "tissues": ["endoderm", "gut", "liver"]},
            "foxd3": {"zfin_id": "ZDB-GENE-980526-143", "tissues": ["neural crest"]},
        },
        "generic_tissues": ["endoderm", "notochord", "neural crest", "liver"],
    },
    # --- T-box ---
    "T-box": {
        "genes": {
            "tbxta": {"zfin_id": "ZDB-GENE-980526-508", "tissues": ["notochord", "mesoderm"]},
            "tbx5a": {"zfin_id": "ZDB-GENE-000823-3",   "tissues": ["heart", "pectoral fin"]},
            "tbx6":  {"zfin_id": "ZDB-GENE-000823-2",   "tissues": ["somite", "tailbud"]},
            "tbx16": {"zfin_id": "ZDB-GENE-980526-509", "tissues": ["somite", "mesoderm"]},
        },
        "generic_tissues": ["notochord", "mesoderm", "heart", "somite"],
    },
    # --- ETS ---
    "Ets": {
        "genes": {
            "fli1a": {"zfin_id": "ZDB-GENE-980526-44",  "tissues": ["endothelium", "vasculature", "hematopoietic"]},
            "erg":   {"zfin_id": "ZDB-GENE-040426-2887", "tissues": ["endothelium", "vasculature"]},
            "spi1b": {"zfin_id": "ZDB-GENE-000616-3",   "tissues": ["myeloid", "hematopoietic"]},
            "etv2":  {"zfin_id": "ZDB-GENE-050309-3",   "tissues": ["endothelium", "vasculature"]},
        },
        "generic_tissues": ["endothelium", "vasculature", "hematopoietic"],
    },
    # --- Nuclear receptor ---
    "Nuclear_receptor": {
        "genes": {
            "nr2e3": {"zfin_id": "ZDB-GENE-030131-5955","tissues": ["retina", "photoreceptor"]},
            "rxraa": {"zfin_id": "ZDB-GENE-990415-183", "tissues": ["ubiquitous", "brain"]},
            "rara":  {"zfin_id": "ZDB-GENE-980526-267", "tissues": ["brain", "pharyngeal arch"]},
        },
        "generic_tissues": ["retina", "eye", "brain"],
    },
    # --- C2H2 zinc finger (generic / non-specific) ---
    "C2H2_ZF": {
        "genes": {},
        "generic_tissues": ["ubiquitous"],
        "note": "Large family of generic zinc finger TFs; most hits are non-specific FIMO background noise. Individual members (e.g., CTCF, KLF) can be tissue-specific but require per-gene resolution.",
    },
    # --- E2F ---
    "E2F": {
        "genes": {
            "e2f1": {"zfin_id": "ZDB-GENE-040426-2759", "tissues": ["proliferating cells", "ubiquitous"]},
        },
        "generic_tissues": ["proliferating cells"],
        "note": "Cell cycle regulators — enrichment reflects proliferative state, not tissue identity.",
    },
    # --- Rel / NF-kB ---
    "Rel": {
        "genes": {
            "nfkb1": {"zfin_id": "ZDB-GENE-030131-7800","tissues": ["immune cells", "ubiquitous"]},
            "rela":  {"zfin_id": "ZDB-GENE-030131-7797","tissues": ["immune cells", "ubiquitous"]},
        },
        "generic_tissues": ["immune cells"],
    },
}

# Aliases: map Vierstra tf_family names to our database keys
_FAMILY_ALIASES = {
    "Sox": "Sox",
    "Homeodomain": "Homeodomain",
    "Homeodomain+POU": "Homeodomain",
    "Homeodomain+Paired_box": "Homeodomain",
    "CUT+Homeodomain": "Homeodomain",
    "Paired_box": "Homeodomain",
    "bHLH": "bHLH",
    "MADS_box": "MADS_box",
    "MADS box": "MADS_box",
    "GATA": "GATA",
    "Forkhead": "Forkhead",
    "T-box": "T-box",
    "Ets": "Ets",
    "Nuclear_receptor": "Nuclear_receptor",
    "C2H2_ZF": "C2H2_ZF",
    "E2F": "E2F",
    "Rel": "Rel",
}

# Tissue aliases: map common names to DanioDecima celltype vocabulary
TISSUE_ALIASES = {
    "midbrain hindbrain boundary": ["MHB", "midbrain", "hindbrain", "cerebellum", "neural tube", "brain"],
    "MHB": ["MHB", "midbrain", "hindbrain", "cerebellum", "neural tube", "brain"],
    "adaxial": ["adaxial", "somite", "myotome", "muscle"],
    "notochord": ["notochord", "floor plate", "mesoderm"],
    "neural": ["neural tube", "brain", "spinal cord", "neuron"],
    "neuron": ["neural tube", "brain", "spinal cord", "neuron", "eye"],
    "hematopoietic": ["hematopoietic", "blood", "erythrocyte", "myeloid"],
    "endothelium": ["endothelium", "vasculature"],
    "heart": ["heart", "cardiac"],
    "eye": ["eye", "retina", "lens", "optic cup"],
    "LPM": ["lateral plate mesoderm", "heart", "blood", "hematopoietic"],
    "lateral plate mesoderm": ["lateral plate mesoderm", "heart", "blood", "hematopoietic"],
}


# =============================================================================
# Layer 1: Curated Database Lookup
# =============================================================================

def lookup_curated(
    tf_family: str,
    target_tissue: str,
) -> Dict[str, Any]:
    """
    Check curated database for TF family relevance to target tissue.

    Returns dict with: matched_genes, tissue_match, relevance_score, note
    """
    # Normalize family name
    db_key = _FAMILY_ALIASES.get(tf_family, tf_family)
    target_terms = _expand_tissue(target_tissue)

    if db_key not in ZEBRAFISH_TF_DB:
        return {
            "source": "curated",
            "family": tf_family,
            "matched_genes": [],
            "tissue_match": False,
            "relevance": "unknown",
            "score": 0.0,
            "note": f"TF family '{tf_family}' not in curated database",
        }

    entry = ZEBRAFISH_TF_DB[db_key]
    matched_genes = []

    for gene, info in entry.get("genes", {}).items():
        gene_tissues = [t.lower() for t in info.get("tissues", [])]
        overlap = set(gene_tissues) & set(target_terms)
        if overlap:
            matched_genes.append({
                "gene": gene,
                "zfin_id": info.get("zfin_id", ""),
                "expressed_in": info["tissues"],
                "matching_terms": list(overlap),
            })

    # Also check generic tissues
    generic = [t.lower() for t in entry.get("generic_tissues", [])]
    generic_match = bool(set(generic) & set(target_terms))

    if matched_genes:
        relevance = "high"
        score = 1.0
    elif generic_match:
        relevance = "moderate"
        score = 0.5
    elif "ubiquitous" in generic:
        relevance = "non-specific"
        score = 0.1
    else:
        relevance = "low"
        score = 0.0

    return {
        "source": "curated",
        "family": tf_family,
        "matched_genes": matched_genes,
        "tissue_match": bool(matched_genes) or generic_match,
        "relevance": relevance,
        "score": score,
        "note": entry.get("note", ""),
    }


def _expand_tissue(target_tissue: str) -> List[str]:
    """Expand a target tissue name into a list of related terms (lowercased)."""
    target_lower = target_tissue.lower().strip()
    terms = TISSUE_ALIASES.get(target_lower, [target_lower])
    return [t.lower() for t in terms]


# =============================================================================
# Layer 2: ZFIN Expression Lookup
# =============================================================================

def query_zfin_expression(
    zfin_id: str,
    timeout: float = 10.0,
) -> Optional[str]:
    """
    Fetch expression summary from a ZFIN gene page.

    Returns the "Is expressed in..." summary text, or None on failure.
    Uses the gene page at https://zfin.org/{zfin_id}.
    """
    url = f"https://zfin.org/{zfin_id}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "agenticCRE/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            html = resp.read().decode("utf-8", errors="replace")

        # Extract "Is expressed in..." summary
        # Pattern: "Is expressed in several structures, including X; Y; and Z."
        match = re.search(
            r"Is expressed in[^.]*?including\s+([^.]+)\.",
            html,
            re.IGNORECASE,
        )
        if match:
            return match.group(0)

        # Fallback: try "Is expressed in" without "including"
        match = re.search(r"Is expressed in\s+([^.]+)\.", html, re.IGNORECASE)
        if match:
            return match.group(0)

        return None
    except Exception as e:
        print(f"  ZFIN lookup failed for {zfin_id}: {e}", file=sys.stderr)
        return None


def query_zfin_for_family(
    tf_family: str,
    max_genes: int = 3,
    delay: float = 0.5,
) -> List[Dict[str, str]]:
    """
    Look up ZFIN expression summaries for top genes in a TF family.

    Returns list of {gene, zfin_id, expression_summary}.
    """
    db_key = _FAMILY_ALIASES.get(tf_family, tf_family)
    if db_key not in ZEBRAFISH_TF_DB:
        return []

    results = []
    genes = ZEBRAFISH_TF_DB[db_key].get("genes", {})

    for gene_name, info in list(genes.items())[:max_genes]:
        zfin_id = info.get("zfin_id", "")
        if not zfin_id:
            continue

        summary = query_zfin_expression(zfin_id)
        results.append({
            "gene": gene_name,
            "zfin_id": zfin_id,
            "expression_summary": summary or "No expression summary available",
        })
        time.sleep(delay)  # Be polite to ZFIN servers

    return results


# =============================================================================
# Layer 3: PubMed Literature Search
# =============================================================================

def query_pubmed(
    tf_name: str,
    target_tissue: str,
    max_results: int = 5,
    timeout: float = 10.0,
) -> Dict[str, Any]:
    """
    Search PubMed for papers co-mentioning TF and tissue in zebrafish.

    Uses NCBI E-utilities (public API, no key required for <3 req/sec).
    Returns: {query, total_hits, top_papers: [{pmid, title}]}
    """
    # Build query: TF + tissue + zebrafish
    query = f'("{tf_name}"[Title/Abstract]) AND ("{target_tissue}"[Title/Abstract]) AND (zebrafish[Title/Abstract] OR "Danio rerio"[Title/Abstract])'

    params = {
        "db": "pubmed",
        "term": query,
        "retmax": max_results,
        "retmode": "json",
        "sort": "relevance",
    }
    search_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urllib.parse.urlencode(params)

    try:
        req = urllib.request.Request(search_url, headers={"User-Agent": "agenticCRE/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        result = data.get("esearchresult", {})
        total = int(result.get("count", 0))
        pmids = result.get("idlist", [])

        papers = []
        if pmids:
            papers = _fetch_pubmed_titles(pmids, timeout=timeout)

        return {
            "query": query,
            "total_hits": total,
            "top_papers": papers,
        }

    except Exception as e:
        print(f"  PubMed search failed for '{tf_name}' + '{target_tissue}': {e}", file=sys.stderr)
        return {"query": query, "total_hits": 0, "top_papers": []}


def _fetch_pubmed_titles(
    pmids: List[str],
    timeout: float = 10.0,
) -> List[Dict[str, str]]:
    """Fetch titles for a list of PMIDs via E-utilities efetch."""
    params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
    }
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + urllib.parse.urlencode(params)

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "agenticCRE/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            xml_data = resp.read().decode("utf-8")

        root = ElementTree.fromstring(xml_data)
        papers = []
        for article in root.findall(".//PubmedArticle"):
            pmid_el = article.find(".//PMID")
            title_el = article.find(".//ArticleTitle")
            if pmid_el is not None and title_el is not None:
                papers.append({
                    "pmid": pmid_el.text,
                    "title": "".join(title_el.itertext()),
                })
        return papers
    except Exception:
        return [{"pmid": p, "title": "(title fetch failed)"} for p in pmids]


# =============================================================================
# Combined Cross-Reference
# =============================================================================

def cross_reference_tf(
    tf_family: str,
    tf_name: str,
    target_tissue: str,
    query_zfin: bool = False,
    query_pubmed_flag: bool = False,
) -> Dict[str, Any]:
    """
    Cross-reference a single TF against all evidence layers.

    Returns combined evidence dict with overall relevance score.
    """
    result = {
        "tf_family": tf_family,
        "tf_name": tf_name,
        "target_tissue": target_tissue,
        "evidence": {},
    }

    # Layer 1: Curated database (always)
    curated = lookup_curated(tf_family, target_tissue)
    result["evidence"]["curated"] = curated

    # Layer 2: ZFIN (optional)
    if query_zfin and curated["matched_genes"]:
        zfin_results = query_zfin_for_family(tf_family, max_genes=2)
        result["evidence"]["zfin"] = zfin_results

    # Layer 3: PubMed (optional)
    if query_pubmed_flag:
        pubmed = query_pubmed(tf_name, target_tissue)
        result["evidence"]["pubmed"] = pubmed

    # Compute overall score
    score = curated["score"]
    if query_pubmed_flag and result["evidence"].get("pubmed", {}).get("total_hits", 0) > 0:
        # Literature support boosts score
        n_papers = result["evidence"]["pubmed"]["total_hits"]
        score = min(1.0, score + 0.1 * min(n_papers, 5))

    result["overall_score"] = round(score, 2)
    result["relevance"] = (
        "high" if score >= 0.8
        else "moderate" if score >= 0.4
        else "low" if score >= 0.1
        else "unknown"
    )

    return result


# =============================================================================
# Batch Cross-Reference
# =============================================================================

def cross_reference_enrichment(
    enrichment_df: pd.DataFrame,
    target_tissue: str,
    top_n: int = 20,
    query_zfin: bool = False,
    query_pubmed_flag: bool = False,
) -> pd.DataFrame:
    """
    Cross-reference all enriched TFs from a motif enrichment table.

    Reads the output of motif_scanner.py's compute_enrichment() and
    annotates each TF with biological evidence.

    Returns annotated DataFrame with additional columns:
        relevance, overall_score, matched_genes, zfin_summary, pubmed_hits
    """
    if len(enrichment_df) == 0:
        return enrichment_df

    # De-duplicate by tf_family (many motifs per family)
    families_seen = set()
    xref_cache = {}

    # Take top N by FDR
    top = enrichment_df.head(top_n).copy()
    annotations = []

    for _, row in top.iterrows():
        tf_family = row["tf_family"]
        tf_name = row["tf_name"]

        # Cache by family to avoid redundant lookups
        cache_key = tf_family
        if cache_key not in xref_cache:
            print(f"  Cross-referencing: {tf_name} ({tf_family})", file=sys.stderr)
            xref = cross_reference_tf(
                tf_family=tf_family,
                tf_name=tf_name,
                target_tissue=target_tissue,
                query_zfin=query_zfin,
                query_pubmed_flag=query_pubmed_flag,
            )
            xref_cache[cache_key] = xref

            # Rate limit for web queries
            if query_pubmed_flag:
                time.sleep(0.4)

        xref = xref_cache[cache_key]
        curated = xref["evidence"]["curated"]

        # Format matched genes
        gene_list = [g["gene"] for g in curated["matched_genes"]]
        gene_str = ", ".join(gene_list) if gene_list else ""

        # Format ZFIN summaries
        zfin_str = ""
        if "zfin" in xref["evidence"]:
            summaries = [
                f"{r['gene']}: {r['expression_summary']}"
                for r in xref["evidence"]["zfin"]
                if r["expression_summary"] != "No expression summary available"
            ]
            zfin_str = " | ".join(summaries)

        # Format PubMed
        pubmed_hits = 0
        pubmed_str = ""
        if "pubmed" in xref["evidence"]:
            pubmed_hits = xref["evidence"]["pubmed"]["total_hits"]
            if xref["evidence"]["pubmed"]["top_papers"]:
                titles = [p["title"][:80] for p in xref["evidence"]["pubmed"]["top_papers"][:3]]
                pubmed_str = " | ".join(titles)

        annotations.append({
            "relevance": xref["relevance"],
            "overall_score": xref["overall_score"],
            "matched_genes": gene_str,
            "curated_note": curated.get("note", ""),
            "zfin_summary": zfin_str,
            "pubmed_hits": pubmed_hits,
            "pubmed_titles": pubmed_str,
        })

    ann_df = pd.DataFrame(annotations)
    result = pd.concat([top.reset_index(drop=True), ann_df], axis=1)
    return result


# =============================================================================
# Report Generation
# =============================================================================

def generate_xref_report(
    annotated_df: pd.DataFrame,
    target_tissue: str,
    output_dir: str,
) -> None:
    """Write cross-reference report files and print summary."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    # Save annotated CSV
    csv_path = out / "tf_cross_reference.csv"
    annotated_df.to_csv(csv_path, index=False)
    print(f"\nWrote annotated enrichment: {csv_path}", file=sys.stderr)

    # Print summary
    _print_xref_summary(annotated_df, target_tissue)


def _print_xref_summary(df: pd.DataFrame, target_tissue: str) -> None:
    """Print readable cross-reference summary to stdout."""
    print("\n" + "=" * 80)
    print(f"TF CROSS-REFERENCE REPORT — target: {target_tissue}")
    print("=" * 80)

    if len(df) == 0:
        print("No motifs to cross-reference.")
        return

    n_high = (df["relevance"] == "high").sum()
    n_mod = (df["relevance"] == "moderate").sum()
    n_low = (df["relevance"] == "low").sum()
    n_unk = (df["relevance"] == "unknown").sum()
    print(f"Relevance: {n_high} high, {n_mod} moderate, {n_low} low, {n_unk} unknown")

    print(f"\n{'TF Name':<25} {'Family':<18} {'Relevance':<12} {'Score':<7} {'Fold':<7} {'Matched Genes'}")
    print("-" * 80)

    for _, row in df.iterrows():
        fold_str = f"{row['fold_enrichment']:.1f}×" if pd.notna(row.get("fold_enrichment")) else "—"
        genes = row.get("matched_genes", "")[:40]
        marker = {"high": "+++", "moderate": "++", "low": "+", "unknown": "?", "non-specific": "~"}.get(row["relevance"], "?")
        print(
            f"{row['tf_name']:<25} {row['tf_family']:<18} {marker:<12} "
            f"{row['overall_score']:<7.2f} {fold_str:<7} {genes}"
        )

    # Highlight biologically significant findings
    high_relevant = df[df["relevance"] == "high"]
    if len(high_relevant) > 0:
        print(f"\nHighly relevant TF families for {target_tissue}:")
        for _, row in high_relevant.drop_duplicates("tf_family").iterrows():
            genes = row.get("matched_genes", "")
            print(f"  {row['tf_family']}: {genes}")
            if row.get("curated_note"):
                print(f"    Note: {row['curated_note']}")

    # PubMed summary if available
    has_pubmed = df["pubmed_hits"].sum() > 0 if "pubmed_hits" in df.columns else False
    if has_pubmed:
        print("\nPubMed literature support:")
        for _, row in df[df["pubmed_hits"] > 0].head(10).iterrows():
            print(f"  {row['tf_name']}: {row['pubmed_hits']} papers")
            if row.get("pubmed_titles"):
                for title in row["pubmed_titles"].split(" | ")[:2]:
                    print(f"    - {title}")

    print("=" * 80)


# =============================================================================
# CLI
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Cross-reference enriched TF motifs against biological databases",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic curated lookup
  %(prog)s --enrichment results/motif_scan/mhb_piglet/motif_enrichment.csv \\
      --target-tissue "midbrain hindbrain boundary" \\
      --output-dir results/motif_scan/mhb_piglet/

  # With ZFIN and PubMed web lookups
  %(prog)s --enrichment enrichment.csv --target-tissue adaxial \\
      --query-zfin --query-pubmed --output-dir results/motifs/adaxial/
""",
    )

    parser.add_argument(
        "--enrichment", type=str, required=True,
        help="Path to motif_enrichment.csv from motif_scanner.py",
    )
    parser.add_argument(
        "--target-tissue", type=str, required=True,
        help="Target tissue/celltype (e.g., 'midbrain hindbrain boundary', 'adaxial')",
    )
    parser.add_argument(
        "--output-dir", type=str, required=True,
        help="Directory for output files",
    )
    parser.add_argument(
        "--top-n", type=int, default=20,
        help="Number of top motifs to cross-reference (default: 20)",
    )
    parser.add_argument(
        "--query-zfin", action="store_true",
        help="Fetch expression summaries from ZFIN gene pages (slower)",
    )
    parser.add_argument(
        "--query-pubmed", action="store_true",
        help="Search PubMed for literature co-occurrence (slower)",
    )

    args = parser.parse_args()

    # Load enrichment data
    enrichment_df = pd.read_csv(args.enrichment)
    print(f"Loaded {len(enrichment_df)} motifs from {args.enrichment}", file=sys.stderr)

    # Run cross-reference
    print(f"Cross-referencing against: {args.target_tissue}", file=sys.stderr)
    annotated = cross_reference_enrichment(
        enrichment_df,
        target_tissue=args.target_tissue,
        top_n=args.top_n,
        query_zfin=args.query_zfin,
        query_pubmed_flag=args.query_pubmed,
    )

    # Generate report
    generate_xref_report(annotated, args.target_tissue, args.output_dir)


if __name__ == "__main__":
    main()
