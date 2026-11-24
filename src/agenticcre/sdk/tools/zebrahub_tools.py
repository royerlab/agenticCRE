"""Expression-only queries of the published Zebrahub CELLxGENE Discover collection."""

from functools import wraps
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlparse

import requests
from agenticcre.paths import data_dir

COLLECTION_ID = "051dcb93-8464-4f9a-86e5-6db84a90e425"
COLLECTION_URL = (
    f"https://api.cellxgene.cziscience.com/curation/v1/collections/{COLLECTION_ID}"
)
LABEL = "zebrafish_anatomy_ontology_class"


def _datasets():
    response = requests.get(COLLECTION_URL, timeout=30)
    response.raise_for_status()
    return response.json()["datasets"]


def _asset_path(asset):
    """Publish a complete, version-specific download atomically."""
    url = asset["url"]
    filename = Path(urlparse(url).path).name
    cache = data_dir() / "zebrahub"
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / filename
    size = asset["filesize"]
    if path.is_file() and path.stat().st_size == size:
        return path
    with NamedTemporaryFile(dir=cache, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            with requests.get(url, stream=True, timeout=(15, 120)) as response:
                response.raise_for_status()
                for chunk in response.iter_content(1024 * 1024):
                    handle.write(chunk)
            handle.flush()
            if handle.tell() != size:
                raise IOError(f"Incomplete Zebrahub download: expected {size} bytes")
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    return path


def _tool_errors(function):
    @wraps(function)
    def run(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (ValueError, OSError, KeyError, ImportError, requests.RequestException) as exc:
            return {"error": str(exc)}

    return run


@_tool_errors
def zebrahub_list_datasets():
    """List all public stage, lineage and full-atlas selectors."""
    return {
        "data_source": "CELLxGENE Discover",
        "collection_id": COLLECTION_ID,
        "datasets": [
            {
                "dataset_id": d["dataset_id"],
                "title": d["title"],
                "cell_count": d.get("cell_count"),
            }
            for d in _datasets()
        ],
    }


def _open(dataset, timepoint):
    import anndata as ad

    records = _datasets()
    selector = dataset or f"zf_atlas_{timepoint or 'full'}_v4_release"
    record = next((d for d in records if selector in (d["title"], d["dataset_id"])), None)
    if record is None:
        raise ValueError(f"Unknown dataset {selector!r}. Use zebrahub_list_datasets.")
    asset = next((a for a in record["assets"] if a["filetype"].upper() == "H5AD"), None)
    if asset is None:
        raise ValueError(f"No public H5AD for {selector}")
    info = {
        "data_source": "CELLxGENE Discover",
        "collection_id": COLLECTION_ID,
        "dataset_id": record["dataset_id"],
        "dataset_version_id": record.get("dataset_version_id"),
        "dataset_title": record["title"],
        "asset_url": asset["url"],
        "timepoint": timepoint,
    }
    return ad.read_h5ad(_asset_path(asset), backed="r"), info


def _labels(adata, timepoint):
    for column in ("annotation", LABEL, "cell_type"):
        if column in adata.obs and adata.obs[column].notna().any():
            labels = adata.obs[column]
            break
    else:
        raise ValueError("Dataset has no anatomical or cell-type annotation")
    if timepoint is not None:
        labels = labels.where(adata.obs["timepoint"] == timepoint)
    if not labels.notna().any():
        raise ValueError(f"No annotated cells for stage {timepoint!r} in this dataset")
    return labels


def _counts(labels):
    return {str(k): int(v) for k, v in labels.value_counts().items() if v}


@_tool_errors
def zebrahub_list_celltypes(timepoint=None, dataset=None):
    """List observed anatomical labels and their cell counts."""
    adata, info = _open(dataset, timepoint)
    try:
        labels = _labels(adata, timepoint)
        counts = _counts(labels)
        return {
            **info,
            "celltype_col": labels.name,
            "celltypes": sorted(counts),
            "cell_type_counts": counts,
        }
    finally:
        adata.file.close()


@_tool_errors
def zebrahub_de_genes(
    target_celltype,
    off_target_celltypes=None,
    timepoint=None,
    top_n=10,
    max_cells=1000,
    dataset=None,
):
    """Compare an annotated anatomical label against named controls or other cells."""
    import anndata as ad
    import numpy as np
    import scanpy as sc

    if not 4 <= max_cells <= 50000 or not 1 <= top_n <= 1000:
        raise ValueError("Use max_cells between 4 and 50000 and top_n between 1 and 1000")
    adata, info = _open(dataset, timepoint)
    try:
        labels = _labels(adata, timepoint)
        observed = _counts(labels)
        if target_celltype not in observed:
            raise ValueError(
                f"Unknown target {target_celltype!r}. Available labels: {sorted(observed)}"
            )
        controls = (
            set(observed) - {target_celltype}
            if off_target_celltypes is None
            else set(off_target_celltypes)
        )
        if not controls or target_celltype in controls or controls - observed.keys():
            raise ValueError(
                f"Choose distinct observed control labels from {sorted(observed)}"
            )
        target = np.flatnonzero(labels == target_celltype)
        background = np.flatnonzero(labels.isin(controls))
        n_target = min(len(target), max(max_cells // 2, max_cells - len(background)))
        if off_target_celltypes is not None:
            n_target = min(n_target, max_cells - len(controls))
        n_off = min(len(background), max_cells - n_target)
        if min(n_target, n_off) < 2:
            raise ValueError("Wilcoxon DE requires at least two observed cells per group")
        rng = np.random.default_rng(0)
        if off_target_celltypes is not None and n_off < len(background):
            # Reserve a cell per requested control before sampling the rest.
            reserved = [
                rng.choice(np.flatnonzero(labels == name)) for name in sorted(controls)
            ]
            pool = np.setdiff1d(background, reserved)
            off_rows = np.concatenate(
                [reserved, rng.choice(pool, n_off - len(reserved), replace=False)]
            )
        else:
            off_rows = rng.choice(background, n_off, replace=False)
        rows = np.sort(np.concatenate([rng.choice(target, n_target, replace=False), off_rows]))
        # Discover's raw matrix contains counts, and may have a different gene axis from X.
        if adata.raw is None:
            raise ValueError("Published H5AD lacks the raw RNA counts required for DE")
        sample = ad.AnnData(
            adata.raw.X[rows], obs=labels.iloc[rows].to_frame(), var=adata.raw.var.copy()
        )
    finally:
        adata.file.close()
    sample.obs["contrast"] = np.where(
        sample.obs[labels.name] == target_celltype, "target", "off"
    )
    sc.pp.normalize_total(sample, target_sum=10000)
    sc.pp.log1p(sample)
    sc.tl.rank_genes_groups(
        sample,
        "contrast",
        groups=["target"],
        reference="off",
        method="wilcoxon",
        tie_correct=True,
        n_genes=top_n,
    )
    ranked = sc.get.rank_genes_groups_df(sample, group="target")
    genes = [
        {
            "feature_id": row.names,
            "feature_name": str(sample.var.at[row.names, "feature_name"]),
            "log2fc": float(row.logfoldchanges),
            "adj_pval": float(row.pvals_adj),
        }
        for row in ranked.itertuples()
    ]
    return {
        **info,
        "celltype_col": labels.name,
        "target_celltype": target_celltype,
        "off_target_celltypes": sorted(controls),
        "cell_type_counts": _counts(sample.obs[labels.name]),
        "n_cells_target": n_target,
        "n_cells_off": n_off,
        "n_cells_used": sample.n_obs,
        "method": "wilcoxon",
        "top_genes": genes,
    }
