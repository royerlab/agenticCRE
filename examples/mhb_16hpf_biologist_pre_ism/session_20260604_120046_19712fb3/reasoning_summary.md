# Reasoning review — run summary
_Session dir:_ `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/logs/zebrafish_mhb_16hpf_pre_ism/session_20260604_120046_19712fb3`

**Roles inspected:** biologist
**Total gradable tool calls:** 15
**Reasoning visibility:** 15 direct + 0 inherited via tight-loop = **15/15** (100% gradeable)

> **Visibility ≠ scientific performance.** This stat only measures what fraction of tool calls carry a recorded rationale that a human rater can grade. Actual output quality is assessed via the role's structured report (`interpretation_report.json`, `qc_report.json`, etc.) — see the **Scientific output** section below.
_(Bash / Read / Write / Edit excluded from grading; pass `--include-bash` to keep them.)_

## Scientific output (independent of reasoning visibility)

_What the agent actually produced on disk — present/absent and key structural signals from each role's report. Visibility is about traceability of reasoning; this section is about the scientific work product itself._

- ✓ `biologist_report.json` — 18 candidates with provenance
- ✗ `ml_prediction_report.json` — (missing)
- ✗ `interpretation_report.json` — (missing)
- ✗ `qc_report.json` — (missing)
- ✓ `master_report.{json,md}` — json + md both present (paper-ready narrative)

## Per-role reasoning visibility

| Role | Gradable | Direct | Inherited | Effective | Genuine gap |
|---|---:|---:|---:|---:|---:|
| `biologist` | 15 | 15 | 0 | 15 (100%) | 0 |

## Tool distribution per role

### `biologist`

- `extract_promoters` — 8
- `de_analysis` — 2
- `atlas_search` — 1
- `list_available_celltypes` — 1
- `atac_check_availability` — 1
- `peaks_from_de_genes` — 1
- `get_tss_coordinates` — 1

## Reasoning length (characters)

| Role | n | min | median | mean | max |
|---|---:|---:|---:|---:|---:|
| `biologist` | 15 | 103 | 251 | 277 | 514 |

## Genuine gaps — calls without reasoning AND not in a tight loop

_None — every uncovered call has reasoning attached (remaining gaps are all inherited via tight-loop)._

