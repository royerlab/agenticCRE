---
name: random-sequence
description: >
  Generate random DNA sequences with balanced nucleotide distribution.
  Useful for creating baseline sequences for optimization or control
  experiments.
license: MIT
category: utilities
tags: [utility, sequence-generation, baseline, random]
compute_required: false
---

# Random Sequence - Sequence Generation

Generate random DNA sequences for baseline and control experiments.

## Overview

The `random-sequence` skill generates random DNA sequences with balanced nucleotide distribution. Use this for:

- Creating starting sequences for optimization
- Generating control sequences for experiments
- Building baseline comparisons
- Testing tools without specific input

## Prerequisites

| Requirement | Description |
|-------------|-------------|
| Python | 3.10+ (no special dependencies) |

## Quick Start

**Local Python:**
```python
from agenticcre.sdk.tools.decima_tools import generate_random_sequence

# Generate 200bp sequence (default)
sequence = generate_random_sequence()
print(f"Sequence: {sequence}")
print(f"Length: {len(sequence)}")

# Generate custom length
sequence = generate_random_sequence(length=500)
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `length` | int | No | 200 | Length of sequence to generate |

## Output

Returns a string containing the random DNA sequence with:
- Equal probability of A, T, C, G at each position
- Only valid DNA characters
- Specified length

## Example Usage

### Basic Generation
```python
from agenticcre.sdk.tools.decima_tools import generate_random_sequence

# Standard 200bp for Decima
seq = generate_random_sequence(200)
print(f"Generated: {seq[:50]}...")
```

### Multiple Sequences
```python
# Generate 10 random sequences
sequences = [generate_random_sequence(200) for _ in range(10)]

for i, seq in enumerate(sequences):
    gc = (seq.count('G') + seq.count('C')) / len(seq)
    print(f"Seq {i+1}: GC={gc:.1%}")
```

### Use with Optimization
```python
from agenticcre.sdk.tools.decima_tools import generate_random_sequence, decima_optimize

# Generate random start, then optimize
start_seq = generate_random_sequence(200)

result = decima_optimize(
    target_celltype="myotome",
    start_sequence=start_seq,
    max_iterations=50
)

print(f"Start: {start_seq[:30]}...")
print(f"Optimized: {result['best_sequence'][:30]}...")
print(f"Improvement: {result['improvement']:.4f}")
```

### Batch Baseline Generation
```python
def generate_baseline_set(n_sequences=100, length=200):
    """Generate baseline set for experimental control."""
    sequences = []
    for _ in range(n_sequences):
        seq = generate_random_sequence(length)
        sequences.append({
            "sequence": seq,
            "gc_content": (seq.count('G') + seq.count('C')) / len(seq)
        })
    return sequences

baselines = generate_baseline_set(100)
print(f"Generated {len(baselines)} baseline sequences")
print(f"Average GC: {sum(b['gc_content'] for b in baselines)/len(baselines):.1%}")
```

## Sequence Properties

### Expected Distributions

With balanced random generation:
- **GC Content**: ~50% (range: 40-60% for most sequences)
- **Each nucleotide**: ~25% frequency
- **Dinucleotide**: ~6.25% each

### Statistical Properties
```python
import statistics

sequences = [generate_random_sequence(200) for _ in range(1000)]
gc_values = [(s.count('G') + s.count('C')) / len(s) for s in sequences]

print(f"Mean GC: {statistics.mean(gc_values):.3f}")
print(f"Std GC: {statistics.stdev(gc_values):.3f}")
print(f"Min GC: {min(gc_values):.3f}")
print(f"Max GC: {max(gc_values):.3f}")

# Expected output:
# Mean GC: ~0.500
# Std GC: ~0.035
# Min GC: ~0.40
# Max GC: ~0.60
```

## When to Use This Skill

**Use `random-sequence` when:**
- Starting optimization without a specific sequence
- Generating control sequences for experiments
- Creating baseline comparisons
- Testing prediction tools

**Note:** The `decima-optimize` skill automatically generates random sequences if none is provided.

## Comparison with Natural Sequences

| Property | Random | Natural Enhancers |
|----------|--------|-------------------|
| GC Content | ~50% | 30-60% (varies) |
| CpG density | ~6% | Usually depleted |
| Homopolymers | Rare | More common |
| Motifs | None | TF binding sites |

Random sequences serve as null hypothesis for regulatory activity.

## Technical Notes

- Uses Python's `random.choices()` for uniform distribution
- Seed can be set via `random.seed()` for reproducibility
- No dependencies beyond standard library

## Reproducible Generation

```python
import random
from agenticcre.sdk.tools.decima_tools import generate_random_sequence

# Set seed for reproducibility
random.seed(42)
seq1 = generate_random_sequence(200)

random.seed(42)
seq2 = generate_random_sequence(200)

assert seq1 == seq2  # Same seed = same sequence
```

## See Also

- `decima-optimize` - Uses random sequences as default start
- `decima-predict` - Predict activity of generated sequences
- `sequence-validation` - Validate generated sequences
