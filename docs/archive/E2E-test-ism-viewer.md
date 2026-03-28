# Multi-Seed ISM Viewer Integration Plan

## Context

PR #46 (merged) added parallel seed architecture: `decima_optimize_seeds` submits N SLURM GPU jobs simultaneously from a CPU coordinator. PRs #31 and #35 (merged) added the ISM viewer — a Rich-based terminal UI that polls optimization CSVs and renders live DNA sequence evolution, metrics sparklines, and mutation logs.

**Problem**: The ISM viewer (`StreamingUI`) only supports a single `ISMViewer` instance. When parallel seeds run, there's no way to watch all N seeds evolving simultaneously. Additionally, `decima_optimize_seeds` doesn't return CSV paths in its results, and the auto-generated CSV paths are unpredictable.

**Goal**: Wire multi-seed ISM viewing into the StreamingUI so users can watch all parallel seeds evolving live in the terminal during `decima_optimize_seeds` runs.

## Branch Strategy

Work on a **new feature branch from main** (not the `manual-run` worktree). Create worktree `agenticCRE-ism-multi` on branch `ism-multi-viewer`. PR #46 changes are already on main.

## Changes

### 1. `decima_optimize_seeds` — generate predictable CSV paths

**File**: `src/agenticcre/mcp/optimization_server.py` (lines 219-297)

Currently, `decima_optimize_seeds_mcp()` passes through `output_csv` only if the user explicitly provides it in the seed config. Auto-generated CSVs end up with unpredictable timestamps.

**Changes**:
- Before building seed coroutines, generate deterministic CSV paths for each seed:
  ```python
  slurm_output_dir = os.environ.get("AGENTICCRE_SLURM_OUTPUT_DIR", ".")
  for i, seed in enumerate(seeds):
      if "output_csv" not in seed:
          seed_args["output_csv"] = os.path.join(
              slurm_output_dir,
              f"seed_{i}_{target_celltype}_{timestamp}_optimization.csv"
          )
  ```
- Include `output_csv` in each seed's result dict (line ~272, add alongside `best_sequence`, `final_score`, etc.)
- Add `csv_paths` list to the summary return value

### 2. `ISMViewer` — add compact rendering mode

**File**: `src/agenticcre/cli/ism_viewer.py`

The full `render()` output (200bp sequence + metrics + mutation log + sparkline) is too tall for N viewers stacked vertically. Add a compact mode.

**Changes**:
- Add `compact: bool = False` parameter to `__init__`
- Add `label: str = ""` parameter for seed identification
- Add `render_compact() -> Panel` method:
  - Single panel with: label, round number, sparkline, current specificity, trend arrow
  - ~3 lines tall (vs ~20+ for full render)
- Modify `render()` to include the label in the header when set

### 3. `StreamingUI` — multi-viewer support

**File**: `src/agenticcre/cli/stream.py`

Replace single `_ism_viewer` / `_ism_csv_path` with multi-viewer support.

**Changes**:

**a) State (lines 96-98)**:
```python
# Replace:
self._ism_csv_path: Optional[str] = None
self._ism_viewer = None

# With:
self._ism_viewers: Dict[str, "ISMViewer"] = {}  # label -> viewer
self._ism_lead_label: Optional[str] = None  # which seed to show expanded
```

**b) `_check_for_ism_csv()` (lines 226-251)**:
- Handle two cases:
  1. **Single tool** (`decima_optimize`): result has `"output_csv"` string — create one viewer with label "ISM"
  2. **Multi-seed tool** (`decima_optimize_seeds`): result has `"csv_paths"` list — create N viewers with labels "Seed 0", "Seed 1", etc.
- Remove the `not self._ism_viewer` guard (allow adding viewers over time)

**c) Polling (line 164)**:
```python
# Replace:
if self._ism_viewer:
    self._ism_viewer.poll_once()

# With:
for viewer in self._ism_viewers.values():
    viewer.poll_once()
```

**d) `_render()` (lines 312-314)**:
- If single viewer: show full render (current behavior)
- If multiple viewers: show the best-performing seed in full render, all others in compact mode
- "Best" = highest current specificity (checked each render cycle)

### 4. Timeout handling for SLURM queue wait

**File**: `src/agenticcre/cli/ism_viewer.py` (line 609)

**Changes**:
- Add `initial_timeout: float = 300.0` parameter to `__init__` (5 min for SLURM queue)
- Add `stale_timeout: float = 60.0` parameter (after data starts flowing)
- In `run_standalone()`: use `initial_timeout` before any data, `stale_timeout` after first round arrives
- In `poll_once()`: make missing-file handling a no-op (already works, just returns `[]`)

### 5. Tool event detail for `decima_optimize_seeds`

**File**: `src/agenticcre/cli/stream.py` (lines 383-391)

Add a detail line for the seeds tool:
```python
elif event.bare_name == "decima_optimize_seeds":
    n_seeds = len(event.tool_input.get("seeds", []))
    target = event.tool_input.get("target_celltype", "?")
    detail.append(f"{n_seeds} seeds, target={target}", style="dim")
```

## Files to Modify

| File | Change |
|------|--------|
| `src/agenticcre/mcp/optimization_server.py` | Add `decima_optimize_seeds` tool + generate CSV paths, include in results |
| `src/agenticcre/cli/ism_viewer.py` | Add `compact`, `label`, `initial_timeout` params; `render_compact()` |
| `src/agenticcre/cli/stream.py` | Multi-viewer dict, multi-seed CSV detection, stacked render |

## Verification

1. **Unit test**: Create `tests/unit/test_ism_multi_viewer.py` — test ISMViewer compact render, multi-viewer state management
2. **Manual test on login node**: Run `python -m agenticcre.cli stream "Design MHB enhancer with 3 seeds"` — verify viewers appear and poll (CSVs won't exist yet, should show "Waiting for data...")
3. **E2E on SLURM**: Submit `run_mhb_e2e.sh` with StreamingUI integration — verify live seed progress during parallel SLURM jobs
4. **Backward compat**: Single `decima_optimize` call still shows one full ISM viewer (no regression)
