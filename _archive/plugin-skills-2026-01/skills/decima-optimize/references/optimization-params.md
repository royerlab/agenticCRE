# Optimization Parameters Reference

Detailed guide for tuning Decima optimization parameters.

## Parameter Overview

| Parameter | Type | Default | Range | Description |
|-----------|------|---------|-------|-------------|
| `target_celltype` | string | required | - | Target cell type name |
| `start_sequence` | string | random | - | Starting DNA sequence |
| `timepoint` | string | "16hpf" | 10-24hpf | Developmental timepoint |
| `element_length` | int | 200 | 50-500 | Length for random sequence |
| `max_iterations` | int | 50 | 1-500 | Maximum optimization rounds |
| `cargo_seq` | string | "" | - | Optional cargo sequence |
| `early_stopping_patience` | int | 10 | 1-50 | Rounds without improvement |
| `min_improvement` | float | 0.001 | 0-0.1 | Minimum improvement threshold |

## Parameter Details

### `target_celltype`

The cell type to optimize for. Use `decima-list-celltypes` to see available options.

**Examples:**
- `"myotome"` - Muscle tissue
- `"neural_crest"` - Neural crest cells
- `"notochord"` - Notochord

**Tips:**
- Use exact names from the cell type list
- Partial matches work (e.g., "myo" matches "myotome")
- Check task count with `decima-filter-tasks`

### `start_sequence`

The initial DNA sequence to optimize from.

**Options:**
1. **None (default)**: Generate random sequence of `element_length` bp
2. **Custom sequence**: Provide your own starting point

**When to use custom:**
- Optimizing existing enhancers
- Testing specific sequence features
- Reproducibility (use same start)

**Example:**
```python
# Random start (default)
result = decima_optimize(target_celltype="myotome")

# Custom start
result = decima_optimize(
    target_celltype="myotome",
    start_sequence="ATCGATCG..." * 25  # 200bp
)
```

### `timepoint`

Developmental timepoint for cell type filtering.

| Timepoint | Cell Type Diversity | Recommended For |
|-----------|---------------------|-----------------|
| 10hpf | Lower | Early cell types |
| 14hpf | Medium | Mid-development |
| 16hpf | High | General use (default) |
| 18hpf | High | Later differentiation |
| 24hpf | Highest | Differentiated tissues |

### `element_length`

Length of random sequence to generate (only used if no `start_sequence`).

| Length | Use Case | Notes |
|--------|----------|-------|
| 100bp | Minimal elements | May miss distal motifs |
| 200bp | Standard (default) | Optimal for Decima |
| 300bp | Extended elements | More context |
| 500bp | Large elements | Higher compute cost |

**Recommendation:** Stick with 200bp unless you have specific reasons.

### `max_iterations`

Maximum number of optimization rounds.

| Iterations | Use Case | Typical Runtime | Expected Improvement |
|------------|----------|-----------------|---------------------|
| 10 | Quick test | ~3 min | 0.02-0.05 |
| 20 | Exploration | ~5 min | 0.05-0.10 |
| 50 | Standard | ~15 min | 0.10-0.20 |
| 100 | Thorough | ~30 min | 0.15-0.25 |
| 200 | Aggressive | ~60 min | 0.18-0.28 |

**Tips:**
- Start with 50 iterations
- If not converging, increase patience first
- Diminishing returns after ~100 iterations

### `cargo_seq`

Optional cargo sequence (e.g., fluorescent reporter).

**Use cases:**
- EBFP/GFP reporters for experimental validation
- Testing with actual experimental constructs

**Example:**
```python
ebfp_cargo = "ATGGTGAGCAAGGGCGAG..."  # EBFP sequence

result = decima_optimize(
    target_celltype="myotome",
    cargo_seq=ebfp_cargo
)
```

### `early_stopping_patience`

Number of rounds without improvement before stopping.

| Patience | Behavior |
|----------|----------|
| 5 | Aggressive stopping |
| 10 | Standard (default) |
| 20 | Patient optimization |
| 50 | Very thorough |

**Tips:**
- Increase for difficult targets
- Decrease for quick exploration
- Set to `max_iterations` to disable early stopping

### `min_improvement`

Minimum improvement threshold per round.

| Threshold | Sensitivity |
|-----------|-------------|
| 0.01 | Low sensitivity (stop easily) |
| 0.001 | Standard (default) |
| 0.0001 | High sensitivity (keep optimizing) |

## Optimization Strategies

### Quick Exploration
```python
result = decima_optimize(
    target_celltype="myotome",
    max_iterations=20,
    early_stopping_patience=5
)
```

### Standard Design
```python
result = decima_optimize(
    target_celltype="myotome",
    max_iterations=50,
    early_stopping_patience=10,
    min_improvement=0.001
)
```

### Thorough Optimization
```python
result = decima_optimize(
    target_celltype="myotome",
    max_iterations=100,
    early_stopping_patience=20,
    min_improvement=0.0001
)
```

### Maximum Effort
```python
result = decima_optimize(
    target_celltype="myotome",
    max_iterations=200,
    early_stopping_patience=50,
    min_improvement=0.00001
)
```

## Expected Results

### Typical Specificity Scores

| Target Quality | Score Range | Notes |
|----------------|-------------|-------|
| Poor | <0.05 | May need different approach |
| Acceptable | 0.05-0.10 | Basic specificity |
| Good | 0.10-0.20 | Recommended minimum |
| Excellent | >0.20 | High confidence |

### Improvement Expectations

| Scenario | Expected Improvement |
|----------|---------------------|
| Random start → easy target | 0.15-0.25 |
| Random start → hard target | 0.05-0.15 |
| Existing enhancer → same target | 0.02-0.10 |
| Existing enhancer → new target | 0.10-0.20 |

## Troubleshooting

### Low Specificity After Optimization

**Possible causes:**
1. Target cell type has low representation
2. Target overlaps with many other cell types
3. Random start was particularly bad

**Solutions:**
- Try different starting sequences
- Increase iterations
- Check if target is appropriate

### Early Convergence

**Possible causes:**
1. Good starting sequence
2. Easy target
3. Patience too low

**Solutions:**
- If score is good, accept result
- Increase patience to continue searching
- Lower min_improvement threshold

### No Improvement

**Possible causes:**
1. Target has no clear signature
2. Bug in cell type name
3. Computational issues

**Solutions:**
- Verify cell type exists with `decima-list-celltypes`
- Check task count with `decima-filter-tasks`
- Try different timepoint

## Performance Considerations

### Memory Usage
- ~20GB base for model
- +2GB per 100bp sequence length
- Recommend 24GB+ VRAM

### Runtime Estimates
```
Runtime ≈ (max_iterations × 0.3 min) + 1 min cold start
```

| GPU | 50 iterations | 100 iterations |
|-----|---------------|----------------|
| T4 (16GB) | ~20 min | ~40 min |
| A10G (24GB) | ~15 min | ~30 min |
| L40S (48GB) | ~10 min | ~20 min |

## See Also

- `decima-optimize` skill documentation
- `decima-filter-tasks` for understanding target/background
- `sequence-validation` for post-optimization QC
