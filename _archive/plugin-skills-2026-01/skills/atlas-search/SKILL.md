---
name: atlas-search
description: Search for available single-cell atlases by species and timepoint
version: 1.0.0
category: data-discovery
dependencies: []
---

# Atlas Search

Search the curated registry of single-cell atlases to find appropriate data sources for your analysis. Supports zebrafish, human, and mouse atlases.

## When to Use

- **Finding data**: Discover available atlases for your species/timepoint
- **Planning analysis**: Check what data is available before starting
- **Multi-species work**: Find equivalent atlases across organisms

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| species | string | No | "zebrafish" | Species to search |
| timepoint | string | No | - | Optional timepoint filter |
| modality | string | No | - | Optional modality filter (RNA, ATAC) |

## Example Usage

```
User: What zebrafish atlases have 16hpf data?

Agent should:
1. Call atlas_search(species="zebrafish", timepoint="16hpf")
2. List available atlases with modalities and cell counts
```

## Expected Output

```json
{
  "atlases": [
    {
      "id": "zebrahub",
      "name": "Zebrahub",
      "description": "Comprehensive zebrafish developmental atlas from CZ Biohub",
      "url": "https://zebrahub.ds.czbiohub.org/",
      "timepoints": ["10hpf", "14hpf", "16hpf", "18hpf", "24hpf"],
      "modalities": ["RNA", "ATAC"],
      "n_cells": 500000,
      "has_local_data": true
    }
  ],
  "n_atlases": 1,
  "species": "zebrafish"
}
```

## Available Atlases

### Zebrafish
- **Zebrahub**: Comprehensive developmental atlas (10hpf-5dpf), RNA + ATAC
- **DanioCell**: Sanger Institute atlas (10hpf-24hpf), RNA
- **Wagner**: Gastrulation atlas (3-10hpf), RNA
- **Farrell**: Tailbud atlas (4-24hpf), RNA

### Human
- **Human Cell Atlas**: Reference adult atlas, RNA + ATAC
- **ENCODE**: Cell type annotations, multiple modalities

### Mouse
- **Tabula Muris**: Adult tissue atlas, RNA
- **Mouse Gastrulation**: Early development (E6.5-E8.5), RNA

## Integration with Workflow

```
Atlas search → Check local availability → DE analysis
     ↓                  ↓                    ↓
  find data      verify cached        run analysis
```

## Related Skills

- `atlas_info`: Get detailed atlas information
- `atlas_check_local`: Check if data is available locally
- `de-analysis`: Use atlas for differential expression

## Notes

- Local data availability varies - check with `atlas_check_local`
- Some atlases require download before use
- Zebrahub is pre-configured for AgenticCRE workflows
