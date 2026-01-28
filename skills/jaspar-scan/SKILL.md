---
name: jaspar-scan
description: Scan DNA sequences for transcription factor binding motifs using JASPAR database
version: 1.0.0
category: tf-analysis
dependencies:
  - grelu
---

# JASPAR Motif Scanning

Scan DNA sequences against the JASPAR database to identify potential transcription factor binding sites. This reveals which TFs might bind to your designed sequence.

## When to Use

- **Design validation**: Check what TFs bind to optimized sequences
- **Motif discovery**: Identify regulatory elements in promoters
- **Compare designs**: See how TF profiles differ between candidates

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| sequence | string | Yes | - | DNA sequence to scan |
| database | string | No | "JASPAR2024_CORE_vertebrates" | JASPAR database version |
| pval_threshold | number | No | 0.0001 | P-value threshold for hits |
| top_n | integer | No | 50 | Maximum motifs to return |

## Example Usage

```
User: What TF binding sites are in this optimized myotome sequence?

Agent should:
1. Call jaspar_scan(sequence="ATCG...", pval_threshold=0.0001)
2. Summarize key TFs found
3. Highlight muscle-relevant TFs like MyoD, Mef2
```

## Expected Output

```json
{
  "motifs": [
    {
      "tf_name": "MyoD",
      "tf_family": "bHLH",
      "motif_id": "MA0499.2",
      "score": 8.5,
      "pvalue": 1e-5,
      "start": 45,
      "end": 52,
      "strand": "+",
      "matched_seq": "CAGCTGCC"
    }
  ],
  "n_motifs": 15,
  "unique_tfs": 10,
  "tf_summary": {"MyoD": 3, "Mef2a": 2, "SP1": 1}
}
```

## Interpreting Results

| TF Family | Cell Type Association |
|-----------|----------------------|
| bHLH (MyoD, Myog) | Muscle specification |
| MADS-box (Mef2) | Muscle differentiation |
| Sox (Sox10) | Neural crest |
| Homeodomain (Pax, Hox) | Patterning |
| ETS (Ets1) | Endothelium |

## Integration with Workflow

```
Optimization → JASPAR scan → Motif validation
     ↓              ↓               ↓
  sequence      TF motifs     known markers?
```

## Related Skills

- `motif-validate`: Cross-reference with known cell-type markers
- `tfmodisco-discover`: De novo motif discovery
- `summarize_motif_hits`: Aggregate motif statistics

## Notes

- Lower p-value threshold = more stringent (fewer false positives)
- Some TF families have degenerate motifs (many hits)
- E-box (CANNTG) is common in muscle enhancers
