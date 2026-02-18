# Scoring Framework for Synthetic Regulatory Sequences

**Strategic Planning Document**
**Date:** December 10, 2025
**Author:** Yang-Joon Kim
**Context:** Phase 3 - Evaluation & Scoring of Designed Enhancers

---

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [Current Status](#current-status)
3. [Multi-Tier Scoring Framework](#multi-tier-scoring-framework)
4. [Proposed Composite Scoring Function](#proposed-composite-scoring-function)
5. [Implementation Roadmap](#implementation-roadmap)
6. [Validation Strategy](#validation-strategy)
7. [Case Study: Myotome Results](#case-study-myotome-results)
8. [Open Questions & Discussion Points](#open-questions--discussion-points)
9. [References & Resources](#references--resources)

---

## Executive Summary

### 🎯 Goal
Develop a comprehensive, multi-tier scoring framework to rank and validate synthetic cell-type-specific regulatory sequences (enhancers/promoters) generated through directed evolution with oracle models.

### 🔴 Critical Issue Identified
**ISM (In Silico Mutagenesis) scores are missing** from design phase outputs → Current evaluation scores = NaN

- Design phase didn't save per-position importance scores
- Cannot weight TF motifs by functional relevance
- Blocks implementation of ISM-weighted scoring components

**Immediate action required:** Regenerate ISM scores for all 50 designed sequences

### ✅ What's Working
- TF motif scanning pipeline (FIMO algorithm, J. Vierstra PWM database)
- Motif detection successful (myotome: 41-50 motifs per sequence)
- Motif diversity metrics (8 unique TF families identified)
- Evaluation infrastructure in place

### 📊 Key Findings (Myotome 16hpf)
- **Dominant TF family:** C2H2 Zinc Finger (70% of motifs in both approaches)
- **Myotome-relevant TFs found:**
  - bHLH (weighted) → MyoD/Myf5 family
  - Homeodomain (weighted) → Pax3/Pax7
  - GATA (simple) → Muscle-specific GATA factors
- **Approach differences:**
  - Simple: Higher motif count (50), bZIP enrichment
  - Weighted: More myotome-specific TFs (Homeodomain, bHLH)

---

## Current Status

### Pipeline Overview

```
Phase 1: Design        Phase 2: Evaluation     Phase 3: Scoring (THIS DOC)
┌──────────────┐      ┌──────────────────┐    ┌─────────────────┐
│ Directed Evo │ ───> │ TF Motif         │ ─> │ Composite       │
│ (Oracle)     │      │ Scanning (FIMO)  │    │ Scoring         │
│              │      │                  │    │ Framework       │
│ 50 sequences │      │ ✓ Motifs found   │    │ ⚠ ISM missing   │
│ (25×2)       │      │ ⚠ ISM missing    │    │ ? Specificity   │
└──────────────┘      └──────────────────┘    └─────────────────┘
```

### Evaluation Outputs (Current)

**Per sequence (`results/.../evaluations/{celltype}_{approach}/`):**
- `motifs.csv` - All detected TF motifs with p-values, positions
- `evaluation_score.json` - Quality metrics (currently NaN due to missing ISM)
- `motif_logos/` - Visualization of top enriched TFs
- ~~`ism_heatmap.png`~~ - Not generated (no ISM scores)

**Current Score Components:**
| Component | Status | Value (Myotome) |
|-----------|--------|-----------------|
| Motif Diversity | ✅ Working | 8 unique TFs |
| Mean ISM Weight | ❌ Missing | 0.0 (NaN) |
| Mean Significance | ✅ Working | 4.4 (-log10 p-value) |
| Pathway Relevance | ⚠️ Placeholder | Not implemented |
| **Total Score** | ❌ NaN | Cannot compute |

---

## Multi-Tier Scoring Framework

### Philosophy: "Does it LOOK, FUNCTION, and USE known biology?"

We propose a **4-tier hierarchical scoring system** that combines structure-based metrics, functional predictions from oracle models, biological knowledge, and comparative benchmarking.

---

### **Tier 1: Structure-Based Scores**
**Question:** *"Does the sequence LOOK like a functional enhancer?"*

These metrics assess intrinsic sequence properties without requiring oracle predictions.

#### 1.1 Motif Composition Metrics

| Metric | Description | Implementation | Typical Range |
|--------|-------------|----------------|---------------|
| **Motif Diversity** | Number of unique TF families | ✅ Currently implemented | 5-15 TFs |
| **Motif Density** | Motifs per 100bp | `num_motifs / (seq_length/100)` | 10-30 motifs/100bp |
| **Motif Quality** | Mean PWM match score | Beyond p-value threshold | Score > 10 |
| **Motif Clustering** | Spatial distribution | Clustering coefficient, K-means | 2-5 clusters |

**Code Example:**
```python
def compute_motif_density(motifs_df, seq_length=200):
    """Compute motif density (motifs per 100bp)."""
    return len(motifs_df) / (seq_length / 100)

def compute_motif_clustering(motifs_df):
    """Assess spatial clustering of motifs."""
    positions = motifs_df['start'].values
    # Compute variance-to-mean ratio (VMR)
    # VMR > 1 = clustered, VMR = 1 = random, VMR < 1 = evenly spaced
    vmr = np.var(positions) / np.mean(positions) if np.mean(positions) > 0 else 0
    return vmr
```

#### 1.2 Motif Grammar & Syntax

**Biological insight:** TF binding sites aren't random—they follow spatial rules.

| Pattern | Biological Example | Detection Method |
|---------|-------------------|------------------|
| **Distance constraints** | MyoD-MEF2 spacing (10-50bp) | Pairwise distance matrix |
| **Strand orientation** | Convergent promoters | Strand bias analysis |
| **Cooperative clusters** | Enhanceosome architecture | Density-based clustering |
| **Forbidden overlaps** | Core motif collisions | Overlap detection |

**Implementation:**
```python
# Example: Check MyoD-MEF2 spacing in muscle enhancers
def check_tf_synergy_distance(motifs_df, tf_pair=('bHLH', 'MADS'),
                                min_dist=10, max_dist=50):
    """
    Check if TF pair has biologically meaningful spacing.

    Returns synergy score based on distance constraints.
    """
    tf1_motifs = motifs_df[motifs_df['motif_name'] == tf_pair[0]]
    tf2_motifs = motifs_df[motifs_df['motif_name'] == tf_pair[1]]

    synergy_score = 0
    for _, m1 in tf1_motifs.iterrows():
        for _, m2 in tf2_motifs.iterrows():
            distance = abs(m1['end'] - m2['start'])
            if min_dist <= distance <= max_dist:
                # Weight by proximity to optimal distance
                optimal_dist = (min_dist + max_dist) / 2
                proximity = 1 - abs(distance - optimal_dist) / optimal_dist
                synergy_score += proximity

    return synergy_score
```

#### 1.3 Sequence Composition

| Metric | Rationale | Typical Enhancer | Implementation |
|--------|-----------|------------------|----------------|
| **GC Content** | Regulatory regions ~40-60% | 40-60% | `gc_fraction = (G+C)/length` |
| **CpG Islands** | Promoter-associated | CpG_obs/CpG_exp > 0.6 | Use `cpg_predict` or custom |
| **Repeat Content** | Should be low | <10% | Mask with RepeatMasker |
| **Dinucleotide Freq** | Non-random patterns | Compare to genome | Chi-square test |

**Red Flags:**
- GC% < 30% or > 70% (compositional bias)
- High repeat content (low complexity)
- Homopolymer runs > 10bp (synthesis artifacts)

---

### **Tier 2: Oracle-Based Scores**
**Question:** *"Does the sequence FUNCTION like a cell-type-specific enhancer?"*

Leverage the Decima oracle model for functional predictions.

#### 2.1 ISM-Weighted Motif Importance ⚠️ **NEEDS IMPLEMENTATION**

**Critical missing component** - Currently blocking full evaluation.

**Biological rationale:**
Not all TF motifs are functional. ISM identifies which motifs actually impact predicted expression.

**Implementation Strategy:**
```python
# Step 1: Generate ISM scores for all sequences
def generate_ism_scores(sequence, model, celltype='myotome'):
    """
    Run In Silico Mutagenesis on sequence.

    For each position i:
        1. Mutate to all 3 alternative nucleotides
        2. Predict expression with model
        3. ISM[i] = |original_pred - mean(mutated_preds)|

    Returns:
        np.array of shape (seq_length,) with importance scores
    """
    original_pred = model.predict(sequence, celltype)
    ism_scores = np.zeros(len(sequence))

    for i, original_base in enumerate(sequence):
        alt_bases = [b for b in 'ATCG' if b != original_base]
        mut_preds = []
        for alt_base in alt_bases:
            mut_seq = sequence[:i] + alt_base + sequence[i+1:]
            mut_preds.append(model.predict(mut_seq, celltype))
        ism_scores[i] = abs(original_pred - np.mean(mut_preds))

    return ism_scores

# Step 2: Weight motifs by ISM importance
def compute_motif_ism_weight(motif, ism_scores):
    """
    Compute mean absolute ISM score over motif region.

    High ISM weight = functionally important motif
    Low ISM weight = likely "decoy" motif
    """
    start, end = motif['start'], motif['end']
    return np.mean(np.abs(ism_scores[start:end]))

# Step 3: ISM-weighted motif score
def ism_weighted_motif_score(motifs_df, ism_scores):
    """
    Score = Σ (motif_significance * ism_weight)

    Interpretation:
        - High score: Many significant motifs in high-ISM regions
        - Low score: Motifs in low-ISM regions (non-functional)
    """
    motifs_df['ism_weight'] = motifs_df.apply(
        lambda m: compute_motif_ism_weight(m, ism_scores), axis=1
    )

    # Weight by both p-value significance and ISM importance
    motifs_df['weighted_score'] = (
        -np.log10(motifs_df['pvalue']) * motifs_df['ism_weight']
    )

    return motifs_df['weighted_score'].sum()
```

**Action Item:**
```bash
# For each designed sequence, generate and save ISM scores
python scripts/design/generate_ism_scores.py \
    --input results/.../designs/{celltype}_{approach}/optimized_sequence.txt \
    --output results/.../designs/{celltype}_{approach}/ism_scores.npy \
    --model decima \
    --celltype {celltype}

# Then re-run evaluation with ISM scores
python scripts/evaluation/batch_evaluate_designs.py \
    --celltypes "myotome" \
    --load_ism_scores
```

#### 2.2 Cell-Type Specificity Score

**Critical metric:** We want myotome-SPECIFIC enhancers, not just myotome-ACTIVE.

**Approach:** Predict expression across all 25 celltypes, compute specificity.

```python
def compute_specificity_metrics(sequence, model, target_celltype='myotome'):
    """
    Predict across all celltypes, compute specificity metrics.

    Returns dict with multiple specificity measures.
    """
    # Predict for all 25 celltypes
    celltypes = [
        "adaxial cell", "brain", "common myeloid progenitor",
        "ectodermal cell", "floor plate", "hatching gland cell",
        "head mesenchyme", "heart", "hematopoietic system",
        "lateral mesoderm", "lens placode", "midbrain hindbrain boundary",
        "myotome", "neural crest", "neural tube", "notochord",
        "optic vesicle", "otic placode", "paraxial mesoderm",
        "periderm", "pronephros", "somite", "spinal cord neural tube",
        "telencephalon", "trigeminal placode"
    ]

    predictions = {}
    for ct in celltypes:
        predictions[ct] = model.predict(sequence, ct)

    target_expr = predictions[target_celltype]
    other_expr = [v for k, v in predictions.items() if k != target_celltype]

    metrics = {
        # 1. Fold enrichment over background
        'fold_enrichment': target_expr / np.mean(other_expr),

        # 2. Max off-target expression
        'max_off_target': max(other_expr),
        'max_off_target_ct': max(predictions, key=predictions.get),

        # 3. Specificity index (Z-score)
        'specificity_index': (target_expr - np.mean(other_expr)) / np.std(other_expr),

        # 4. Jensen-Shannon divergence from perfect specificity
        'js_divergence': jensenshannon(
            softmax(list(predictions.values())),
            one_hot_vector(target_celltype, len(celltypes))
        ),

        # 5. Gini coefficient (0=uniform, 1=specific)
        'gini_coefficient': gini(list(predictions.values())),

        # 6. Top-K specificity (target in top 3?)
        'rank': sorted(predictions.values(), reverse=True).index(target_expr) + 1,
    }

    return metrics

# Composite specificity score
def specificity_score(metrics):
    """
    Weighted combination of specificity metrics.

    Score range: 0-100
    """
    score = 0

    # Fold-enrichment component (max 30 points)
    fold_enrich = min(metrics['fold_enrichment'] / 10, 1.0) * 30

    # Rank component (max 30 points)
    rank_score = (26 - metrics['rank']) / 25 * 30  # Linear penalty for rank

    # Specificity index (max 20 points)
    spec_index = min(metrics['specificity_index'] / 3, 1.0) * 20

    # Gini coefficient (max 20 points)
    gini_score = metrics['gini_coefficient'] * 20

    return fold_enrich + rank_score + spec_index + gini_score
```

**Interpretation:**
- **Score > 80:** Highly specific (target >> off-targets)
- **Score 60-80:** Moderately specific (some off-target activity)
- **Score < 60:** Broad activity (not cell-type specific)

#### 2.3 Robustness & Stability Analysis

**Question:** How sensitive is the sequence to mutations?

**Why it matters:**
- Synthesis errors are inevitable (~1% error rate)
- Robust designs are more likely to work experimentally
- Identifies critical vs. redundant motifs

**Perturbation Experiments:**
```python
def analyze_robustness(sequence, model, celltype='myotome'):
    """
    Test sequence sensitivity to perturbations.

    Returns robustness metrics.
    """
    original_pred = model.predict(sequence, celltype)

    # 1. Single nucleotide variants (SNVs)
    snv_effects = []
    for i in range(len(sequence)):
        for alt_base in 'ATCG':
            if alt_base == sequence[i]:
                continue
            mut_seq = sequence[:i] + alt_base + sequence[i+1:]
            mut_pred = model.predict(mut_seq, celltype)
            delta = abs(original_pred - mut_pred)
            snv_effects.append({
                'position': i,
                'original': sequence[i],
                'mutation': alt_base,
                'delta_expression': delta
            })

    snv_df = pd.DataFrame(snv_effects)

    # 2. Motif knockout experiments
    motif_importance = {}
    for _, motif in motifs_df.iterrows():
        # Scramble motif region
        motif_seq = sequence[motif['start']:motif['end']]
        scrambled = ''.join(random.sample(motif_seq, len(motif_seq)))
        ko_seq = sequence[:motif['start']] + scrambled + sequence[motif['end']:]
        ko_pred = model.predict(ko_seq, celltype)

        motif_importance[motif['motif_id']] = abs(original_pred - ko_pred)

    # 3. Robustness metrics
    metrics = {
        'mean_snv_effect': snv_df['delta_expression'].mean(),
        'max_snv_effect': snv_df['delta_expression'].max(),
        'critical_positions': len(snv_df[snv_df['delta_expression'] > 0.5]),
        'robustness_score': 100 * (1 - snv_df['delta_expression'].mean()),
        'motif_redundancy': np.std(list(motif_importance.values())),
    }

    return metrics, snv_df, motif_importance
```

**Interpretation:**
- **High robustness (score > 80):** Many degenerate paths to function
- **Low robustness (score < 50):** Fragile, single-point-of-failure design

---

### **Tier 3: Biology-Informed Scores**
**Question:** *"Does the sequence USE known myotome regulatory logic?"*

Integrate domain knowledge from literature and databases.

#### 3.1 TF Co-Occurrence & Synergy Scoring

**Known myotome regulatory modules:**

| TF Pair | Biological Function | Evidence | Synergy Weight |
|---------|---------------------|----------|----------------|
| MyoD (bHLH) + MEF2 (MADS) | Essential muscle differentiation | [Molkentin 1995] | 10 |
| Pax3/7 (Homeo) + MyoD (bHLH) | Progenitor → differentiation | [Buckingham 2003] | 8 |
| Six1/4 (Homeo) + Eya | Somite specification | [Grifone 2005] | 7 |
| GATA4/5/6 + bHLH | Cardiac & skeletal muscle | [Molkentin 1997] | 6 |
| SRF (MADS) + myocardin | Smooth muscle | [Wang 2001] | 5 |

**Implementation:**
```python
# Define synergy rules
MYOTOME_SYNERGY_PAIRS = {
    ('bHLH', 'MADS'): {'weight': 10, 'min_dist': 10, 'max_dist': 50},
    ('Homeodomain', 'bHLH'): {'weight': 8, 'min_dist': 5, 'max_dist': 100},
    ('Homeodomain', 'Homeodomain'): {'weight': 5, 'min_dist': 15, 'max_dist': 60},
    ('GATA', 'bHLH'): {'weight': 6, 'min_dist': 20, 'max_dist': 80},
}

def compute_tf_synergy_score(motifs_df, synergy_pairs=MYOTOME_SYNERGY_PAIRS):
    """
    Score based on known TF synergistic interactions.

    Considers both co-occurrence and distance constraints.
    """
    total_score = 0

    for (tf1, tf2), params in synergy_pairs.items():
        motifs_1 = motifs_df[motifs_df['motif_name'] == tf1]
        motifs_2 = motifs_df[motifs_df['motif_name'] == tf2]

        if len(motifs_1) == 0 or len(motifs_2) == 0:
            continue

        # Check all pairwise distances
        for _, m1 in motifs_1.iterrows():
            for _, m2 in motifs_2.iterrows():
                distance = abs(m1['end'] - m2['start'])

                if params['min_dist'] <= distance <= params['max_dist']:
                    # Proximity kernel (closer to optimal = higher score)
                    optimal_dist = (params['min_dist'] + params['max_dist']) / 2
                    proximity = 1 - abs(distance - optimal_dist) / optimal_dist

                    # Weight by TF pair importance
                    pair_score = params['weight'] * proximity
                    total_score += pair_score

    return total_score

# Penalty for missing critical TFs
MYOTOME_REQUIRED_TFS = ['bHLH', 'MADS', 'Homeodomain']

def check_required_tfs(motifs_df, required=MYOTOME_REQUIRED_TFS):
    """
    Penalize absence of critical muscle TFs.

    Returns fraction of required TFs present.
    """
    present_tfs = set(motifs_df['motif_name'].unique())
    required_set = set(required)

    presence_score = len(present_tfs & required_set) / len(required_set)
    return presence_score * 100
```

**Myotome-Specific Concern:**
Current results show **MEF2 (MADS-box) is MISSING** in both approaches. This is surprising given its essential role in muscle differentiation. May indicate:
1. PWM database doesn't include MEF2
2. Sequences lack this critical motif (design issue)
3. MEF2 below p-value threshold

→ **Action:** Check if J. Vierstra database includes MEF2 motifs

#### 3.2 Pathway Enrichment Analysis

**Currently:** Placeholder function in evaluation pipeline

**Implementation Strategy:**

**Option A: ZFIN Gene Ontology**
```python
def annotate_motifs_with_zfin(motifs_df):
    """
    Map TF motifs → zebrafish TF genes → GO terms.

    Check enrichment for myotome-related terms:
        - "myotome development" (ZFA:0000024)
        - "muscle cell differentiation" (GO:0042692)
        - "somitogenesis" (GO:0001756)
    """
    # 1. Map motif IDs to TF genes
    motif_to_tf = load_motif_tf_mapping()  # From JASPAR or manual curation

    tf_genes = []
    for motif_id in motifs_df['motif_id'].unique():
        tf_genes.extend(motif_to_tf.get(motif_id, []))

    # 2. Query ZFIN for GO terms
    go_terms = query_zfin_go(tf_genes, species='zebrafish')

    # 3. Test enrichment
    myotome_go_terms = [
        'ZFA:0000024',  # myotome
        'GO:0042692',   # muscle cell differentiation
        'GO:0001756',   # somitogenesis
        'GO:0007517',   # muscle organ development
    ]

    enrichment = fisher_exact_test(go_terms, myotome_go_terms, genome_background)

    return enrichment
```

**Option B: FishEnrichR Integration**
```python
def run_fishenrichr(tf_genes):
    """
    Use FishEnrichR API for pathway analysis.

    Returns enriched pathways from:
        - KEGG Pathways
        - WikiPathways
        - GO Biological Process
    """
    import requests

    # Submit gene list
    url = "https://maayanlab.cloud/FishEnrichr/addList"
    payload = {'list': '\n'.join(tf_genes)}
    response = requests.post(url, data=payload)
    user_list_id = response.json()['userListId']

    # Get enrichment results
    url = f"https://maayanlab.cloud/FishEnrichr/enrich"
    params = {'userListId': user_list_id, 'backgroundType': 'GO_Biological_Process_2021'}
    results = requests.get(url, params=params).json()

    # Score based on "muscle" pathway hits
    muscle_pathways = [p for p in results if 'muscle' in p['term'].lower()]
    pathway_score = sum([p['combined_score'] for p in muscle_pathways])

    return pathway_score
```

#### 3.3 Evolutionary Conservation (Advanced)

**If multi-species data available:**

```python
def conservation_score(sequence, multi_species_alignment):
    """
    Score based on conservation of TF binding sites.

    Rationale: Functional motifs are under purifying selection.
    """
    # Align sequence to orthologs
    alignments = {
        'zebrafish': sequence,
        'medaka': align_to_medaka(sequence),
        'stickleback': align_to_stickleback(sequence),
        'mouse_myotome': align_to_mouse(sequence),
    }

    # Compute PhyloP or PhastCons scores
    conservation = compute_phylop(alignments)

    # Weight motifs by conservation
    motifs_df['conservation'] = motifs_df.apply(
        lambda m: np.mean(conservation[m['start']:m['end']]),
        axis=1
    )

    return motifs_df['conservation'].mean()
```

---

### **Tier 4: Comparative Ranking**
**Question:** *"How does this sequence compare to others?"*

#### 4.1 Within-Approach Comparison

```python
def rank_sequences_within_approach(approach='simple'):
    """
    Rank all 25 celltypes within an approach.

    Questions:
        - Does myotome rank in top 5? (validation)
        - Are scores correlated with oracle fitness?
        - Which celltypes have best/worst scores?
    """
    scores = {}
    for celltype in CELLTYPES_16HPF:
        eval_results = load_evaluation(celltype, approach)
        scores[celltype] = eval_results['total_score']

    # Rank and analyze
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    return pd.DataFrame(ranked, columns=['celltype', 'score'])
```

#### 4.2 Cross-Approach Comparison

**Already have infrastructure:** `scripts/analysis/compare_evaluations.py`

Key comparisons:
- Motif overlap (Jaccard index)
- TF family diversity
- Unique motifs per approach
- Score distributions (t-test, Wilcoxon)

#### 4.3 Benchmark Against Natural Enhancers

**Critical for validation:** How do synthetic sequences compare to real enhancers?

```python
def benchmark_against_natural(synthetic_seq, natural_enhancers):
    """
    Compare synthetic sequence to known myotome enhancers.

    Natural enhancer sources:
        - Literature (myoD promoter, mef2 enhancers)
        - VISTA Enhancer Browser (muscle expression)
        - EPDnew (zebrafish promoters)
    """
    # Run same motif scanning on natural enhancers
    natural_profiles = []
    for enhancer in natural_enhancers:
        motifs = scan_for_motifs(enhancer['sequence'])
        natural_profiles.append({
            'name': enhancer['name'],
            'motif_diversity': len(motifs['motif_name'].unique()),
            'tf_families': set(motifs['motif_name']),
            'motif_density': len(motifs) / len(enhancer['sequence']) * 100
        })

    # Compare synthetic to natural distribution
    synthetic_profile = {
        'motif_diversity': synthetic_motif_diversity,
        'tf_families': synthetic_tf_families,
        'motif_density': synthetic_motif_density
    }

    # Compute similarity scores
    similarity = {
        'cosine_similarity': cosine_sim(synthetic_profile, natural_mean),
        'percentile_rank': percentile_in_distribution(synthetic_profile, natural_profiles),
        'outlier_score': mahalanobis_distance(synthetic_profile, natural_profiles),
    }

    return similarity

# Curated myotome enhancers (TO DO: populate this list)
MYOTOME_ENHANCERS = [
    {'name': 'myoD_promoter', 'sequence': '...', 'reference': 'PMID:...'},
    {'name': 'mef2ca_enhancer', 'sequence': '...', 'reference': 'PMID:...'},
    # Add more from literature search
]
```

---

## Proposed Composite Scoring Function

### Weighted Formula

Based on the multi-tier framework, we propose:

```
TOTAL_SCORE (0-100) =
    0.30 × Oracle_Specificity_Score      [Tier 2.2]
  + 0.25 × ISM_Weighted_Motif_Score      [Tier 2.1]
  + 0.20 × TF_Synergy_Score              [Tier 3.1]
  + 0.15 × Motif_Grammar_Score           [Tier 1.2]
  + 0.10 × Robustness_Score              [Tier 2.3]
```

### Rationale for Weights

| Component | Weight | Justification |
|-----------|--------|---------------|
| **Oracle Specificity** | 30% | Primary goal is cell-type-specific expression; oracle is trained model |
| **ISM-Weighted Motifs** | 25% | Distinguishes functional from non-functional motifs; oracle-derived |
| **TF Synergy** | 20% | Incorporates known biology; critical for interpretability |
| **Motif Grammar** | 15% | Structural plausibility; catches artifacts |
| **Robustness** | 10% | Practical consideration; ensures experimental viability |

**Oracle-heavy weighting (55% total):** We have a trained sequence-to-function model—USE IT.

### Score Interpretation

| Score Range | Interpretation | Recommendation |
|-------------|----------------|----------------|
| **90-100** | Exceptional | TOP PRIORITY for synthesis & validation |
| **80-89** | Excellent | High confidence, recommend testing |
| **70-79** | Good | Likely functional, validate computationally first |
| **60-69** | Moderate | Some concerns, investigate before synthesis |
| **50-59** | Marginal | Significant issues, likely not worth testing |
| **< 50** | Poor | Do not synthesize; redesign recommended |

### Component Breakdown Table

| Component | Formula | Max Score | Current Status |
|-----------|---------|-----------|----------------|
| Specificity | `specificity_metrics → weighted_composite` | 30 | ⚠️ Need to implement |
| ISM-Weighted | `Σ(motif_sig × ism_weight)` | 25 | ❌ ISM scores missing |
| TF Synergy | `Σ(pair_weight × proximity_kernel)` | 20 | ⚠️ Need to implement |
| Motif Grammar | `distance_score + clustering + orientation` | 15 | ⚠️ Partially implemented |
| Robustness | `100 × (1 - mean_snv_effect)` | 10 | ⚠️ Need to implement |

---

## Implementation Roadmap

### **Priority 1: Critical Blockers** (This Week)

#### 1.1 Generate ISM Scores 🔥 **HIGHEST PRIORITY**

**Why:** Unlocks ISM-weighted scoring (currently NaN)

**Implementation:**
```bash
# Create script to generate ISM scores
# Location: scripts/design/generate_ism_scores.py

# Run for all 50 sequences (25 celltypes × 2 approaches)
for celltype in ${CELLTYPES[@]}; do
    for approach in simple weighted; do
        python scripts/design/generate_ism_scores.py \
            --sequence results/.../designs/${celltype}_${approach}/optimized_sequence.txt \
            --model decima \
            --celltype "${celltype}" \
            --output results/.../designs/${celltype}_${approach}/ism_scores.npy
    done
done

# Re-run evaluation with ISM scores
python scripts/evaluation/batch_evaluate_designs.py --load_ism_scores
```

**Compute Requirements:**
- ~5 min per sequence (200bp × 3 mutations × 200 positions = 120K predictions)
- 50 sequences × 5 min = 4-5 hours total
- GPU recommended for speed

**Effort:** Low (implementation) + Medium (compute time)
**Impact:** 🔥 **CRITICAL** - Enables 25% of composite score

---

#### 1.2 Implement Cell-Type Specificity Scoring

**Why:** Core validation metric—we need SPECIFIC enhancers

**Implementation:**
```python
# Extend scripts/evaluation/evaluate_sequence.py

def compute_specificity_score(sequence, model, target_celltype):
    """
    Predict across all 25 celltypes, compute specificity.

    Returns dict with:
        - fold_enrichment
        - specificity_index
        - rank
        - gini_coefficient
        - composite_score (0-100)
    """
    # Implementation as shown in Tier 2.2
    pass

# Integrate into evaluation pipeline
results['specificity'] = compute_specificity_score(
    sequence, model, celltype
)
```

**Effort:** Medium (needs multi-celltype prediction)
**Impact:** 🔥 **HIGH** - Enables 30% of composite score

---

### **Priority 2: Foundation Components** (Next Week)

#### 2.1 Curate Ground Truth Myotome Enhancers

**Why:** Need benchmarks to calibrate scoring

**Tasks:**
1. **Literature search:**
   - PubMed: "zebrafish myotome enhancer" OR "myoD promoter danio"
   - Focus on experimentally validated enhancers with reporter assays

2. **Database mining:**
   - VISTA Enhancer Browser: Filter for muscle/somite at 16-24hpf
   - EPDnew: Zebrafish promoters for myogenic genes
   - FishTFDB: Known TF binding sites

3. **Create curated list:**
   - Minimum 5 enhancers
   - Include: sequence, source, validation method, reference
   - Format: JSON or CSV

**Deliverable:** `data/myotome_enhancers_curated.csv`

**Effort:** Medium (manual curation + literature review)
**Impact:** **HIGH** (critical for validation)

---

#### 2.2 Implement TF Synergy Scoring

**Why:** Incorporates known muscle regulatory logic

**Implementation:**
```python
# Add to scripts/evaluation/evaluate_sequence.py

# Define muscle-specific synergy rules
MYOTOME_SYNERGY_PAIRS = {
    ('bHLH', 'MADS'): {'weight': 10, 'min_dist': 10, 'max_dist': 50},
    ('Homeodomain', 'bHLH'): {'weight': 8, 'min_dist': 5, 'max_dist': 100},
    # ... more pairs
}

def compute_tf_synergy_score(motifs_df, synergy_pairs):
    # Implementation as shown in Tier 3.1
    pass
```

**Effort:** Low (scoring logic straightforward)
**Impact:** Medium (adds biological interpretability)

---

### **Priority 3: Enhancement Features** (This Month)

#### 3.1 Motif Grammar Analysis

- Implement distance constraint checking
- Strand bias analysis
- Clustering coefficient computation
- Forbidden pattern detection

**Effort:** Medium
**Impact:** Medium

---

#### 3.2 Robustness/Sensitivity Analysis

- SNV perturbation experiments
- Motif knockout experiments
- Critical position identification

**Effort:** Medium-High (computationally intensive)
**Impact:** Medium (practical validation)

---

#### 3.3 Natural vs. Synthetic Comparison

- Run motif scanning on curated natural enhancers
- Compare TF profiles, motif diversity, grammar patterns
- Compute similarity scores

**Effort:** Low (after curated enhancers ready)
**Impact:** High (validation metric)

---

### **Priority 4: Future Enhancements**

#### 4.1 Pathway Enrichment Integration

- Implement ZFIN GO term enrichment
- Integrate FishEnrichR API
- Map motifs → TF genes → pathways

#### 4.2 Evolutionary Conservation

- Multi-species alignment (zebrafish, medaka, mouse)
- PhyloP/PhastCons scoring
- Conservation-weighted motifs

#### 4.3 Experimental Validation

- Design reporter constructs (top 5 sequences)
- Zebrafish injection experiments
- Quantify specificity & strength

---

## Validation Strategy

### Computational Validation (In Silico)

| Validation Type | Method | Pass Criteria |
|-----------------|--------|---------------|
| **Cross-celltype specificity** | Predict all 25 celltypes | Fold-enrichment > 3× |
| **Motif profile similarity** | Compare to natural enhancers | Cosine similarity > 0.7 |
| **Robustness** | SNV perturbation | Mean effect < 20% |
| **Hold-out test** | Train separate model on holdout | Correlation > 0.6 |
| **Score distribution** | Compare simple vs. weighted | Statistical significance (p < 0.05) |

### Experimental Validation (Wet Lab)

**When budget available:**

#### Reporter Assay Protocol

1. **Clone sequences:**
   - Top 5 simple + Top 5 weighted designs
   - Positive control: Known myoD enhancer
   - Negative control: Scrambled sequence

2. **Construct reporters:**
   - Sequence → minimal promoter → GFP
   - Gateway cloning or Gibson assembly

3. **Zebrafish injection:**
   - Inject into 1-cell stage embryos
   - ~100 embryos per construct
   - Image at 16hpf

4. **Quantification:**
   - **ON-target:** % embryos with myotome GFP expression
   - **OFF-target:** Expression in other tissues
   - **Intensity:** Mean fluorescence in myotome region
   - **Pattern:** Spatial localization

#### Success Metrics

| Metric | Gold Standard | Good | Acceptable | Poor |
|--------|---------------|------|------------|------|
| **ON-target rate** | >70% | 50-70% | 30-50% | <30% |
| **Specificity ratio** | >10:1 | 5-10:1 | 2-5:1 | <2:1 |
| **Intensity (rel. to control)** | >100% | 50-100% | 25-50% | <25% |

---

## Case Study: Myotome Results

### Current Findings

**Sequences evaluated:** 2 (myotome simple, myotome weighted)

#### TF Family Enrichment

| TF Family | Simple Count | Weighted Count | Known Myotome Role |
|-----------|--------------|----------------|-------------------|
| **C2H2 Zinc Finger** | 35 (70%) | 29 (71%) | Diverse roles; some muscle-specific (KLF family) |
| **bHLH** | 0 | 1 | ✅ **CRITICAL** - MyoD/Myf5 master regulators |
| **Homeodomain** | 0 | 2 | ✅ **CRITICAL** - Pax3/Pax7 progenitors |
| **GATA** | 1 | 0 | ✅ Muscle-specific GATA4/5/6 |
| **Ets** | 4 | 2 | Cofactor; somite patterning |
| **bZIP** | 3 | 0 | AP-1 family; remodeling |
| **AP-2** | 4 | 2 | Neural crest & epidermis |
| **MADS (MEF2)** | 0 | 0 | ⚠️ **MISSING** - Expected but not found |

### Biological Interpretation

#### ✅ **Positive Signals**

1. **Weighted approach captures critical myotome TFs:**
   - bHLH (MyoD/Myf5) - Master muscle regulators
   - Homeodomain (Pax3/Pax7) - Myogenic progenitors
   - Suggests similarity-weighted loss helped avoid generic sequences

2. **Simple approach has broader TF profile:**
   - More bZIP, AP-2, Ets motifs
   - May represent earlier developmental stage
   - Or more promiscuous enhancer activity

3. **C2H2_ZF dominance is plausible:**
   - Largest TF family (~700 in human genome)
   - Includes muscle-specific members (KLF, Sp family)
   - May provide fine-tuning of expression

#### ⚠️ **Concerns & Red Flags**

1. **MEF2 (MADS-box) is completely absent:**
   - MEF2 is ESSENTIAL for muscle differentiation
   - Works synergistically with MyoD
   - Possible explanations:
     a) J. Vierstra PWM database lacks MEF2 motifs
     b) Sequences don't have MEF2 sites (design failure)
     c) MEF2 motifs present but below p-value threshold (0.0001)

   → **Action:** Check database contents, try relaxed threshold

2. **ISM scores are missing → Cannot assess functional importance:**
   - Don't know if C2H2_ZF motifs are functional or "decoy"
   - Cannot distinguish critical from redundant motifs

   → **Action:** Generate ISM scores immediately

3. **No comparison to natural myotome enhancers:**
   - Don't know if this motif profile is typical
   - No baseline for "good" vs. "bad" sequences

   → **Action:** Curate known enhancers for benchmarking

### Comparison: Simple vs. Weighted

| Feature | Simple | Weighted | Winner |
|---------|--------|----------|--------|
| **Total motifs** | 50 | 41 | Simple (higher) |
| **Motif diversity** | 8 TF families | 8 TF families | Tie |
| **Myotome-specific TFs** | GATA | bHLH + Homeodomain | **Weighted** ✅ |
| **Biological plausibility** | Generic/promiscuous | More muscle-specific | **Weighted** ✅ |

**Preliminary conclusion:** Weighted approach appears more promising for myotome-specific design.

---

## Open Questions & Discussion Points

### 1. Do you have ISM scores from the design phase?

**Current status:** No - ISM scores not saved during optimization

**Options:**
- **A) Regenerate ISM scores post-hoc** (recommended)
  - Run ISM on final sequences using Decima model
  - Save as `.npy` files alongside designs
  - Re-run evaluation pipeline

- **B) Modify design pipeline to save ISM**
  - For future design runs
  - Add ISM score tracking to optimization loop

**Question for you:** Can we access the Decima model to regenerate ISM? Or do we need to re-run design?

---

### 2. What's your validation strategy?

**In silico only, or planning wet-lab experiments?**

**If in silico only:**
- Focus on computational metrics (specificity, benchmarking)
- Cross-validation with held-out data
- Compare to literature-reported enhancers

**If planning wet-lab:**
- How many sequences can you synthesize? (Budget constraint)
- Reporter assay (GFP) or endogenous locus (CRISPR)?
- What's your timeline for experimental validation?

**This affects scoring priorities:**
- Wet-lab → Emphasize robustness, synthesizability
- In silico only → Focus on oracle predictions, benchmarking

---

### 3. Are there known myotome enhancers you can benchmark against?

**Do you have:**
- Published myotome enhancer sequences?
- Validated myoD/mef2/pax7 regulatory regions?
- ATAC-seq or ChIP-seq data for myotome-specific chromatin?

**If yes:**
- Share sequences/references
- We'll run same motif scanning
- Compare TF profiles as validation

**If no:**
- I can help with literature curation
- VISTA Enhancer Browser search
- EPDnew zebrafish promoter database

---

### 4. What's more important: Specificity or Expression Level?

**Trade-off:**
- **High specificity, low expression:** Very clean signal, but weak
- **Lower specificity, high expression:** Strong signal, but leaky

**For reporter assays:**
- Need sufficient expression level to detect (>50% of positive control)
- But want minimal off-target (ideally <10% of on-target)

**For therapeutic applications:**
- Specificity is paramount (avoid side effects)
- Can boost expression with multiple enhancer copies

**Question for you:** What's your target application? This affects scoring weights.

---

### 5. How many sequences can you synthesize/test?

**Budget considerations:**

| Number | Validation Strategy | Recommendations |
|--------|---------------------|-----------------|
| **1-2** | Best candidates only | Top-scoring simple + weighted |
| **5-10** | Top hits + controls | Top 3-5 + positive/negative controls |
| **20-50** | Comprehensive screen | All 25 celltypes, both approaches |

**This affects:**
- How conservative to be with scoring thresholds
- Whether to focus on "safe bets" vs. "high-risk high-reward"
- Ranking strategy (top-N selection)

---

## References & Resources

### Scientific Literature

**Myotome Development & Regulation:**
1. Buckingham M. (2003). "How the leopard gets its spots: Hox genes and myogenesis." *Genes Dev*. 17(6):674-83.
2. Molkentin JD, Black BL, Martin JF, Olson EN. (1995). "Cooperative activation of muscle gene expression by MEF2 and myogenic bHLH proteins." *Cell*. 83(7):1125-36.
3. Grifone R, Kelly RG. (2007). "Heartening news for head muscle development." *Trends Genet*. 23(8):365-9.

**Enhancer Design & Synthetic Biology:**
4. De Boer CG et al. (2019). "Deciphering eukaryotic gene-regulatory logic with 100 million random promoters." *Nat Biotechnol*.
5. Rossi A et al. (2021). "Genetic compensation induced by deleterious mutations but not gene knockdowns." *Nature*. 524:230-233.

**TF Motif Analysis:**
6. Vierstra J et al. (2020). "Global reference mapping of human transcription factor footprints." *Nature*. 583:729-736.
7. Grant CE, Bailey TL, Noble WS. (2011). "FIMO: scanning for occurrences of a given motif." *Bioinformatics*. 27(7):1017-8.

### Databases & Tools

**Motif Databases:**
- J. Vierstra Consensus PWMs (used in pipeline)
- JASPAR 2024 (alternative)
- CIS-BP (comprehensive TF database)

**Zebrafish Resources:**
- ZFIN (Zebrafish Information Network): https://zfin.org
- FishEnrichR: https://maayanlab.cloud/FishEnrichr/
- VISTA Enhancer Browser: https://enhancer.lbl.gov/
- EPDnew (zebrafish promoters): https://epd.epfl.ch/

**Analysis Tools:**
- gReLu (motif scanning): Already integrated
- pymemesuite (FIMO backend): v0.1.0-a3
- Decima oracle model: Your trained model

### Internal Documentation

- `WORKFLOW.md` - Complete 3-phase pipeline documentation
- `SEQUENCE_EVALUATION_README.md` - Evaluation technical details
- `PHASE2_MOTIF_ANALYSIS_PLAN.md` - Original motif analysis plan
- `scripts/evaluation/evaluate_sequence.py` - Core evaluation module
- `scripts/analysis/compare_evaluations.py` - Comparison framework

---

## Next Steps

**Immediate Actions (This Week):**
1. ☐ Discuss open questions with collaborators
2. ☐ Generate ISM scores for all 50 sequences
3. ☐ Implement cell-type specificity scoring
4. ☐ Re-run evaluation with ISM scores

**Short-term (Next 2 Weeks):**
5. ☐ Curate known myotome enhancers (lit search + databases)
6. ☐ Implement TF synergy scoring
7. ☐ Compare synthetic vs. natural enhancer profiles
8. ☐ Run cross-celltype specificity analysis

**Medium-term (This Month):**
9. ☐ Implement motif grammar analysis
10. ☐ Robustness/perturbation experiments
11. ☐ Complete composite scoring function
12. ☐ Rank all 50 sequences, select top candidates

**Long-term (Future Work):**
13. ☐ Pathway enrichment integration (ZFIN/FishEnrichR)
14. ☐ Experimental validation (reporter assays)
15. ☐ Iterate based on wet-lab results
16. ☐ Expand to other celltypes/timepoints

---

**Document Version:** 1.0
**Last Updated:** December 10, 2025
**Status:** Draft - Awaiting Discussion

---
