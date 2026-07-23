# Polygraph Real-Reference OOD — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give `polygraph_score` a real Natural-CRE-catalog reference and switch `quick_ood_score` to the Decima training-window reference, both on the unified `agenticcre.polygraph` engine, with the OOD signal empirically validated and the 4 contaminated artifacts remediated.

**Architecture:** Retire the legacy `.pkl`/synthetic scoring path in `sdk/tools/polygraph_tools.py`; `polygraph_score` becomes a thin adapter over `agenticcre.polygraph.scoring.quick_ood_score` (the existing k-mer engine) with a return-contract shim so the 3 legacy consumers keep working. The two tools differ only by reference set: `polygraph_score → zebrafish_cre_catalog`, `quick_ood_score → decima_fullwindow`.

**Tech Stack:** Python, numpy/pandas, third-party `polygraph` PyPI pkg (`polygraph.sequence.kmer_frequencies`), pytest. CPU-only (k-mer, no GPU).

**Spec:** `docs/superpowers/specs/2026-07-23-polygraph-real-references-design.md`.

## Global Constraints

- Env for running anything: `source scripts/activate_grelu.sh` then `export PYTHONPATH=<this-worktree>/src:$PYTHONPATH` (the editable install points at another worktree — always shadow it). Confirm with `python -c "import agenticcre; print(agenticcre.__file__)"` → must be under this worktree.
- k-mer params fixed: **k=6**, **200 bp** windows, **seed 42**. Reference TSV format is header-less 2-column `Sequence\tGroup` (do not change — `reference.py::load_reference_sequences` depends on it).
- Verify with the **full non-e2e suite**: `TEST_MODE=fast python -m pytest tests/ -m "not e2e and not slow" -q`. Never claim green from a targeted subset (that let a coverage-test failure slip past PR #228).
- flake8 clean before every push: `python -m flake8 --max-line-length 120 <changed files>`.
- Small, focused commits — one per task. Verify `git diff --cached --name-only` before each commit.
- Branch `feat/polygraph-real-references` (based on PR #228). Do not touch other worktrees.
- `naturalness` semantics (return-contract shim): **`naturalness := 1 − ood_percentile/100`** (higher = more natural).

---

### Task 1: Register `zebrafish_cre_catalog` + build script (TDD on a synthetic fixture)

**Files:**
- Modify: `src/agenticcre/polygraph/reference.py` (add REFERENCE_SETS entry)
- Create: `scripts/build_cre_catalog_reference.py`
- Test: `tests/unit/test_cre_catalog_build.py`

**Interfaces:**
- Produces: REFERENCE_SETS key `"zebrafish_cre_catalog"` (tsv `zebrafish_cre_catalog_reference.tsv`, metadata `zebrafish_cre_catalog_reference_metadata.csv`); build fn `build_catalog(peaks_csv, genome_fa, out_tsv, out_meta, n_target=5000, window=200, seed=42, heldout_frac=0.1, min_promoter_frac=0.2)` writing a 2-col TSV + a row-indexed metadata CSV with columns `peak_id,chrom,start,end,class,heldout`.

- [ ] **Step 1: Write the failing test** (synthetic fixture — no HPC data)

```python
# tests/unit/test_cre_catalog_build.py
import pandas as pd
from pathlib import Path
from agenticcre.polygraph import reference


def test_catalog_registered():
    assert "zebrafish_cre_catalog" in reference.REFERENCE_SETS
    entry = reference.REFERENCE_SETS["zebrafish_cre_catalog"]
    assert entry["tsv"] == "zebrafish_cre_catalog_reference.tsv"
    assert entry["metadata"] == "zebrafish_cre_catalog_reference_metadata.csv"


def test_build_catalog_class_map_and_window(tmp_path):
    import importlib.util, sys
    spec = importlib.util.spec_from_file_location(
        "bcc", str(Path("scripts/build_cre_catalog_reference.py")))
    bcc = importlib.util.module_from_spec(spec); sys.modules["bcc"] = bcc
    spec.loader.exec_module(bcc)

    # Tiny synthetic peak table: 2 promoter + 3 intergenic + 1 intronic (excluded)
    peaks = pd.DataFrame({
        "peak_id": [f"p{i}" for i in range(6)],
        "chrom": ["1"] * 6,
        "start": [1000, 2000, 3000, 4000, 5000, 6000],
        "end":   [1400, 2400, 3400, 4400, 5400, 6400],
        "peak_type": ["promoter", "promoter", "intergenic", "intergenic", "intergenic", "intronic"],
    })
    peaks_csv = tmp_path / "peaks.csv"; peaks.to_csv(peaks_csv, index=False)
    # Fake single-chrom genome (10 kb of ACGT)
    genome = tmp_path / "genome.fa"
    genome.write_text(">1\n" + ("ACGT" * 2500) + "\n")

    out_tsv = tmp_path / "cat.tsv"; out_meta = tmp_path / "cat_meta.csv"
    bcc.build_catalog(str(peaks_csv), str(genome), str(out_tsv), str(out_meta),
                      n_target=100, window=200, seed=42, heldout_frac=0.0, min_promoter_frac=0.0)

    df = pd.read_csv(out_tsv, sep="\t", header=None, names=["Sequence", "Group"])
    meta = pd.read_csv(out_meta)
    # intronic peak excluded; only promoter + distal_enhancer classes remain
    assert set(meta["class"]) == {"promoter", "distal_enhancer"}
    assert len(df) == len(meta) == 5
    assert (df["Sequence"].str.len() == 200).all()  # 200 bp windows
    assert set(meta.columns) >= {"peak_id", "chrom", "start", "end", "class", "heldout"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast python -m pytest tests/unit/test_cre_catalog_build.py -v`
Expected: FAIL — `zebrafish_cre_catalog` not in REFERENCE_SETS / `scripts/build_cre_catalog_reference.py` missing.

- [ ] **Step 3: Register the reference set**

In `src/agenticcre/polygraph/reference.py`, add to `REFERENCE_SETS` (after the `decima_systematic` entry, ~line 43):

```python
    "zebrafish_cre_catalog": {
        "description": "Natural CRE catalog: ~5000 promoter + distal-enhancer (intergenic) "
                       "200bp windows from Zebrahub-Multiome peaks (peak-center, GRCz11, distal-enriched)",
        "tsv": "zebrafish_cre_catalog_reference.tsv",
        "fasta": "zebrafish_cre_catalog_reference.fa",
        "metadata": "zebrafish_cre_catalog_reference_metadata.csv",
    },
```

- [ ] **Step 4: Write the build script**

Create `scripts/build_cre_catalog_reference.py` (adapt `_archive/scripts-2026-05/polygraph/build_reference_set.py`; peak-center window per spec §4.1/§5):

```python
#!/usr/bin/env python
"""Build the Natural CRE catalog reference (promoter + distal_enhancer, 200bp peak-center).

Usage (HPC): python scripts/build_cre_catalog_reference.py \
    --peaks <all_peaks_annotated.csv> --genome <GRCz11 genome.fa> \
    --out-tsv data/references/zebrafish_cre_catalog_reference.tsv \
    --out-meta data/references/zebrafish_cre_catalog_reference_metadata.csv
Defaults resolve HPC paths via agenticcre.data.paths when flags omitted.
"""
import argparse
import numpy as np
import pandas as pd
import pyfaidx

CLASS_MAP = {"promoter": "promoter", "intergenic": "distal_enhancer"}  # intronic/exonic excluded
VALID = set("ACGT")


def build_catalog(peaks_csv, genome_fa, out_tsv, out_meta,
                  n_target=5000, window=200, seed=42, heldout_frac=0.1, min_promoter_frac=0.2):
    rng = np.random.RandomState(seed)
    peaks = pd.read_csv(peaks_csv)
    peaks = peaks[peaks["peak_type"].isin(CLASS_MAP)].copy()
    peaks["class"] = peaks["peak_type"].map(CLASS_MAP)
    peaks["chrom"] = peaks["chrom"].astype(str)
    peaks = peaks[peaks["chrom"].isin([str(c) for c in range(1, 26)])]

    genome = pyfaidx.Fasta(genome_fa)
    rows = []
    for _, p in peaks.iterrows():
        center = (int(p["start"]) + int(p["end"])) // 2
        s, e = center - window // 2, center + window // 2
        if s < 0:
            continue
        chrom = p["chrom"]
        if chrom not in genome:
            continue
        seq = str(genome[chrom][s:e]).upper()
        if len(seq) != window or set(seq) - VALID:
            continue
        rows.append({"peak_id": p["peak_id"], "chrom": chrom, "start": s, "end": e,
                     "class": p["class"], "sequence": seq})
    cat = pd.DataFrame(rows)

    # Stratified sample preserving natural (distal-dominant) proportions, with a promoter floor.
    if n_target and len(cat) > n_target:
        prom = cat[cat["class"] == "promoter"]
        dist = cat[cat["class"] == "distal_enhancer"]
        n_prom = max(int(min_promoter_frac * n_target), 0)
        n_prom = min(n_prom, len(prom))
        n_dist = min(n_target - n_prom, len(dist))
        cat = pd.concat([
            prom.sample(n=n_prom, random_state=seed) if n_prom else prom.iloc[0:0],
            dist.sample(n=n_dist, random_state=seed),
        ]).sample(frac=1.0, random_state=seed).reset_index(drop=True)

    # Held-out split (excluded from the reference TSV; kept in metadata for validation positives).
    heldout = np.zeros(len(cat), dtype=bool)
    if heldout_frac > 0 and len(cat) > 0:
        n_ho = int(heldout_frac * len(cat))
        heldout[rng.choice(len(cat), n_ho, replace=False)] = True
    cat["heldout"] = heldout

    ref = cat[~cat["heldout"]]
    ref[["sequence"]].assign(Group="reference").to_csv(
        out_tsv, sep="\t", header=False, index=False, columns=["sequence", "Group"])
    cat[["peak_id", "chrom", "start", "end", "class", "heldout"]].to_csv(out_meta, index=False)
    return cat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--peaks"); ap.add_argument("--genome")
    ap.add_argument("--out-tsv", required=True); ap.add_argument("--out-meta", required=True)
    ap.add_argument("--n-target", type=int, default=5000)
    a = ap.parse_args()
    from agenticcre.data import paths
    peaks = a.peaks or paths.zebrahub_peaks_csv()   # add resolver if absent; else require --peaks
    genome = a.genome or paths.grcz11_genome_fa()
    build_catalog(peaks, genome, a.out_tsv, a.out_meta, n_target=a.n_target)


if __name__ == "__main__":
    main()
```

Note: if `agenticcre.data.paths` lacks `zebrahub_peaks_csv()`/`grcz11_genome_fa()` resolvers, require the `--peaks`/`--genome` flags instead (the CLAUDE.md paths are the values). Do not hardcode `/hpc` paths in `src/`.

- [ ] **Step 4b: Run test to verify it passes**

Run: `TEST_MODE=fast python -m pytest tests/unit/test_cre_catalog_build.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/polygraph/reference.py scripts/build_cre_catalog_reference.py tests/unit/test_cre_catalog_build.py
git commit -m "feat(polygraph): register zebrafish_cre_catalog + CRE-catalog build script"
```

---

### Task 2: Generate & commit the real catalog TSV (data step; run on HPC)

**Files:**
- Create (built artifact): `data/references/zebrafish_cre_catalog_reference.tsv`, `data/references/zebrafish_cre_catalog_reference_metadata.csv`

**Interfaces:**
- Consumes: build script from Task 1.
- Produces: the committed reference artifact that `polygraph_score` will default to.

- [ ] **Step 1: Build against real Zebrahub peaks + GRCz11**

Run (env set up):
```bash
python scripts/build_cre_catalog_reference.py \
  --peaks /hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/data/annotated_data/objects_v2/all_peaks_annotated.csv \
  --genome /hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/fasta/genome.fa \
  --out-tsv data/references/zebrafish_cre_catalog_reference.tsv \
  --out-meta data/references/zebrafish_cre_catalog_reference_metadata.csv --n-target 5000
```

- [ ] **Step 2: Sanity-check the artifact**

Run:
```bash
python - <<'PY'
import pandas as pd
df = pd.read_csv("data/references/zebrafish_cre_catalog_reference.tsv", sep="\t", header=None, names=["Sequence","Group"])
meta = pd.read_csv("data/references/zebrafish_cre_catalog_reference_metadata.csv")
print("ref rows:", len(df), "| all 200bp:", (df.Sequence.str.len()==200).all())
print("class counts (all):", meta["class"].value_counts().to_dict())
print("heldout:", int(meta.heldout.sum()))
PY
```
Expected: ~4500 reference rows (after 10% heldout), all 200 bp, `distal_enhancer` ≫ `promoter` (distal-enriched), heldout ≈ 500.

- [ ] **Step 3: Verify it loads + scores through the engine**

Run:
```bash
python - <<'PY'
from agenticcre.polygraph.scoring import quick_ood_score
r = quick_ood_score(["ACGT"*50], reference_set="zebrafish_cre_catalog", compute_edit_distance=False)
print(r["summary"]); assert r["per_sequence"][0]["ood_percentile"] >= 0
PY
```
Expected: real summary dict, no error (confirms the catalog is loadable + fail-closed path not triggered).

- [ ] **Step 4: Commit**

```bash
git add data/references/zebrafish_cre_catalog_reference.tsv data/references/zebrafish_cre_catalog_reference_metadata.csv
git commit -m "data(polygraph): build committed Natural CRE catalog reference (distal-enriched, 200bp)"
```

---

### Task 3: Fix the shared-RNG determinism bug + OOD unit tests

**Files:**
- Modify: `src/agenticcre/polygraph/scoring.py:95-96, 142-147`
- Test: `tests/unit/test_quick_ood_score.py`

**Interfaces:**
- Produces: deterministic `quick_ood_score` (edit-distance no longer order-dependent).

- [ ] **Step 1: Write the failing tests**

```python
# tests/unit/test_quick_ood_score.py
from agenticcre.polygraph.scoring import quick_ood_score

REF = "zebrafish_cre_catalog"


def test_identical_to_reference_is_in_distribution():
    import pandas as pd
    from agenticcre.polygraph.reference import load_reference_sequences
    ref_seq = load_reference_sequences(REF, max_sequences=50)["Sequence"].iloc[0]
    r = quick_ood_score([ref_seq], reference_set=REF, compute_edit_distance=False)
    # A sequence drawn from the reference should look in-distribution (low percentile)
    assert r["per_sequence"][0]["ood_percentile"] <= 50.0


def test_edit_distance_is_order_independent():
    a = "ACGT" * 50
    b = "GGCC" * 50
    r_ab = quick_ood_score([a, b], reference_set=REF, compute_edit_distance=True)
    r_ba = quick_ood_score([b, a], reference_set=REF, compute_edit_distance=True)
    # Same sequence must get the same edit distance regardless of position in the batch.
    ed = {s["sequence_idx"]: s.get("edit_distance_to_nearest") for s in r_ab["per_sequence"]}
    ed_rev = {s["sequence_idx"]: s.get("edit_distance_to_nearest") for s in r_ba["per_sequence"]}
    assert ed[0] == ed_rev[1]   # 'a' first vs 'a' second
    assert ed[1] == ed_rev[0]   # 'b' second vs 'b' first
```

- [ ] **Step 2: Run to verify `test_edit_distance_is_order_independent` fails**

Run: `TEST_MODE=fast python -m pytest tests/unit/test_quick_ood_score.py -v`
Expected: `test_edit_distance_is_order_independent` FAILS (shared RNG makes per-sequence samples position-dependent).

- [ ] **Step 3: Fix the RNG**

In `scoring.py`, rename the null-sampling RNG and give edit-distance a fresh deterministic RNG per sequence.

Line ~95-96, change:
```python
    rng = np.random.RandomState(42)
    ref_sample_idx = rng.choice(len(ref_kmers), n_ref_sample, replace=False)
```
to:
```python
    null_rng = np.random.RandomState(42)
    ref_sample_idx = null_rng.choice(len(ref_kmers), n_ref_sample, replace=False)
```
Inside the per-sequence loop (line ~144-145), change:
```python
            sample_size = min(500, len(ref_seqs))
            sample_idx = rng.choice(len(ref_seqs), sample_size, replace=False)
```
to (fresh per-sequence RNG → deterministic + order-independent):
```python
            sample_size = min(500, len(ref_seqs))
            edit_rng = np.random.RandomState(42)
            sample_idx = edit_rng.choice(len(ref_seqs), sample_size, replace=False)
```

- [ ] **Step 4: Run to verify tests pass**

Run: `TEST_MODE=fast python -m pytest tests/unit/test_quick_ood_score.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/polygraph/scoring.py tests/unit/test_quick_ood_score.py
git commit -m "fix(polygraph): deterministic edit-distance sampling (independent per-call RNG)"
```

---

### Task 4: Switch `quick_ood_score` default reference to `decima_fullwindow` (all sites)

**Files:**
- Modify: `src/agenticcre/polygraph/scoring.py:52`; `src/agenticcre/mcp/analysis_server.py` (quick_ood schema default + description, ~:491/:529); `src/agenticcre/sdk/tools/registry.py:297`; docstrings in `src/agenticcre/polygraph/__init__.py`, `analysis.py`.
- Test: `tests/unit/test_quick_ood_score.py` (extend)

- [ ] **Step 1: Write the failing test**

```python
def test_quick_ood_default_is_decima_fullwindow():
    import inspect
    from agenticcre.polygraph import scoring
    sig = inspect.signature(scoring.quick_ood_score)
    assert sig.parameters["reference_set"].default == "decima_fullwindow"
```

- [ ] **Step 2: Run to verify it fails**

Run: `TEST_MODE=fast python -m pytest tests/unit/test_quick_ood_score.py::test_quick_ood_default_is_decima_fullwindow -v`
Expected: FAIL (default is `zebrafish_atac`).

- [ ] **Step 3: Change every default site (grep-verified)**

Run first: `grep -rn "zebrafish_atac" src/agenticcre/` — change each *default* occurrence to `decima_fullwindow`:
- `scoring.py:52`: `reference_set: str = "decima_fullwindow"`
- `analysis_server.py` quick_ood schema: `"default": "decima_fullwindow"` + update the enum/description to name it (oracle-in-distribution).
- `registry.py:297`: default → `decima_fullwindow`.
- Docstrings in `__init__.py` / `analysis.py`: update the "default: zebrafish_atac" text.

Leave non-default mentions (e.g. the `zebrafish_atac` REFERENCE_SETS entry) intact.

- [ ] **Step 4: Run to verify + grep clean**

Run: `TEST_MODE=fast python -m pytest tests/unit/test_quick_ood_score.py -v` → PASS.
Run: `grep -rn '"zebrafish_atac"' src/agenticcre/ | grep -i default` → no results.

- [ ] **Step 5: Commit**

```bash
git add -u src/agenticcre tests/unit/test_quick_ood_score.py
git commit -m "feat(polygraph): quick_ood_score default -> decima_fullwindow (oracle in-distribution)"
```

---

### Task 5: Route `polygraph_score` → engine adapter (return-contract shim) + drop synthetic path

**Files:**
- Modify: `src/agenticcre/sdk/tools/polygraph_tools.py` (`polygraph_score` body; remove `_generate_synthetic_reference` + `.pkl` `load_reference_embeddings`; keep `compute_sequence_embedding` for `compare_naturalness`)
- Test: `tests/test_phase2_tools.py` (update the fail-closed tests), `tests/unit/test_polygraph_failclose.py` (update)

**Interfaces:**
- Consumes: `agenticcre.polygraph.scoring.quick_ood_score`.
- Produces: `polygraph_score(sequences, reference_set="zebrafish_cre_catalog", ...)` returning the **legacy contract**: `{"scores":[{"sequence_id","naturalness","synthetic_distance","nearest_distance",...}], "mean_naturalness", "reference_available", "simulated_reference", "reference_set"}`, where `naturalness = 1 - ood_percentile/100`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_phase2_tools.py — replace the fail-closed body of test_polygraph_score_basic
def test_polygraph_score_real_catalog(self, sample_sequence):
    result = polygraph_tools.polygraph_score(
        sequences=[sample_sequence], reference_set="zebrafish_cre_catalog")
    assert result["reference_available"] is True
    assert result["simulated_reference"] is False
    assert len(result["scores"]) == 1
    nat = result["scores"][0]["naturalness"]
    assert 0.0 <= nat <= 1.0
    assert "mean_naturalness" in result
```

- [ ] **Step 2: Run to verify it fails**

Run: `TEST_MODE=fast python -m pytest tests/test_phase2_tools.py::TestPolygraphScoreTool::test_polygraph_score_real_catalog -v`
Expected: FAIL (default reference still `zebrafish_promoters`, no catalog wiring).

- [ ] **Step 3: Rewrite `polygraph_score` as an adapter**

Replace the `polygraph_score` body in `polygraph_tools.py` with a thin adapter (keep the `sequences`/`reference_set`/`allow_synthetic` signature; default `reference_set="zebrafish_cre_catalog"`):

```python
def polygraph_score(sequences, reference_set="zebrafish_cre_catalog",
                    embedding_model="kmer", k=6, percentile_threshold=90.0,
                    allow_synthetic=False, synthetic_seed=42):
    if not sequences:
        return {"error": "No sequences provided", "scores": []}
    from agenticcre.polygraph.scoring import quick_ood_score
    from agenticcre.polygraph.reference import load_reference_sequences
    try:
        load_reference_sequences(reference_set, max_sequences=1)  # fail-closed probe
    except (FileNotFoundError, ValueError) as e:
        return {"error": f"{reference_set} reference not available: {e}",
                "scores": [], "reference_available": False,
                "simulated_reference": False, "reference_set": reference_set}
    eng = quick_ood_score(sequences, reference_set=reference_set, k=k, compute_edit_distance=False)
    scores = []
    for s in eng["per_sequence"]:
        nat = 1.0 - s["ood_percentile"] / 100.0        # higher = more natural
        scores.append({
            "sequence_id": s["sequence_idx"],
            "naturalness": round(nat, 6),
            "synthetic_distance": s["kmer_knn_distance"],
            "nearest_distance": s["nearest_ref_distance"],
            "ood_percentile": s["ood_percentile"],
        })
    mean_nat = sum(x["naturalness"] for x in scores) / len(scores)
    return {"scores": scores, "mean_naturalness": round(mean_nat, 6),
            "n_sequences": len(sequences), "reference_set": reference_set,
            "reference_available": True, "simulated_reference": False,
            "distribution": eng["summary"]}
```

Then **delete** `_generate_synthetic_reference` and the `.pkl` branch of `load_reference_embeddings` from this module (they are no longer referenced by `polygraph_score`). Keep `compute_sequence_embedding`/`_compute_kmer_embedding` (still used by `compare_naturalness`). `allow_synthetic`/`synthetic_seed` are retained as accepted no-op kwargs for signature stability but never fabricate (or drop them if no caller passes them — grep first: `grep -rn "allow_synthetic" src tests`).

- [ ] **Step 4: Update the fail-closed unit test**

In `tests/unit/test_polygraph_failclose.py`, change `test_missing_reference_fails_closed` to point at a nonexistent reference key and assert the adapter's fail-closed dict (`reference_available is False`, `scores == []`, non-empty `error`). Remove the `allow_synthetic` seeded-synthetic tests (that path is gone) OR assert `allow_synthetic=True` no longer fabricates.

- [ ] **Step 5: Run tests**

Run: `TEST_MODE=fast python -m pytest tests/test_phase2_tools.py tests/unit/test_polygraph_failclose.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/agenticcre/sdk/tools/polygraph_tools.py tests/test_phase2_tools.py tests/unit/test_polygraph_failclose.py
git commit -m "feat(polygraph): route polygraph_score to the engine (CRE catalog) + drop synthetic path"
```

---

### Task 6: Update `polygraph_score` MCP schema (enum + default + description)

**Files:**
- Modify: `src/agenticcre/mcp/analysis_server.py:409-413` (+ description ~:395)
- Test: `tests/unit/test_mcp_servers.py` (extend) or `tests/test_phase2_tools.py` schema test

- [ ] **Step 1: Write the failing test**

```python
def test_polygraph_mcp_reference_enum_is_catalog():
    from agenticcre.sdk.tools import polygraph_tools
    schema = _get_schema_by_name(polygraph_tools.POLYGRAPH_TOOL_SCHEMAS, "polygraph_score")
    ref = schema["input_schema"]["properties"]["reference_set"]
    assert ref["default"] == "zebrafish_cre_catalog"
    assert "zebrafish_cre_catalog" in ref["enum"]
    assert "zebrafish_promoters" not in ref["enum"]
```

(Adjust to whichever schema the MCP `@tool` decorator + `POLYGRAPH_TOOL_SCHEMAS` actually expose; update BOTH the `analysis_server.py` `@tool` schema and `POLYGRAPH_TOOL_SCHEMAS` in `polygraph_tools.py` if both exist.)

- [ ] **Step 2: Run to verify it fails**

Run: `TEST_MODE=fast python -m pytest tests/test_phase2_tools.py -k reference_enum -v`
Expected: FAIL (enum still the old names).

- [ ] **Step 3: Update the schema**

In `analysis_server.py` (~409-413) and `POLYGRAPH_TOOL_SCHEMAS` (`polygraph_tools.py`):
```python
"reference_set": {
    "type": "string",
    "enum": ["zebrafish_cre_catalog"],
    "description": "Natural CRE catalog (promoters + distal enhancers). Naturalness = 1 - OOD percentile.",
    "default": "zebrafish_cre_catalog",
},
```
Update the tool description (~:395) to note it uses the real CRE catalog and fails closed if the asset is missing.

- [ ] **Step 4: Run to verify + full suite**

Run: `TEST_MODE=fast python -m pytest tests/ -m "not e2e and not slow" -q`
Expected: PASS (no regressions).

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/mcp/analysis_server.py src/agenticcre/sdk/tools/polygraph_tools.py tests/
git commit -m "feat(polygraph): MCP polygraph_score reference_set enum/default -> zebrafish_cre_catalog"
```

---

### Task 7: Role prompts — re-promote `polygraph_score`, run both OOD tools in Step 4

**Files:**
- Modify: `src/agenticcre/sdk_agents.py` (comp-biologist Step 4 + prose), `src/agenticcre/sdk/prompts.py`, `src/agenticcre/sdk/agent_definitions.py`
- Test: `tests/unit/test_polygraph_failclose.py` (extend the Step-4 assertion), `tests/test_reasoning.py` (coverage stays green)

- [ ] **Step 1: Write the failing test**

```python
def test_step4_runs_both_ood_tools():
    from agenticcre.sdk_agents import COMP_BIOLOGIST_AGENT_PROMPT as P
    i = P.find("Naturalness (OOD detection)")
    region = P[i:i + 900]
    assert "quick_ood_score" in region and "polygraph_score" in region
```

- [ ] **Step 2: Run to verify it fails**

Run: `TEST_MODE=fast python -m pytest tests/unit/test_polygraph_failclose.py::test_step4_runs_both_ood_tools -v`
Expected: FAIL (Step 4 currently names only quick_ood_score; polygraph_score was demoted in PR #228).

- [ ] **Step 3: Update Step 4 wording**

In `sdk_agents.py` comp-biologist Step 4: run **both** — `quick_ood_score` (oracle in-distribution / extrapolation guard, ref `decima_fullwindow`) **and** `polygraph_score` (biological naturalness, ref `zebrafish_cre_catalog`) — report both. Mirror lightly in `prompts.py`/`agent_definitions.py` (drop the "legacy/opt-in-only" framing of `polygraph_score`).

- [ ] **Step 4: Run to verify + risk coverage**

Run: `TEST_MODE=fast python -m pytest tests/unit/test_polygraph_failclose.py tests/test_reasoning.py -v`
Expected: PASS (both OOD tools already in `TOOL_RISK_CLASSIFICATION`).

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/sdk_agents.py src/agenticcre/sdk/prompts.py src/agenticcre/sdk/agent_definitions.py tests/unit/test_polygraph_failclose.py
git commit -m "feat(polygraph): re-promote polygraph_score; Step 4 runs both OOD tools"
```

---

### Task 8: Validation experiment — per-tool discrimination AUROC + report

**Files:**
- Create: `analysis/polygraph-validation/run_validation.py`, `analysis/polygraph-validation/README.md`, figure(s)
- (Uses the held-out split from Task 2 metadata + degenerate generators.)

**Interfaces:**
- Consumes: `quick_ood_score`, the `zebrafish_cre_catalog` metadata `heldout` column, a pinned ISM/AutoDesign artifact.

- [ ] **Step 1: Write the validation script**

`analysis/polygraph-validation/run_validation.py` — for each (tool, reference):
- Positives: `polygraph_score`/catalog → held-out CREs (`meta[meta.heldout].sequence` — re-extract with the build fn, seed 42); `quick_ood_score`/`decima_fullwindow` → a held-out draw of training-window sequences (seed 42, excluded from the loaded reference via `max_sequences`).
- Negatives (equal N to positives, seed 42): GC-matched random, dinucleotide-shuffled positives (`polygraph.sequence` shuffle or a local dinuc shuffle), motif-scrambled, homopolymer runs.
- Score both sets with the tool; compute AUROC of `ood_percentile` (sklearn `roc_auc_score`) separating positives (label 0 = in-distribution) from negatives (label 1 = OOD).
- Also score a pinned ISM/AutoDesign set (path pinned here — e.g. an MHB `final_sequences.fasta`); report its `ood_percentile` distribution.
- Render a figure with `figure-style:figure-style` (`apply_style`+`save_figure`): ROC curves + score distributions.

- [ ] **Step 2: Run it (CPU)**

Run: `python analysis/polygraph-validation/run_validation.py`
Expected: prints AUROC per tool (expect > 0.8 if the signal discriminates), writes the figure + a summary. If AUROC is poor, that is a finding — record it in the README and flag for design follow-up (do not silently proceed).

- [ ] **Step 3: Write the README summary**

`analysis/polygraph-validation/README.md`: the AUROC numbers, what positives/negatives were used (counts + seed), the ISM/AutoDesign distribution, and the interpretation (advisory metric; suggested cutoff or "insufficient").

- [ ] **Step 4: Commit** (committed artifacts = script + README + curated figure only; no raw logs)

```bash
git add analysis/polygraph-validation/run_validation.py analysis/polygraph-validation/README.md analysis/polygraph-validation/*.pdf analysis/polygraph-validation/*.png
git commit -m "analysis(polygraph): OOD discrimination validation (per-tool AUROC + report)"
```

---

### Task 9: Remediate the 4 contaminated artifacts + close the `.gitignore` gap

**Files:**
- Modify: `.gitignore`; `analysis/notochord-16hpf/README.md`, `analysis/notochord-16hpf/reasoning_trace.html`; `examples/mhb_16hpf_demo_run/README.md`, `examples/mhb_16hpf_demo_run/run2_full_pipeline_trace.html`
- Remove from index: `examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/reasoning_grading.csv`, `.../comp-biologist_reasoning_review.md`

- [ ] **Step 1: Untrack the raw logs + close the gitignore gap**

```bash
git rm --cached "examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/reasoning_grading.csv" \
                "examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/comp-biologist_reasoning_review.md"
```
Append to `.gitignore`:
```
# raw agent-run logs must never be committed (public-repo hygiene)
examples/**/reasoning_grading.csv
examples/**/*_reasoning_review.md
examples/**/transcript.md
analysis/**/reasoning_grading.csv
analysis/**/*_reasoning_review.md
analysis/**/transcript.md
```

- [ ] **Step 2: Annotate the 2 browsable HTML traces**

Add an inline banner near the top of each `*_trace.html` (contamination notice) and a caveat line to each README: *"Naturalness / OOD values in this trace predate the polygraph fix (PR #228 + real-reference work); they were produced by a synthetic-reference fallback and are INVALID. See docs/superpowers/specs/2026-07-23-polygraph-real-references-design.md."*

- [ ] **Step 3: Verify no `synthetic_ref_` remains committed except source**

Run: `git grep -l "synthetic_ref_" -- ':!src' ':!docs'`
Expected: empty (the 2 raw logs are untracked; the 2 HTML now carry a caveat — optionally scrub the inline `synthetic_ref_` values from the HTML if desired, but annotation is sufficient per spec).

- [ ] **Step 4: Commit**

```bash
git add .gitignore analysis/notochord-16hpf/ examples/mhb_16hpf_demo_run/README.md examples/mhb_16hpf_demo_run/run2_full_pipeline_trace.html
git commit -m "chore(polygraph): remediate contaminated artifacts (untrack raw logs, annotate traces)"
```

---

### Task 10: Full-suite green + open PR

- [ ] **Step 1: Full non-e2e suite + flake8**

```bash
TEST_MODE=fast python -m pytest tests/ -m "not e2e and not slow" -q
python -m flake8 --max-line-length 120 src/agenticcre scripts tests
```
Expected: all pass, flake8 clean.

- [ ] **Step 2: Push + PR (after PR #228 merges; rebase onto main first)**

```bash
git fetch origin && git rebase origin/main
git push --set-upstream origin feat/polygraph-real-references
gh pr create --repo royerlab/agenticCRE --base main --head feat/polygraph-real-references \
  --title "feat(polygraph): real-reference OOD (CRE catalog) + quick_ood on Decima windows + validation" \
  --body "<summary + link to the spec + the validation AUROC>"
```

---

## Self-review

- **Spec coverage:** WS1 → Tasks 1,2,5,6,7; reference build → 1,2; engine unify/adapter/return-contract → 5; MCP enum → 6; quick_ood reference → 4; determinism → 3; validation (WS2) → 3 (tests) + 8 (experiment); remediation (WS3) → 9; full-suite/PR → 10. All spec sections covered.
- **Type consistency:** adapter return keys (`scores[].naturalness`, `mean_naturalness`, `reference_available`, `simulated_reference`) match the legacy consumers; `quick_ood_score` engine keys (`ood_percentile`, `kmer_knn_distance`, `nearest_ref_distance`, `sequence_idx`) match `scoring.py`; reference key `zebrafish_cre_catalog` consistent across Tasks 1/2/5/6.
- **Placeholders:** the ISM/AutoDesign artifact path in Task 8 and the `agenticcre.data.paths` resolver names in Task 1 are the only "pin at execution" items — flagged explicitly with fallbacks, not silent TODOs.
