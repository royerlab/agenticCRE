"""
Gene-to-cell-type lookup utilities.

Provides reverse-index from gene names to target cell types by combining
two curated data sources:

1. KNOWN_MARKERS (motif_validate_tools.py) - cell-type-level marker lists
2. celltype_tissue_groups_refined.json - tissue-group-level marker lists

No GPU required; safe to import anywhere.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Lazy-loaded caches (populated on first call)
# ---------------------------------------------------------------------------
_GENE_TO_CELLTYPE: Optional[Dict[str, str]] = None
_CELLTYPE_TO_MARKERS: Optional[Dict[str, List[str]]] = None
_CELLTYPE_TO_GROUP: Optional[Dict[str, str]] = None
_GROUP_DATA: Optional[dict] = None

_DATA_DIR = Path(__file__).resolve().parents[3] / "data"
_TISSUE_GROUPS_PATH = _DATA_DIR / "celltype_tissue_groups_refined.json"


def _normalize_celltype(name: str) -> str:
    """Canonical form: lowercase, underscores for spaces."""
    return name.lower().strip().replace(" ", "_")


def _load_known_markers() -> Dict[str, Dict]:
    """Import KNOWN_MARKERS from motif_validate_tools (no GPU needed)."""
    from agenticcre.sdk.tools.motif_validate_tools import KNOWN_MARKERS
    return KNOWN_MARKERS.get("zebrafish", {})


def _load_tissue_groups() -> dict:
    """Load tissue groups JSON."""
    global _GROUP_DATA
    if _GROUP_DATA is None:
        with open(_TISSUE_GROUPS_PATH) as f:
            _GROUP_DATA = json.load(f)
    return _GROUP_DATA


def _build_indices() -> None:
    """Build all reverse-index caches once."""
    global _GENE_TO_CELLTYPE, _CELLTYPE_TO_MARKERS, _CELLTYPE_TO_GROUP

    if _GENE_TO_CELLTYPE is not None:
        return

    _GENE_TO_CELLTYPE = {}
    _CELLTYPE_TO_MARKERS = {}
    _CELLTYPE_TO_GROUP = {}

    # --- Source 1: KNOWN_MARKERS (most specific) --------------------------
    known = _load_known_markers()
    for ct_key, info in known.items():
        ct_norm = _normalize_celltype(ct_key)
        markers = [m.lower() for m in info.get("markers", [])]
        _CELLTYPE_TO_MARKERS[ct_norm] = markers
        for gene in markers:
            # First writer wins → KNOWN_MARKERS takes priority
            if gene not in _GENE_TO_CELLTYPE:
                _GENE_TO_CELLTYPE[gene] = ct_norm

    # --- Source 2: tissue groups JSON (group-level) -----------------------
    data = _load_tissue_groups()
    for group_key, group in data.get("tissue_groups", {}).items():
        group_name = group.get("name", group_key)
        group_markers = [m.lower() for m in group.get("key_markers", [])]

        # Map each celltype in this group to the group name
        for ct in group.get("celltypes", []):
            ct_norm = _normalize_celltype(ct)
            _CELLTYPE_TO_GROUP[ct_norm] = group_key

        # Add group-level markers as gene→celltype (lower priority)
        # Use the first celltype in the group as the representative
        celltypes_in_group = group.get("celltypes", [])
        if celltypes_in_group:
            representative = _normalize_celltype(celltypes_in_group[0])
            for gene in group_markers:
                if gene not in _GENE_TO_CELLTYPE:
                    _GENE_TO_CELLTYPE[gene] = representative


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def lookup_target_celltype(gene_name: str) -> Optional[str]:
    """
    Auto-detect the target cell type for a gene.

    Searches KNOWN_MARKERS first (cell-type level), then tissue group
    key_markers (group level).

    Args:
        gene_name: Gene symbol (case-insensitive), e.g. "tbxta", "myod1"

    Returns:
        Normalized cell type name (underscored) or None if not found.
        E.g. "notochord", "myotome", "neural_crest"
    """
    _build_indices()
    return _GENE_TO_CELLTYPE.get(gene_name.lower())


def get_marker_genes(celltype: str) -> List[str]:
    """
    Get known marker genes for a cell type.

    Args:
        celltype: Cell type name (spaces or underscores accepted)

    Returns:
        List of gene symbols, or empty list if cell type unknown.
    """
    _build_indices()
    ct_norm = _normalize_celltype(celltype)
    return list(_CELLTYPE_TO_MARKERS.get(ct_norm, []))


def get_tissue_group(celltype: str) -> Optional[str]:
    """
    Get the tissue group name for a cell type.

    Args:
        celltype: Cell type name (spaces or underscores accepted)

    Returns:
        Tissue group key (e.g. "notochord", "neural", "skeletal_muscle")
        or None if not found.
    """
    _build_indices()
    ct_norm = _normalize_celltype(celltype)
    return _CELLTYPE_TO_GROUP.get(ct_norm)


def get_tissue_group_info(group_key: str) -> Optional[dict]:
    """
    Get full info for a tissue group.

    Returns the dict from celltype_tissue_groups_refined.json including
    name, germ_layer, key_markers, celltypes, etc.
    """
    data = _load_tissue_groups()
    return data.get("tissue_groups", {}).get(group_key)


def list_known_celltypes() -> List[str]:
    """Return all cell types that have known marker genes."""
    _build_indices()
    return sorted(_CELLTYPE_TO_MARKERS.keys())
