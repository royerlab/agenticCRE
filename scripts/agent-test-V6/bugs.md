# AgenticCRE V6 Test - Bug Tracking

## Bug Template

```
### Bug #N: [Short Title]

- **Date**: YYYY-MM-DD
- **Severity**: Easy | Hard
- **Status**: Open | Fixed | Deferred
- **Description**: [What happened]
- **Logs**: [Relevant log snippets or file paths]
- **Resolution**: [How it was fixed, or why deferred]
```

---

## Bugs

### Bug #1: Decima Checkpoint Loading Fails - 'NoneType' object has no attribute 'startswith'

- **Date**: 2026-02-01
- **Severity**: Hard
- **Status**: FIXED
- **Description**: All Decima-related tools fail with `'NoneType' object has no attribute 'startswith'` error when trying to load the model checkpoint. Affected tools: `decima_list_celltypes`, `get_similarity_weights`, `decima_optimize`, `decima_predict`.
- **Root Cause**: The error originates from `diskcache/core.py` in the `genomepy` library's cache initialization. The cache database can become corrupted when multiple cluster jobs access it concurrently.
- **Resolution**: Set custom cache directory via environment variables in `submit_batch.sh`:
  ```bash
  export XDG_CACHE_HOME="/hpc/mydata/yang-joon.kim/cache"
  export GENOMEPY_CACHE_DIR="/hpc/mydata/yang-joon.kim/cache/genomepy/agent_test_v6"
  ```
  This isolates the cache for each job and prevents corruption.

---

### Bug #2: Job Cancelled Due to Time Limit (4 hours)

- **Date**: 2026-02-01
- **Severity**: Easy
- **Status**: Open
- **Description**: Job 27104371 was cancelled at 05:05:41 due to 4-hour time limit. The job had completed multi_init_optimize (2.4 hours) and similarity_optimize, but was cancelled during decima_optimize (random start).
- **Impact**: Partial results obtained. multi_init_optimize completed successfully with best score 0.0112 (six3b promoter).
- **Resolution**: For future runs:
  1. Increase time limit to 8 hours (`--time=8:00:00`)
  2. Or reduce max_iterations in multi_init_optimize
  3. Or use SLURM offloading for GPU-intensive tools

---

### Bug #3: Parallel decima_optimize Causes GPU Slowdown (~11 min/iter vs ~3.5 min/iter)

- **Date**: 2026-02-02
- **Severity**: Hard
- **Status**: Open (workaround: use single-gene strategy)
- **Description**: Job 27149407 ran at ~11 min/iteration (vs expected ~3.5 min/iteration) when the agent ran two parallel `decima_optimize` calls on rx1 and rx3 promoters simultaneously.
- **Root Causes Identified**:
  1. **Sequential Tool Execution** - SDK's `client.py` (lines 789-886) executes tool calls sequentially via `for tool_block in tool_use_blocks`, not in parallel
  2. **GPU Memory Contention** - No explicit `torch.cuda.synchronize()` or `.empty_cache()` between calls
  3. **Shared Model Singleton** - Global `_tools_instance` in `decima_tools.py` shares one GPU model instance
  4. **No CUDA Sync in Predictions** - `zebrafish_decima_tools.py` predict_activity() lacks synchronization
- **Workaround**: Modify design goal to use only 1 gene (single-gene strategy) to avoid parallel optimizations
- **Future Fix**: Add parallel tool execution support in `client.py`, GPU memory cleanup in `decima_tools.py`

---

## Notes

- **Easy Fix**: Import errors, path issues, parameter typos - fix and re-run
- **Hard Fix**: API issues, model behavior, permissions - ask user before proceeding
