# CODA/Malinois Model Integration Plan

## Summary

Integrate the CODA/Malinois model (from boda2 repository) into agenticCRE as a new tool module. This enables human MPRA-based sequence-to-function predictions for K562, HepG2, and SKNSH cell lines, complementing the zebrafish-focused Decima tools.

**Branch**: `CODA-model` (new worktree)

---

## Key Technical Details

### CODA/Malinois Model Specs
- **Input**: 600bp (200bp element + 200bp MPRA flanks on each side)
- **Output**: 3 activity values [K562, HepG2, SKNSH]
- **Architecture**: BassetBranched CNN
- **Checkpoint**: `gs://tewhey-public-data/CODA_resources/malinois_artifacts__20211113_021200__287348.tar.gz` (~50MB)
- **Performance**: Pearson r = 0.88-0.91 on held-out test sets

### Loading Pattern (from tutorial)
```python
import boda
model = boda.common.utils.load_model(malinois_path)
flank_builder = boda.common.utils.FlankBuilder(left_flank, right_flank)
prepped_seq = flank_builder(sequence_tensor.cuda())
predictions = model(prepped_seq)  # [batch, 3]
```

---

## Files to Create

### 1. Core Class: `src/agenticcre/tools/coda_tools.py`

```python
class CODATools:
    CELL_TYPES = ["K562", "HepG2", "SKNSH"]

    def __init__(self, artifact_path=None, device='cuda')
    def predict_activity(self, sequence: str) -> Dict[str, float]
    def optimize_sequence(self, target_celltype, start_sequence=None, ...) -> Dict
```

Key implementation details:
- Use `boda.common.utils.load_model()` for checkpoint loading
- Use `FlankBuilder` with `MPRA_UPSTREAM`/`MPRA_DOWNSTREAM` constants
- Support reverse complement averaging for robust predictions
- Singleton pattern with lazy loading (matching Decima)

### 2. SDK Wrappers: `src/agenticcre/sdk/tools/coda_tools.py`

**Tools to implement (core scope):**

| Tool | Description |
|------|-------------|
| `coda_predict` | Predict activity for a 200bp sequence |
| `coda_list_celltypes` | List available cell types (K562, HepG2, SKNSH) |
| `coda_optimize` | Optimize sequence using FastSeqProp + MinGapEnergy |

*Note: Hybrid CODA + Decima workflow deferred to future phase.*

**Return format (matching Decima pattern):**
```python
# coda_predict returns:
{
    "K562": 3.2, "HepG2": 1.1, "SKNSH": 0.8,
    "mean": 1.7, "max": 3.2, "min": 0.8,
    "specificity": 1.5  # max - mean_of_others
}

# coda_optimize returns:
{
    "best_sequence": "ATCG...",
    "best_score": -1.5,  # MinGap energy (lower = more specific)
    "target_activity": 3.2,
    "off_target_max": 1.7,
    "specificity_gap": 1.5,
    "history": [...],
    "output_csv": "path/to/history.csv"
}
```

### 3. Registry Update: `src/agenticcre/sdk/tools/registry.py`

Add `register_coda_tools()` method and call it in `register_all_tools()`.

### 4. Checkpoint Script: `scripts/download_coda_checkpoint.sh`

Download and cache checkpoint to `/hpc/scratch/group.data.science/yang-joon.kim/coda/`.

### 5. Cross-Species Test: `scripts/test_cross_species_transfer.py`

Test script to validate CODA designs with Decima across species.

### 6. Test Files

- `tests/unit/test_coda_tools.py` - Unit tests with mocks
- `tests/fixtures/tool_responses/coda_predict/default.json` - Mock responses

---

## Files to Modify

| File | Change |
|------|--------|
| `src/agenticcre/sdk/tools/registry.py` | Add `register_coda_tools()` |
| `tests/config.py` | Add CODA tools to GPU_TOOLS set |
| `CLAUDE.md` | Document CODA tools and env vars |

---

## Implementation Steps

### Step 0: Save plan to docs/
Copy this plan to `docs/coda_implementation.md` for reference.

### Step 1: Create branch and worktree
```bash
git branch CODA-model main
git worktree add ../agenticCRE-CODA-model CODA-model
```

### Step 2: Download checkpoint
- Download from GCS to `/hpc/scratch/group.data.science/yang-joon.kim/coda/`
- Set `CODA_ARTIFACT_PATH` environment variable

### Step 3: Implement core class (`src/agenticcre/tools/coda_tools.py`)
- Model loading with `boda.common.utils.load_model()`
- FlankBuilder setup with MPRA constants
- `predict_activity()` with RC averaging
- `optimize_sequence()` wrapping FastSeqProp + MinGapEnergy

### Step 4: Implement SDK wrappers (`src/agenticcre/sdk/tools/coda_tools.py`)
- Singleton pattern with `get_coda_tools_instance()`
- Tool functions: `coda_predict`, `coda_list_celltypes`, `coda_optimize`
- Tool schemas for Anthropic API
- `CODA_TOOL_FUNCTIONS` and `CODA_TOOL_SCHEMAS` exports

### Step 5: Update registry
- Add `register_coda_tools()` method
- Update `register_all_tools()` to include CODA

### Step 6: Write tests
- Unit tests with mocks in `tests/unit/test_coda_tools.py`
- Test fixtures in `tests/fixtures/tool_responses/coda_predict/`
- Update `tests/config.py` with CODA tools

### Step 7: Cross-species transfer test
- Create `scripts/test_cross_species_transfer.py`
- Design HepG2-specific sequences with CODA
- Design SKNSH-specific sequences with CODA
- Validate with Decima on zebrafish hepatocyte/neural cell types
- Compare specificity scores across species

### Step 8: Document
- Update CLAUDE.md with CODA environment setup
- Add example usage
- Document cross-species workflow

---

## Verification Plan

### 1. Unit Tests (mocked)
```bash
TEST_MODE=fast pytest tests/unit/test_coda_tools.py -v
```

### 2. Integration Test (GPU required)
```bash
# In SLURM job or interactive GPU session
python -c "
from agenticcre.sdk.tools.coda_tools import coda_predict, coda_list_celltypes
print(coda_list_celltypes())
result = coda_predict('ATCG' * 50)
print(result)
"
```

### 3. Optimization Test
```bash
python -c "
from agenticcre.sdk.tools.coda_tools import coda_optimize
result = coda_optimize(target_celltype='K562', n_steps=10)
print(f'Best specificity gap: {result[\"specificity_gap\"]:.3f}')
"
```

### 4. Registry Integration
```bash
python -c "
from agenticcre.sdk.tools.registry import get_available_tools
tools = get_available_tools()
assert 'coda_predict' in tools
assert 'coda_optimize' in tools
print('CODA tools registered successfully')
"
```

---

## Cross-Species Transfer Test (Key Validation)

### Motivation
CODA/Malinois is trained on **human** MPRA data (K562, HepG2, SKNSH).
Decima is trained on **zebrafish** scRNA-seq + ATAC-seq data.

**Question**: Can we design promoters with CODA (human) and validate with Decima (zebrafish)? This tests cross-species regulatory grammar transfer.

### Cell Type Mappings

| CODA (Human) | Decima (Zebrafish) | Timepoints |
|--------------|-------------------|------------|
| HepG2 (Liver) | hepatocyte, liver | 2dpf, 5dpf, 10dpf |
| SKNSH (Neuron) | neural, neuron, neural_crest | 2dpf, 5dpf, 10dpf |

### Test Protocol

1. **Design with CODA (Human Model)**: Optimize sequences for HepG2 or SKNSH specificity
   ```python
   # Design liver-specific sequences
   liver_result = coda_optimize(target_celltype='HepG2', n_steps=100)
   coda_liver_sequence = liver_result['best_sequence']

   # Verify CODA specificity
   coda_predict(coda_liver_sequence)  # Should show high HepG2, low K562/SKNSH

   # Design neuron-specific sequences
   neuron_result = coda_optimize(target_celltype='SKNSH', n_steps=100)
   coda_neuron_sequence = neuron_result['best_sequence']

   # Verify CODA specificity
   coda_predict(coda_neuron_sequence)  # Should show high SKNSH, low K562/HepG2
   ```

2. **Validate with Decima (Zebrafish Model)**: Test if CODA designs transfer to zebrafish
   ```python
   # For liver-specific CODA designs → test in zebrafish hepatocytes
   decima_predict(coda_liver_sequence)
   decima_filter_tasks('hepatocyte', '5dpf')  # Get hepatocyte task indices
   # Check: Does the sequence show hepatocyte-specific activity in zebrafish?

   # For neuron-specific CODA designs → test in zebrafish neurons
   decima_predict(coda_neuron_sequence)
   decima_filter_tasks('neural', '5dpf')  # Get neural task indices
   # Check: Does the sequence show neural-specific activity in zebrafish?
   ```

3. **Compare**: Check if CODA (human) specificity translates to Decima (zebrafish)
   - Does HepG2-specific → hepatocyte-specific?
   - Does SKNSH-specific → neural-specific?
   - This tests conservation of regulatory grammar across species

### Expected Outcomes

- **Strong transfer**: Conserved TF binding motifs (e.g., HNF4A for liver, neuronal bHLH) should transfer across species
- **Weak transfer**: Species-specific regulatory elements won't transfer
- **Practical value**: Identify which design strategies are portable vs. species-specific

### Test Script Location
Create `scripts/test_cross_species_transfer.py` for systematic evaluation.

---

## Environment Variables

```bash
# Add to environment setup
export CODA_ARTIFACT_PATH="/hpc/scratch/group.data.science/yang-joon.kim/coda/malinois_artifacts__20211113_021200__287348.tar.gz"
export CODA_CACHE_DIR="/hpc/scratch/group.data.science/yang-joon.kim/coda/"
```

---

## Future Work (Deferred)

Once core CODA tools are working, consider:
1. `coda_compare_to_decima` - Compare predictions between models
2. Hybrid optimization using both models in loss function
3. Cross-validation workflows (design with CODA, validate with Decima)

---

## Open Questions (Resolved)

1. **Checkpoint location**: `/hpc/scratch/group.data.science/yang-joon.kim/coda/`
2. **Import path**: Add boda2 to sys.path at runtime
3. **Optimization**: Use boda's FastSeqProp + MinGapEnergy directly
4. **Testing strategy**: Cross-species transfer (CODA human → Decima zebrafish) with liver/neuron mappings
