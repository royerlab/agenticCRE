#!/usr/bin/env python3
"""
Compute Celltype Similarity from a scRNA-seq atlas (i.e., Zebrahub)

This script:
1. Loads a scRNA-seq atlas (i.e., Zebrahub)
2. Extract the dimensionality reduction of the atlas (i.e., PCA, UMAP, etc.)
3. Compute the celltype vectors from the dimensionality reduction (i.e., the average of the cells in each celltype)
4. Computes pairwise similarity matrices between celltype vectors (cosine similarity)
5. Saves similarity matrices for use in loss functions

Output:
    data/similarities/celltype_embeddings_pca.csv - Celltype centroid vectors (PCA)
    data/similarities/celltype_similarity_cosine.csv - Pairwise cosine similarity matrix
    data/similarities/celltype_similarity_metadata.json - Metadata and validation results
"""
# conda environment: agenticCRE (or scanpy)
# import libraries
import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from sklearn.metrics.pairwise import cosine_similarity

# Add src to path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "src"))

from agenticcre.data.atlas_loader import load_atlas

# ==============================================================================
# Helper Functions
# ==============================================================================

def extract_dim_reduction(
    adata,
    method: str = "pca",
    n_components: Optional[int] = None
) -> Tuple[np.ndarray, List[str]]:
    """
    Extract dimensionality reduction embeddings from AnnData object.
    
    Args:
        adata: AnnData object with obsm containing embeddings
        method: Dimensionality reduction method ('pca', 'umap', 'tsne', 'scvi')
        n_components: Number of components to use (None = use all available)
    
    Returns:
        Tuple of (embedding_matrix, cell_ids)
    """
    # Map method names to obsm keys
    obsm_key_map = {
        "pca": ["X_pca", "pca"],
        "umap": ["X_umap", "umap"],
        "tsne": ["X_tsne", "tsne"],
        "scvi": ["X_scVI", "X_scvi", "scVI", "scvi"],
        "harmony": ["X_pca_harmony", "X_harmony"],
    }
    
    # Find the embedding
    possible_keys = obsm_key_map.get(method.lower(), [f"X_{method}", method])
    embedding = None
    used_key = None
    
    for key in possible_keys:
        if key in adata.obsm:
            embedding = adata.obsm[key]
            used_key = key
            break
    
    if embedding is None:
        available_keys = list(adata.obsm.keys())
        raise KeyError(
            f"Embedding '{method}' not found. "
            f"Available embeddings: {available_keys}"
        )
    
    # Limit components if specified
    if n_components is not None and embedding.shape[1] > n_components:
        embedding = embedding[:, :n_components]
    
    print(f"  Extracted {used_key}: {embedding.shape[0]} cells x {embedding.shape[1]} dimensions")
    
    return embedding, list(adata.obs_names)


def compute_celltype_centroids(
    dim_reduction: np.ndarray,
    cell_ids: List[str],
    celltype_labels: pd.Series,
    min_cells: int = 10
) -> pd.DataFrame:
    """
    Compute centroid vectors for each celltype by averaging cell embeddings.
    
    Args:
        dim_reduction (embedding matrix): Dimensionality reduction matrix (n_cells x n_dims)
        cell_ids (list): List of cell IDs matching embedding rows
        celltype_labels (Series): Series mapping cell IDs to celltype labels
        min_cells (int): Minimum cells required per celltype
    
    Returns:
        DataFrame with celltype centroids (n_celltypes x n_dims): DataFrame with celltype centroids (n_celltypes x n_dims)
    """
    # Create DataFrame for easier groupby operations
    dim_reduction_df = pd.DataFrame(
        dim_reduction,
        index=cell_ids,
        columns=[f"dim_{i}" for i in range(dim_reduction.shape[1])]
    )
    
    # Add celltype labels
    dim_reduction_df["celltype"] = celltype_labels.loc[dim_reduction_df.index].values
    
    # Group by celltype and compute mean
    celltype_counts = dim_reduction_df.groupby("celltype").size()
    valid_celltypes = celltype_counts[celltype_counts >= min_cells].index.tolist()
    
    # Filter to valid celltypes
    dim_reduction_df = dim_reduction_df[dim_reduction_df["celltype"].isin(valid_celltypes)]
    
    # Compute centroids
    centroids = dim_reduction_df.groupby("celltype").mean()
    
    print(f"  Computed centroids for {len(centroids)} celltypes")
    print(f"    (filtered out {len(celltype_counts) - len(valid_celltypes)} celltypes with < {min_cells} cells)")
    
    return centroids


def compute_cosine_similarity_matrix(centroids: pd.DataFrame) -> pd.DataFrame:
    """
    Compute pairwise cosine similarity between celltype centroids.
    
    Args:
        centroids: DataFrame with celltype centroid vectors (n_celltypes x n_dims)
    
    Returns:
        DataFrame with pairwise cosine similarities (n_celltypes x n_celltypes)
    """
    # Compute cosine similarity using sklearn
    similarity_matrix = cosine_similarity(centroids.values)
    
    # Convert to DataFrame
    similarity_df = pd.DataFrame(
        similarity_matrix,
        index=centroids.index,
        columns=centroids.index
    )
    
    return similarity_df


# ==============================================================================
# Biological Keyword Groups for Celltype Classification
# ==============================================================================

# Comprehensive keyword dictionary for zebrafish developmental biology
# Organized by germ layer and tissue system
CELLTYPE_KEYWORD_GROUPS = {
    # ECTODERM-derived
    "neural": {
        "keywords": [
            "neural", "neuron", "neuronal", "brain", "cns", "nervous",
            "forebrain", "midbrain", "hindbrain", "telencephalon", "diencephalon",
            "cerebellum", "spinal", "cord", "retina", "optic", "eye",
            "glia", "astrocyte", "oligodendrocyte", "radial_glia",
            "neural_crest", "neural_plate", "neurectoderm", "neuroepithelium",
        ],
        "germ_layer": "ectoderm",
        "description": "Neural/CNS-related celltypes"
    },
    "neural_crest": {
        "keywords": [
            "neural_crest", "crest", "pigment", "melanocyte", "iridophore",
            "xanthophore", "chromatophore", "cranial_neural_crest",
        ],
        "germ_layer": "ectoderm",
        "description": "Neural crest derivatives"
    },
    "epidermis": {
        "keywords": [
            "epiderm", "skin", "keratinocyte", "ionocyte", "mucous",
            "periderm", "enveloping_layer", "evl",
        ],
        "germ_layer": "ectoderm",
        "description": "Epidermal/skin celltypes"
    },
    
    # MESODERM-derived
    "muscle": {
        "keywords": [
            "muscle", "myotome", "somite", "paraxial", "myogenic",
            "myocyte", "myoblast", "skeletal_muscle", "slow_muscle", "fast_muscle",
            "adaxial", "muscle_pioneer", "myod", "myogenin",
        ],
        "germ_layer": "mesoderm",
        "description": "Muscle/somite-related celltypes"
    },
    "cardiac": {
        "keywords": [
            "heart", "cardiac", "cardiomyocyte", "atrium", "ventricle",
            "myocardium", "endocardium", "epicardium", "outflow_tract",
        ],
        "germ_layer": "mesoderm",
        "description": "Heart/cardiac celltypes"
    },
    "blood": {
        "keywords": [
            "blood", "hematopoietic", "erythro", "erythroid", "erythrocyte",
            "myeloid", "macrophage", "neutrophil", "granulocyte",
            "lymphocyte", "lymphoid", "immune", "leukocyte",
            "hsc", "hematopoietic_stem", "hemogenic", "icm",
            "primitive_hematopoietic", "definitive_hematopoietic",
        ],
        "germ_layer": "mesoderm",
        "description": "Blood/hematopoietic celltypes"
    },
    "vascular": {
        "keywords": [
            "endotheli", "vascular", "vessel", "artery", "vein", "capillary",
            "angioblast", "hemangioblast", "lymphatic",
        ],
        "germ_layer": "mesoderm",
        "description": "Vascular/endothelial celltypes"
    },
    "kidney": {
        "keywords": [
            "kidney", "nephro", "renal", "pronephro", "mesonephro",
            "podocyte", "tubul", "duct", "glomerulus",
        ],
        "germ_layer": "mesoderm",
        "description": "Kidney/nephric celltypes"
    },
    "mesenchyme": {
        "keywords": [
            "mesenchyme", "mesenchymal", "stromal", "fibroblast",
            "connective", "cartilage", "chondrocyte", "bone", "osteoblast",
            "fin", "pectoral", "lateral_plate", "lpm",
        ],
        "germ_layer": "mesoderm",
        "description": "Mesenchymal/connective tissue"
    },
    
    # ENDODERM-derived
    "endoderm": {
        "keywords": [
            "endoderm", "gut", "intestin", "liver", "hepato", "hepatocyte",
            "pancrea", "pharyn", "pharyngeal", "esophag", "stomach",
            "swim_bladder", "lung", "respiratory", "digestive",
            "foregut", "midgut", "hindgut", "yolk", "ysl",
        ],
        "germ_layer": "endoderm",
        "description": "Endoderm/gut-derived celltypes"
    },
    
    # SPECIALIZED / SENSORY
    "sensory": {
        "keywords": [
            "sensory", "otic", "ear", "lateral_line", "neuromast",
            "hair_cell", "olfactory", "taste", "mechanosensory",
        ],
        "germ_layer": "mixed",
        "description": "Sensory organ celltypes"
    },
    
    # PROGENITORS / STEM CELLS
    "progenitor": {
        "keywords": [
            "progenitor", "precursor", "stem", "blast", "immature",
            "proliferating", "cycling", "undifferentiated",
        ],
        "germ_layer": "mixed",
        "description": "Progenitor/stem cell populations"
    },
    
    # GERM CELLS
    "germline": {
        "keywords": [
            "germ", "primordial_germ", "pgc", "gonad", "ovary", "testis",
        ],
        "germ_layer": "germline",
        "description": "Germline/reproductive celltypes"
    },
    
    # NOTOCHORD (special mesoderm derivative)
    "notochord": {
        "keywords": [
            "notochord", "chordamesoderm", "axial",
        ],
        "germ_layer": "mesoderm",
        "description": "Notochord celltypes"
    },
}

# Expected relationships between groups (for validation)
# Groups from the same germ layer should be MORE similar than across germ layers
EXPECTED_HIGH_SIMILARITY = [
    # Within-germ-layer relationships (should have higher similarity)
    ("neural", "neural_crest"),  # both ectoderm-derived
    ("muscle", "cardiac"),  # both mesoderm-derived  
    ("blood", "vascular"),  # both mesoderm-derived, developmentally related
    ("muscle", "notochord"),  # both paraxial/axial mesoderm
]

EXPECTED_LOW_SIMILARITY = [
    # Across-germ-layer relationships (should have lower similarity)
    ("neural", "blood"),  # ectoderm vs mesoderm
    ("neural", "endoderm"),  # ectoderm vs endoderm
    ("muscle", "endoderm"),  # mesoderm vs endoderm
    ("blood", "epidermis"),  # mesoderm vs ectoderm
]


def group_celltypes_by_keywords(
    celltypes: List[str],
    keyword_groups: Dict = None,
    verbose: bool = True
) -> Dict[str, List[str]]:
    """
    Group celltypes based on keyword matching.
    
    Args:
        celltypes: List of celltype names from the atlas
        keyword_groups: Dictionary of keyword groups (uses default if None)
        verbose: Print grouping results
    
    Returns:
        Dictionary mapping group names to lists of matching celltypes
    """
    if keyword_groups is None:
        keyword_groups = CELLTYPE_KEYWORD_GROUPS
    
    grouped = {group_name: [] for group_name in keyword_groups}
    unassigned = []
    
    for ct in celltypes:
        ct_lower = ct.lower().replace(" ", "_").replace("-", "_")
        assigned = False
        
        for group_name, group_info in keyword_groups.items():
            keywords = group_info["keywords"]
            if any(kw in ct_lower for kw in keywords):
                grouped[group_name].append(ct)
                assigned = True
                break  # Assign to first matching group only
        
        if not assigned:
            unassigned.append(ct)
    
    # Remove empty groups
    grouped = {k: v for k, v in grouped.items() if len(v) > 0}
    
    if verbose:
        print("  Celltype grouping results:")
        for group_name, cts in sorted(grouped.items(), key=lambda x: -len(x[1])):
            print(f"    {group_name}: {len(cts)} celltypes")
        if unassigned:
            print(f"    [unassigned]: {len(unassigned)} celltypes")
            if len(unassigned) <= 10:
                for ct in unassigned:
                    print(f"      - {ct}")
    
    # Add unassigned to results
    if unassigned:
        grouped["_unassigned"] = unassigned
    
    return grouped


def validate_biological_relationships(
    similarity_df: pd.DataFrame,
    keyword_groups: Dict = None,
    within_group_threshold: float = 0.5,
    between_group_threshold: float = 0.5,
    verbose: bool = True
) -> Dict:
    """
    Validate that computed similarities match expected biological relationships.
    Uses keyword-based grouping to automatically detect related celltypes.
    
    Args:
        similarity_df (DataFrame): Pairwise similarity matrix
        keyword_groups (Dict): Custom keyword groups (uses default if None)
        within_group_threshold (float): Minimum similarity for within-group pairs
        between_group_threshold (float): Maximum similarity for between-group pairs
        verbose (bool): Print detailed results
    
    Returns:
        Validation results dictionary
    """
    results = {
        "validated": False,
        "celltype_groups": {},
        "within_group_stats": [],
        "between_group_stats": [],
        "checks": [],
    }
    
    celltypes = list(similarity_df.index)
    
    # Group celltypes by keywords
    if verbose:
        print()
    grouped = group_celltypes_by_keywords(celltypes, keyword_groups, verbose=verbose)
    results["celltype_groups"] = {k: v for k, v in grouped.items() if k != "_unassigned"}
    
    # Helper function to compute within-group statistics
    def compute_within_group_stats(group_name: str, group_celltypes: List[str]):
        """Compute mean similarity within a group."""
        if len(group_celltypes) < 2:
            return None
        
        similarities = []
        for i, ct1 in enumerate(group_celltypes):
            for ct2 in group_celltypes[i+1:]:
                if ct1 in similarity_df.index and ct2 in similarity_df.columns:
                    sim = similarity_df.loc[ct1, ct2]
                    similarities.append(float(sim))
        
        if not similarities:
            return None
        
        return {
            "group": group_name,
            "n_celltypes": len(group_celltypes),
            "n_pairs": len(similarities),
            "mean_similarity": float(np.mean(similarities)),
            "std_similarity": float(np.std(similarities)),
            "min_similarity": float(np.min(similarities)),
            "max_similarity": float(np.max(similarities)),
        }
    
    # Helper function to compute between-group statistics
    def compute_between_group_stats(
        group1_name: str, group1_celltypes: List[str],
        group2_name: str, group2_celltypes: List[str]
    ):
        """Compute mean similarity between two groups."""
        if len(group1_celltypes) == 0 or len(group2_celltypes) == 0:
            return None
        
        similarities = []
        for ct1 in group1_celltypes:
            for ct2 in group2_celltypes:
                if ct1 in similarity_df.index and ct2 in similarity_df.columns:
                    sim = similarity_df.loc[ct1, ct2]
                    similarities.append(float(sim))
        
        if not similarities:
            return None
        
        return {
            "group1": group1_name,
            "group2": group2_name,
            "n_pairs": len(similarities),
            "mean_similarity": float(np.mean(similarities)),
            "std_similarity": float(np.std(similarities)),
            "min_similarity": float(np.min(similarities)),
            "max_similarity": float(np.max(similarities)),
        }
    
    # Compute within-group statistics
    for group_name, group_cts in grouped.items():
        if group_name.startswith("_"):
            continue
        stats = compute_within_group_stats(group_name, group_cts)
        if stats:
            results["within_group_stats"].append(stats)
            
            # Add validation check
            passed = stats["mean_similarity"] > within_group_threshold
            results["checks"].append({
                "type": "within_group",
                "group": group_name,
                "mean_similarity": stats["mean_similarity"],
                "threshold": within_group_threshold,
                "passed": passed,
            })
    
    # Compute between-group statistics for expected low-similarity pairs
    group_names = [g for g in grouped.keys() if not g.startswith("_")]
    for i, g1 in enumerate(group_names):
        for g2 in group_names[i+1:]:
            stats = compute_between_group_stats(g1, grouped[g1], g2, grouped[g2])
            if stats:
                results["between_group_stats"].append(stats)
                
                # Check if this is an expected low-similarity pair (different germ layers)
                g1_layer = CELLTYPE_KEYWORD_GROUPS.get(g1, {}).get("germ_layer", "unknown")
                g2_layer = CELLTYPE_KEYWORD_GROUPS.get(g2, {}).get("germ_layer", "unknown")
                
                if g1_layer != g2_layer and g1_layer != "mixed" and g2_layer != "mixed":
                    # Different germ layers should have lower similarity
                    passed = stats["mean_similarity"] < between_group_threshold
                    results["checks"].append({
                        "type": "between_germ_layer",
                        "groups": f"{g1} ({g1_layer}) vs {g2} ({g2_layer})",
                        "mean_similarity": stats["mean_similarity"],
                        "threshold": between_group_threshold,
                        "passed": passed,
                    })
    
    # Summarize
    if len(results["checks"]) > 0:
        n_passed = sum(1 for c in results["checks"] if c["passed"])
        n_total = len(results["checks"])
        results["validated"] = True
        results["n_passed"] = n_passed
        results["n_total"] = n_total
        results["pass_rate"] = n_passed / n_total
    
    if verbose and results["within_group_stats"]:
        print()
        print("  Within-group similarity (should be HIGH):")
        for stats in sorted(results["within_group_stats"], 
                           key=lambda x: -x["mean_similarity"]):
            marker = "pass" if stats["mean_similarity"] > within_group_threshold else "FAIL"
            print(f"    [{marker}] {stats['group']}: "
                  f"mean={stats['mean_similarity']:.3f} "
                  f"(n={stats['n_celltypes']} celltypes, {stats['n_pairs']} pairs)")
    
    return results


def compute_similarity_statistics(similarity_df: pd.DataFrame) -> Dict:
    """
    Compute summary statistics for the similarity matrix.
    """
    # Get off-diagonal values
    mask = ~np.eye(len(similarity_df), dtype=bool)
    off_diag = similarity_df.values[mask]
    
    return {
        "n_celltypes": len(similarity_df),
        "n_pairwise": len(off_diag),
        "mean": float(np.mean(off_diag)),
        "median": float(np.median(off_diag)),
        "std": float(np.std(off_diag)),
        "min": float(np.min(off_diag)),
        "max": float(np.max(off_diag)),
        "q25": float(np.percentile(off_diag, 25)),
        "q75": float(np.percentile(off_diag, 75)),
    }


# ==============================================================================
# Main Script
# ==============================================================================

def main():
    # Parse arguments
    parser = argparse.ArgumentParser(
        description="Compute celltype similarity from scRNA-seq atlas embeddings"
    )
    parser.add_argument(
        "--atlas-path",
        type=str,
        default=None,
        help="Path to the scRNA-seq atlas (.h5ad file)"
    )
    parser.add_argument(
        "--method",
        type=str,
        default="pca",
        choices=["pca", "umap", "tsne", "scvi", "harmony"],
        help="Dimensionality reduction method to use"
    )
    parser.add_argument(
        "--n-components",
        type=int,
        default=50,
        help="Number of components to use (default: 50 for PCA)"
    )
    parser.add_argument(
        "--celltype-col",
        type=str,
        default=None,
        help="Column name for celltype annotations"
    )
    parser.add_argument(
        "--timepoint-col",
        type=str,
        default=None,
        help="Column name for timepoint annotations (optional)"
    )
    parser.add_argument(
        "--min-cells",
        type=int,
        default=10,
        help="Minimum cells per celltype to include"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="Output directory for similarity matrices"
    )
    args = parser.parse_args()
    
    print("=" * 70)
    print("CELLTYPE SIMILARITY COMPUTATION FROM DIMENSIONALITY REDUCTION")
    print("=" * 70)
    print()
    
    # ===========================================================================
    # Configuration
    # ===========================================================================
    
    # Paths
    DATA_DIR = project_root / "data"
    SIMILARITIES_DIR = Path(args.output_dir) if args.output_dir else DATA_DIR / "similarities"
    SIMILARITIES_DIR.mkdir(parents=True, exist_ok=True)
    
    # Default Zebrahub path (can be overridden by --atlas-path)
    ZEBRAHUB_RNA_PATH = Path(args.atlas_path) if args.atlas_path else Path(
        "/hpc/projects/data.science/yangjoon.kim/rnaquarium_gene_embedding_analysis/"
        "data/zebrahub_master.h5ad"
    )
    
    print("Configuration:")
    print(f"  Atlas path: {ZEBRAHUB_RNA_PATH}")
    print(f"  Method: {args.method}")
    print(f"  Components: {args.n_components}")
    print(f"  Min cells: {args.min_cells}")
    print(f"  Output dir: {SIMILARITIES_DIR}")
    print()
    
    # ===========================================================================
    # Step 1: Load Atlas Data
    # ===========================================================================
    
    print("Step 1: Loading scRNA-seq atlas...")
    print("-" * 70)
    
    try:
        adata = load_atlas(ZEBRAHUB_RNA_PATH, backed=False)
        print(f"  Loaded {adata.n_obs:,} cells x {adata.n_vars:,} genes")
        print()
        
        # Show available metadata
        print("  Available obs columns:")
        print(f"    {list(adata.obs.columns)}")
        print()
        
        # Show available embeddings
        print("  Available embeddings (obsm):")
        print(f"    {list(adata.obsm.keys())}")
        print()
        
    except Exception as e:
        print(f"  Failed to load atlas: {e}")
        sys.exit(1)
    
    # ===========================================================================
    # Step 2: Extract Dimensionality Reduction
    # ===========================================================================
    
    print(f"Step 2: Extracting {args.method.upper()} embeddings...")
    print("-" * 70)
    
    try:
        embedding, cell_ids = extract_dim_reduction(
            adata,
            method=args.method,
            n_components=args.n_components
        )
        print()
        
    except KeyError as e:
        print(f"  {e}")
        print()
        print("  Hint: You may need to compute the embedding first using scanpy:")
        print("    import scanpy as sc")
        print("    sc.pp.pca(adata, n_comps=50)")
        print("    sc.pp.neighbors(adata)")
        print("    sc.tl.umap(adata)")
        sys.exit(1)
    
    # ===========================================================================
    # Step 3: Identify Celltype and Timepoint Columns
    # ===========================================================================
    
    print("Step 3: Identifying metadata columns...")
    print("-" * 70)
    
    # Celltype column (default: 'celltype' for zebrahub_master.h5ad)
    celltype_col = args.celltype_col
    if celltype_col is None:
        # 'celltype' is the primary column in zebrahub_master.h5ad
        for col in ['celltype', 'cell_type', 'cluster', 'annotation', 
                    'zebrafish_anatomy_ontology_class_fine', 'cell_ontology_class']:
            if col in adata.obs.columns:
                celltype_col = col
                break
    
    if celltype_col is None or celltype_col not in adata.obs.columns:
        print(f"  Celltype column not found. Available: {list(adata.obs.columns)}")
        sys.exit(1)
    
    print(f"  Celltype column: {celltype_col}")
    print(f"    Unique celltypes: {adata.obs[celltype_col].nunique()}")
    
    # Timepoint column (optional)
    timepoint_col = args.timepoint_col
    if timepoint_col is None:
        for col in ['timepoint', 'stage', 'time', 'developmental_stage', 'hpf']:
            if col in adata.obs.columns:
                timepoint_col = col
                break
    
    if timepoint_col and timepoint_col in adata.obs.columns:
        print(f"  Timepoint column: {timepoint_col}")
        print(f"    Unique timepoints: {adata.obs[timepoint_col].nunique()}")
        
        # Create combined celltype+timepoint label
        adata.obs['celltype_timepoint'] = (
            adata.obs[celltype_col].astype(str) + "_" +
            adata.obs[timepoint_col].astype(str)
        )
        groupby_col = 'celltype_timepoint'
    else:
        print(f"  Timepoint column: None (will group by celltype only)")
        groupby_col = celltype_col
    
    print(f"  Grouping by: {groupby_col}")
    print(f"    Unique groups: {adata.obs[groupby_col].nunique()}")
    print()
    
    # ===========================================================================
    # Step 4: Compute Celltype Centroids
    # ===========================================================================
    
    print("Step 4: Computing celltype centroid vectors...")
    print("-" * 70)
    
    centroids = compute_celltype_centroids(
        embedding=embedding,
        cell_ids=cell_ids,
        celltype_labels=adata.obs[groupby_col],
        min_cells=args.min_cells
    )
    
    # Save centroids
    centroids_path = SIMILARITIES_DIR / f"celltype_embeddings_{args.method}.csv"
    centroids.to_csv(centroids_path)
    print(f"  Saved centroids to: {centroids_path}")
    print()
    
    # ===========================================================================
    # Step 5: Compute Pairwise Cosine Similarity
    # ===========================================================================
    
    print("Step 5: Computing pairwise cosine similarity...")
    print("-" * 70)
    
    similarity_df = compute_cosine_similarity_matrix(centroids)
    print(f"  Computed {len(similarity_df)} x {len(similarity_df)} similarity matrix")
    
    # Show example similarities
    print()
    print("  Example similarities:")
    sample_celltypes = list(similarity_df.index[:min(3, len(similarity_df))])
    for i, ct1 in enumerate(sample_celltypes):
        for ct2 in sample_celltypes[i+1:]:
            sim = similarity_df.loc[ct1, ct2]
            print(f"    {ct1} <-> {ct2}: {sim:.3f}")
    
    # Save similarity matrix
    similarity_path = SIMILARITIES_DIR / "celltype_similarity_cosine.csv"
    similarity_df.to_csv(similarity_path)
    print()
    print(f"  Saved similarity matrix to: {similarity_path}")
    print()
    
    # ===========================================================================
    # Step 6: Validate Biological Relationships
    # ===========================================================================
    
    print("Step 6: Validating biological relationships...")
    print("-" * 70)
    
    validation = validate_biological_relationships(similarity_df)
    
    if validation["validated"]:
        print(f"  Validation: {validation['n_passed']}/{validation['n_total']} checks passed "
              f"({validation['pass_rate']:.1%})")
        print()
        
        # Show detected groups
        if validation.get("within_group_stats"):
            print("  Detected celltype groups:")
            for stats in validation["within_group_stats"]:
                print(f"    {stats['group']}: {stats['n_celltypes']} celltypes, "
                      f"mean within-similarity: {stats['mean_similarity']:.3f}")
    else:
        print("  No validation checks could be performed")
    print()
    
    # ===========================================================================
    # Step 7: Compute Statistics
    # ===========================================================================
    
    print("Step 7: Computing similarity statistics...")
    print("-" * 70)
    
    stats = compute_similarity_statistics(similarity_df)
    
    print(f"  Celltypes: {stats['n_celltypes']}")
    print(f"  Pairwise comparisons: {stats['n_pairwise']}")
    print(f"  Mean similarity: {stats['mean']:.3f}")
    print(f"  Median similarity: {stats['median']:.3f}")
    print(f"  Std: {stats['std']:.3f}")
    print(f"  Range: [{stats['min']:.3f}, {stats['max']:.3f}]")
    print(f"  IQR: [{stats['q25']:.3f}, {stats['q75']:.3f}]")
    print()
    
    # ===========================================================================
    # Step 7b: Cross-validate with task_to_celltype_mapping.json
    # ===========================================================================

    print("Step 7b: Cross-validating with Decima task mapping...")
    print("-" * 70)

    task_mapping_path = DATA_DIR / "task_to_celltype_mapping.json"
    if task_mapping_path.exists():
        with open(task_mapping_path) as f:
            task_mapping = json.load(f)

        # Extract unique celltype names from task mapping
        task_celltypes = set()
        for task_info in task_mapping.values():
            task_celltypes.add(task_info["celltype"])

        # Extract celltype names from similarity matrix
        sim_celltypes = set(similarity_df.index)

        # Report matches and mismatches
        matched = task_celltypes & sim_celltypes
        in_tasks_not_sim = task_celltypes - sim_celltypes
        in_sim_not_tasks = sim_celltypes - task_celltypes

        print(f"  Task mapping celltypes: {len(task_celltypes)}")
        print(f"  Similarity matrix celltypes: {len(sim_celltypes)}")
        print(f"  Matched: {len(matched)}")
        print()

        if in_tasks_not_sim:
            print(f"  WARNING: {len(in_tasks_not_sim)} celltypes in task mapping but NOT in similarity matrix:")
            for ct in sorted(in_tasks_not_sim):
                print(f"    - {ct}")
            print()
            print("  These celltypes will use default similarity (0.5) in SimilarityWeightedLoss.")
            print("  Consider adding them to the atlas or adjusting the celltype column.")
            print()

        if in_sim_not_tasks:
            print(f"  INFO: {len(in_sim_not_tasks)} celltypes in similarity matrix but not in task mapping")
            print(f"    (This is expected if the atlas has more celltypes than the model)")
            print()

        if not in_tasks_not_sim:
            print(f"  All {len(task_celltypes)} Decima task celltypes found in similarity matrix")
            print()

        # Save cross-validation results
        cross_validation = {
            "task_mapping_path": str(task_mapping_path),
            "n_task_celltypes": len(task_celltypes),
            "n_sim_celltypes": len(sim_celltypes),
            "n_matched": len(matched),
            "in_tasks_not_sim": sorted(list(in_tasks_not_sim)),
            "in_sim_not_tasks": sorted(list(in_sim_not_tasks)),
            "all_tasks_covered": len(in_tasks_not_sim) == 0,
        }
    else:
        print(f"  WARNING: Task mapping not found at {task_mapping_path}")
        print(f"  Skipping cross-validation.")
        cross_validation = {"skipped": True, "reason": "task_mapping_not_found"}
    print()

    # ===========================================================================
    # Step 8: Save Metadata
    # ===========================================================================
    
    print("Step 8: Saving metadata...")
    print("-" * 70)
    
    metadata = {
        "atlas_path": str(ZEBRAHUB_RNA_PATH),
        "n_cells": int(adata.n_obs),
        "n_genes": int(adata.n_vars),
        "embedding_method": args.method,
        "n_components": args.n_components,
        "celltype_column": celltype_col,
        "timepoint_column": timepoint_col,
        "groupby_column": groupby_col,
        "min_cells": args.min_cells,
        "n_celltypes": len(centroids),
        "similarity_method": "cosine",
        "statistics": stats,
        "validation": validation,
        "cross_validation": cross_validation,
        "output_files": {
            "centroids": str(centroids_path),
            "similarity_matrix": str(similarity_path),
        }
    }
    
    metadata_path = SIMILARITIES_DIR / "celltype_similarity_metadata.json"
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)
    
    print(f"  Saved metadata to: {metadata_path}")
    print()
    
    # ===========================================================================
    # Summary
    # ===========================================================================
    
    print("=" * 70)
    print("SIMILARITY COMPUTATION COMPLETE")
    print("=" * 70)
    print()
    print("Generated files:")
    print(f"  1. {centroids_path}")
    print(f"     -> Celltype centroid vectors ({args.method.upper()} embeddings)")
    print(f"  2. {similarity_path}")
    print(f"     -> Pairwise cosine similarity matrix")
    print(f"  3. {metadata_path}")
    print(f"     -> Metadata and validation results")
    print()
    print("Next steps:")
    print("  1. Review similarity matrix for biological plausibility")
    print("  2. Use similarity matrix in loss functions for CRE design")
    print("  3. Optionally compute similarity with different embeddings (--method umap)")
    print()


if __name__ == "__main__":
    main()
