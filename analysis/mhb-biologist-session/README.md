# MHB 16hpf biologist prescreen

Peak and candidate tables from a biologist-agent run targeting the midbrain-hindbrain
boundary (MHB) at 16hpf. The run produced the fixture data behind the UI dashboard demo in
`analysis/ui-dashboard-check/`.

Recovered from the `ui-redesign` worktree, where both tables were untracked. A
`find` across every worktree under `github_repos/` matched these two filenames in that one
directory only, so removing the worktree would have lost them.

## Committed tables

| File | Rows | What it holds |
|------|------|---------------|
| `mhb_peaks_filtered.csv` | 95 | ATAC peaks passing the MHB filter. Columns: `peak_id`, `chrom`, `start`, `end`, `peak_type`, `match_gene`, `linked_gene`, `nearest_gene`, `distance_to_tss`, `z_midbrain_hindbrain_boundary`, `max_z`, `top1_celltype`, `top1_z`, `tau`, `max_accessibility`, `length`. |
| `mhb_candidates_prescreen.csv` | 18 | The prescreened subset, plus the scored window (`mid`, `w_start`, `w_end`). |

Top row of both tables is peak `2-29983634-29984185`, an intergenic peak 7,491 bp from the
`en2b` TSS, `z_midbrain_hindbrain_boundary` 18.347, tau 0.921. `en2b` is a canonical MHB
marker, so the ranking is behaving.

`distance_to_tss` in the Zebrahub-Multiome V3 cache is unsigned. Do not read these values
as directional.

## Agent reports (not committed)

Two `biologist_report.json` files came with the run. They are agent run reports, so they
stay out of git under the public-repo rule. Both sit at:

```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/analysis/mhb-biologist-session/outputs/
```

| File | Size | md5 |
|------|------|-----|
| `biologist_report.json` | 42,216 B | `046da8152bccb6bcbc0f3a9060685c1f` |
| `_results_mhb_16hpf_biologist_session/biologist_report.json` | 28,133 B | `c7f76bbd6b0e3efff635335c0ee3bccb` |

They are different runs, not copies. The 42 KB report carries two keys the 28 KB one lacks,
`celltype_labels` and `de_genes_note`, so it is the later of the two. It records
`celltype: midbrain_hindbrain_boundary`, `timepoint: 16hpf`, 18 candidates, 10 DE genes.

## One finding worth keeping

The 42 KB report's `de_genes_note` records why its marker set is hand-supplied rather than
computed:

> MHB marker set: RNA de_analysis MCP tool was bugged (nonexistent 'celltype' column) and
> the gene-annotated h5ad is coarse pseudobulk (10 broad types, no MHB).

So the 10 DE genes in that report are canonical literature MHB markers, not tool output. Do
not cite them as a differential-expression result. Whether the `de_analysis` column bug is
still live in current code is unverified here; check before reusing that path.
