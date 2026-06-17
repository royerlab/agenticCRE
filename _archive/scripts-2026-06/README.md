# Archived scripts — 2026-06 (preprint cleanup)

Dev-only / one-off / superseded scripts moved out of `scripts/` during the
2026-06 preprint-readiness cleanup. Preserved here (not deleted) for history;
none are part of the paper-reproduction pipeline.

| Item | Why archived |
|------|--------------|
| `inspection/` | Ad-hoc MCP/optimization debug + diagnose scripts (`diagnose_mcp*.py`, `debug_optimization.py`, `verify_ebfp_fix.py`). One referenced the retired `get_all_specialists()`. |
| `verify/` | `check_m{0-4}_*.sh` milestone-verification shells tied to the retired M-milestone process. |
| `analysis/` | Cross-experiment one-offs (mostly muscle-promoter); superseded by the promoted `analysis/<theme>/` bundles. |
| `e2e-tests/` | Smoke / UX / demo runners (dev tooling, not reproduction). One referenced the deprecated `coda_optimize`. |
| `run-ISM-_vendored_from_main/` | A vendored copy of `comp_bio_tools.py` explicitly marked "delete after rebase onto main". |
| `plot_coda_bending.py` | Publication helper for the **deprecated** CODA/Malinois bending diagnostic. |
| `mhb_design_fixed_v2.sh` | Salvaged one-off SLURM design template. |
| `generate_slides_*.py` | One-off PPTX generators (dated 2026-03/04). |

The reproduction pipeline that remains in `scripts/` (run-ISM, pareto_master_mhb,
peaks_parts_list, evaluation, motif_scan, m6_canonical, no-harness-benchmark,
slurm, utils, …) is documented via `docs/research/` and the manuscript.
