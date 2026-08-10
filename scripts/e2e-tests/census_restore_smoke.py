"""Live smoke test for the restored Census tools (adversarial-review H-5).

`census_de_genes` and `census_validate_expression` were lost when PR #92 merged
into `census-integration` 69 seconds after that branch had already gone to main.
This script exercises both against the live CZ CELLxGENE Census, for human and
mouse, and records wall-clock latency (the MCP client idle timeout is 1800 s, so
latency is a correctness concern, not just a comfort one).

Run:
    source scripts/activate_grelu.sh .
    python scripts/e2e-tests/census_restore_smoke.py
"""

from __future__ import annotations

import json
import sys
import time
from typing import Any, Callable

from agenticcre.sdk.tools.census_tools import (
    census_browse,
    census_de_genes,
    census_validate_expression,
)

RESULTS: list[dict[str, Any]] = []


def run(label: str, fn: Callable[..., Any], **kwargs: Any) -> dict[str, Any] | None:
    print(f"\n{'=' * 74}\n{label}\n{'=' * 74}", flush=True)
    t0 = time.time()
    try:
        out = fn(**kwargs)
    except Exception as exc:  # noqa: BLE001 - smoke test reports, never raises
        dt = time.time() - t0
        print(f"[EXC  {dt:6.1f}s] {type(exc).__name__}: {str(exc)[:300]}", flush=True)
        RESULTS.append({"label": label, "status": "exception", "seconds": dt, "error": str(exc)[:300]})
        return None
    dt = time.time() - t0
    if isinstance(out, dict) and "error" in out:
        print(f"[FAIL {dt:6.1f}s] {out['error']}\n    {str(out.get('details'))[:300]}", flush=True)
        RESULTS.append({"label": label, "status": "error", "seconds": dt, "error": out["error"]})
        return None
    print(f"[ OK  {dt:6.1f}s]", flush=True)
    RESULTS.append({"label": label, "status": "ok", "seconds": dt})
    return out


def show_celltypes(res: dict[str, Any], limit: int = 5) -> None:
    rows = res.get("celltypes") or res.get("top_celltypes") or []
    print(f"    matches: {len(rows)}")
    for row in rows[:limit]:
        print(
            f"      - {str(row.get('cell_type'))!r:<38} n_cells={row.get('n_cells'):>9} "
            f"CL={row.get('cell_type_ontology_term_id')} stage={row.get('predominant_stage')}"
        )
    cov = res.get("coverage_summary") or {}
    if cov:
        print(
            f"    coverage: matched_fraction={cov.get('matched_fraction')} "
            f"stage_mix={cov.get('stage_mix')}"
        )


def show_markers(res: dict[str, Any], limit: int = 12) -> None:
    print(
        f"    method={res.get('method')} n_cells_used={res.get('n_cells_used')} "
        f"target={res.get('n_cells_target')} off={res.get('n_cells_off')} "
        f"subsampled={res.get('subsampled')}"
    )
    for gene in (res.get("top_genes") or [])[:limit]:
        print(
            f"      {gene.get('rank'):>3}. {str(gene.get('feature_name')):<14}"
            f" log2fc={gene.get('log2fc'):>7.2f} adj_p={gene.get('adj_pval'):.2e}"
            f"  {gene.get('feature_id')}"
        )


def main() -> int:
    # -- HUMAN -------------------------------------------------------------
    res = run(
        "H1. census_browse(human, heart, contains='cardiac muscle')",
        census_browse,
        organism="human",
        tissue="heart",
        contains="cardiac muscle",
        top_n=5,
    )
    if res:
        show_celltypes(res)

    res = run(
        "H2. census_de_genes(human, cardiac muscle cell) [RESTORED]",
        census_de_genes,
        target_celltype="cardiac muscle cell",
        organism="human",
        tissue="heart",
        n_genes=15,
        max_cells=4000,
    )
    if res:
        show_markers(res)

    # TNNT2/MYH7/NPPA/ACTC1 are canonical cardiomyocyte markers.
    # ALB is a hepatocyte marker included as a negative control.
    human_genes = {
        "ENSG00000118194": "TNNT2",
        "ENSG00000092054": "MYH7",
        "ENSG00000175206": "NPPA",
        "ENSG00000159251": "ACTC1",
        "ENSG00000163631": "ALB (neg ctrl)",
    }
    res = run(
        "H3. census_validate_expression(human, cardiac muscle cell) [RESTORED]",
        census_validate_expression,
        gene_ids=list(human_genes),
        target_celltype="cardiac muscle cell",
        organism="human",
        tissue="heart",
    )
    if res:
        print(f"    n_cells={res.get('n_cells')} found={res.get('n_genes_found')}/{res.get('n_genes_requested')}")
        for gene in res.get("genes") or []:
            name = human_genes.get(gene["feature_id"], gene.get("feature_name"))
            print(f"      {str(name):<18} mean={gene['mean']:>9.3f} var={gene['variance']:>11.3f}")
        if res.get("missing_gene_ids"):
            print(f"      missing: {res['missing_gene_ids']}")

    # -- MOUSE -------------------------------------------------------------
    res = run(
        "M1. census_browse(mouse, heart, contains='cardiac muscle')",
        census_browse,
        organism="mouse",
        tissue="heart",
        contains="cardiac muscle",
        top_n=5,
    )
    if res:
        show_celltypes(res)

    res = run(
        "M2. census_de_genes(mouse, cardiac muscle cell) [RESTORED]",
        census_de_genes,
        target_celltype="cardiac muscle cell",
        organism="mouse",
        tissue="heart",
        n_genes=15,
        max_cells=4000,
    )
    if res:
        show_markers(res)

    print(f"\n{'=' * 74}\nSUMMARY\n{'=' * 74}")
    for row in RESULTS:
        print(f"  [{row['status']:>9}] {row['seconds']:6.1f}s  {row['label']}")
    print(json.dumps(RESULTS, indent=2))
    return 0 if all(r["status"] == "ok" for r in RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
