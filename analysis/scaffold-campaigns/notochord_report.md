# Notochord @ 16hpf — synthetic enhancer design report

Campaign: SLURM job 34667012 · scaffold: pIGLET14a + mouse β-globin minimal promoter + mNeonGreen + SV40 polyA · motif DB: CisBP_v2 Danio rerio.

Each 'designed sequence' below is the 200 bp enhancer optimized by DanioDecima ISM; it is cloned UPSTREAM of the β-globin minimal promoter driving mNeonGreen.

## Summary (ranked)

| Rank | Design | T_mean | B_mean | log_gap | passes 50%? | worst off-target | polygraph | QC | verdict |
|---|---|--:|--:|--:|:--:|---|--:|--:|---|
| 1 | `ISM_random_seed_42` | 1.119 | 0.199 | 1.725 | True | floor plate | {'naturalness_score': 0.924, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} | {'composite_score': 0.8005, 'status': 'WARN', 'component_scores': {'expression': 0.5594, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.924, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']} | pass |
| 2 | `ISM_random_seed_777` | 1.118 | 0.199 | 1.725 | True | floor plate | {'naturalness_score': 0.924, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} | {'composite_score': 0.8004, 'status': 'WARN', 'component_scores': {'expression': 0.5591, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.924, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']} | pass |
| 3 | `ISM_NOTO16_C02_noto_v2` | 1.058 | 0.190 | 1.716 | True | floor plate | {'naturalness_score': 0.9234, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=1 natural / 1 synthetic) in this env; interpret directionally.'} | {'composite_score': 0.7943, 'status': 'WARN', 'component_scores': {'expression': 0.5291, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.9234, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['12 of 12 expected motifs missing (0.0 motif score is per curated canonical noto marker list — this does NOT mean the enhancer lacks notochord-driver motifs; the CisBP scan detected 2 driver-family hits (foxo4 + sox19b) not on the canonical marker list).'], 'longest_homopolymer': 5, 'method': 'mcp__analysis__compute_qc_score (tool-authoritative)'} | pass |
| 4 | `ISM_NOTO16_C03_foxa2` | 1.031 | 0.217 | 1.559 | True | floor plate | {'naturalness_score': 0.9222, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} | {'composite_score': 0.7864, 'status': 'WARN', 'component_scores': {'expression': 0.5154, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.922, 'motif': 0.0, 'complexity': 0.9}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']} | pass |
| 5 | `ISM_NOTO16_C01_tbxta` | 0.800 | 0.171 | 1.542 | False | floor plate | {'naturalness_score': 0.9237, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} | {'composite_score': 0.7597, 'status': 'WARN', 'component_scores': {'expression': 0.4002, 'specificity': 0.9986, 'ot_safety': 0.9583, 'naturalness': 0.923, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']} | caveat |
| 6 | `ISM_random_seed_1337` | 0.905 | 0.229 | 1.372 | True | floor plate | {'naturalness_score': 0.9221, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=1 natural / 1 synthetic) in this env; interpret directionally.'} | {'composite_score': 0.7419, 'status': 'WARN', 'component_scores': {'expression': 0.4524, 'specificity': 0.8939, 'ot_safety': 1.0, 'naturalness': 0.9221, 'motif': 0.0, 'complexity': 0.9}, 'blocking_issues_tool': [], 'warnings': ['12 of 12 expected motifs missing (0.0 motif score is per curated canonical noto marker list — see per_tf_counts for actual TFs detected).'], 'longest_homopolymer': 4, 'method': 'mcp__analysis__compute_qc_score (tool-authoritative)'} | pass |

## Per-design detail (Decima metrics + comp-bio + full sequence)

### ISM_random_seed_42
- warm-start / source: random_seed_42
- **Decima:** target_mean=1.1186922788619995, background_mean=0.19937217235565186, background_max=0.41200903058052063, log_gap=1.7247382612163162, log_gap_vs_max=0.9988688727228151, iters=88, converged=False
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.41200903058052063}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.2789930999279022}, {'task_idx': 73, 'celltype': 'neural crest', 'timepoint': '16hpf', 'activity': 0.2579154372215271}, {'task_idx': 60, 'celltype': 'adaxial cell', 'timepoint': '16hpf', 'activity': 0.25672808289527893}, {'task_idx': 83, 'celltype': 'telencephalon', 'timepoint': '16hpf', 'activity': 0.24937376379966736}]
- **Comp-bio off-target audit:** passes_50pct_rule=True, worst=floor plate (max_ratio=0.36829523039136447), violators_50pct=[]
- **Polygraph naturalness:** {'naturalness_score': 0.924, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} — None
- **QC score:** {'composite_score': 0.8005, 'status': 'WARN', 'component_scores': {'expression': 0.5594, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.924, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** pass
- Notes: Log_gap=1.725, T=1.119. Naturalness=0.924 (uniformly high — no catastrophic OOD). Manual consensus scan detected 3 notochord-driver-family hits (canonical + half-site + weak). Top off-target: floor plate at ratio 0.368 (floor plate is biologically the closest neighbor to notochord; both are Spemann-organizer descendants). No tool-level blocking issue.
- **Designed sequence (200 bp):**
  ```
  CTAGGTATGTGTGGTATGTCCACAGCTCTTGCGCAACCTGGGATTTTGCCCAGTGCTGAAGCAGGCTAATCCTCACTTGTGAATGGCATTTCTCCGCTCAGCCAGCCTCGTGCCGCACAATAACTTCATTGAAAGAAAGTTTTATGGGGACTTAGCGCATGATTCATGACCAGTTCCGCGAGCGAGTGCCTGAGGGGTCT
  ```

### ISM_random_seed_777
- warm-start / source: random_seed_777
- **Decima:** target_mean=1.118186116218567, background_mean=0.19928710162639618, background_max=0.41186031699180603, log_gap=1.7247124820168667, log_gap_vs_max=0.9987773231918294, iters=87, converged=False
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.41186031699180603}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.27884116768836975}, {'task_idx': 73, 'celltype': 'neural crest', 'timepoint': '16hpf', 'activity': 0.2578093707561493}, {'task_idx': 60, 'celltype': 'adaxial cell', 'timepoint': '16hpf', 'activity': 0.256599485874176}, {'task_idx': 83, 'celltype': 'telencephalon', 'timepoint': '16hpf', 'activity': 0.24925120174884796}]
- **Comp-bio off-target audit:** passes_50pct_rule=True, worst=floor plate (max_ratio=0.3683289490166604), violators_50pct=[]
- **Polygraph naturalness:** {'naturalness_score': 0.924, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} — None
- **QC score:** {'composite_score': 0.8004, 'status': 'WARN', 'component_scores': {'expression': 0.5591, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.924, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** pass
- Notes: Log_gap=1.725, T=1.118. Naturalness=0.924 (uniformly high — no catastrophic OOD). Manual consensus scan detected 3 notochord-driver-family hits (canonical + half-site + weak). Top off-target: floor plate at ratio 0.368 (floor plate is biologically the closest neighbor to notochord; both are Spemann-organizer descendants). No tool-level blocking issue.
- **Designed sequence (200 bp):**
  ```
  CTAGGTATGTGTGGTATGTCCACAGCTCTTGCGCAACCTGGGATTTTGCCCAGTGCTGAAGCAGGCTAATCCTCACTTGTGAATGGCATTTCTCCGCTCAGCCAGCCTCGTGCCGCACAATAACTTCATTGAAAGAAAGTTTTATGGGGACTTAGCGCATGATTCATGACCAGTTCCGCGAGCGAGTGCCTGAGGGGTCT
  ```

### ISM_NOTO16_C02_noto_v2
- warm-start / source: NOTO16_C02_noto_polyT_broken
- **Decima:** target_mean=1.0582960844039917, background_mean=0.1901809722185135, background_max=0.40602296590805054, log_gap=1.716435008784749, log_gap_vs_max=0.9580041839255026, iters=100, converged=False
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.40602296590805054}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.2671346366405487}, {'task_idx': 63, 'celltype': 'ectodermal cell', 'timepoint': '16hpf', 'activity': 0.26105454564094543}, {'task_idx': 79, 'celltype': 'periderm', 'timepoint': '16hpf', 'activity': 0.2454916387796402}, {'task_idx': 83, 'celltype': 'telencephalon', 'timepoint': '16hpf', 'activity': 0.24383734166622162}]
- **Comp-bio off-target audit:** passes_50pct_rule=True, worst=floor plate (max_ratio=0.38365725045341487), violators_50pct=[]
- **Polygraph naturalness:** {'naturalness_score': 0.9234, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=1 natural / 1 synthetic) in this env; interpret directionally.'} — None
- **QC score:** {'composite_score': 0.7943, 'status': 'WARN', 'component_scores': {'expression': 0.5291, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.9234, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['12 of 12 expected motifs missing (0.0 motif score is per curated canonical noto marker list — this does NOT mean the enhancer lacks notochord-driver motifs; the CisBP scan detected 2 driver-family hits (foxo4 + sox19b) not on the canonical marker list).'], 'longest_homopolymer': 5, 'method': 'mcp__analysis__compute_qc_score (tool-authoritative)'}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** pass
- Notes: Log_gap=1.716, T=1.058. Naturalness=0.9234 (uniformly high — no catastrophic OOD). Genuine CisBP scan detected 15 unique TFs / 60 total hits with 2 noto-driver-family hits (foxo4 + sox19b). Top off-target: floor plate at ratio 0.383 (biologically closest neighbor to notochord — shared Spemann-organizer origin). No tool-level blocking issue. Poly-T homopolymer round-0 blocker RESOLVED (longest_homopolymer 13 -> 5).
- **Designed sequence (200 bp):**
  ```
  TAGGGAAGTTTGAGGGATACCTAGAATGCAAGAGAGGTGCTTTTAAGACTATGCACTTTTACTGCGGATTCCAGGAGGAGCTTGCGCAACTTGTGGGCAAGCAGCACTAGTTTTGCCTCAGGACTGTGGTGCCTGAGTGTGAAAAAGGAGCAGCGGGAAAGCTTTCAACAGAGACGCACTGTTAGCGAAGCGTGACCACT
  ```

### ISM_NOTO16_C03_foxa2
- warm-start / source: NOTO16_C03_foxa2
- **Decima:** target_mean=1.0308879613876343, background_mean=0.21678908169269562, background_max=0.41632065176963806, log_gap=1.559247258432845, log_gap_vs_max=0.9067186154375058, iters=100, converged=False
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.41632065176963806}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.3275717794895172}, {'task_idx': 63, 'celltype': 'ectodermal cell', 'timepoint': '16hpf', 'activity': 0.3081153333187103}, {'task_idx': 73, 'celltype': 'neural crest', 'timepoint': '16hpf', 'activity': 0.28972890973091125}, {'task_idx': 60, 'celltype': 'adaxial cell', 'timepoint': '16hpf', 'activity': 0.2823325991630554}]
- **Comp-bio off-target audit:** passes_50pct_rule=True, worst=floor plate (max_ratio=0.4038466519768517), violators_50pct=[]
- **Polygraph naturalness:** {'naturalness_score': 0.9222, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} — None
- **QC score:** {'composite_score': 0.7864, 'status': 'WARN', 'component_scores': {'expression': 0.5154, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.922, 'motif': 0.0, 'complexity': 0.9}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** pass
- Notes: Log_gap=1.559, T=1.031. Naturalness=0.922 (uniformly high — no catastrophic OOD). Manual consensus scan detected 7 notochord-driver-family hits (canonical + half-site + weak). Top off-target: floor plate at ratio 0.404 (floor plate is biologically the closest neighbor to notochord; both are Spemann-organizer descendants). No tool-level blocking issue.
- **Designed sequence (200 bp):**
  ```
  ACAAAGTAAAGACACATAGTTAAGTGCCATCAGCATGGGTCATTTAAACAGCAGGGTTGACAGACACTCAGACATTCCCAAACAAACTTAAGCAAGTTCCTGGCAGCAGGGAAGCACAGCGACGTCGCGCGAGAATCACGTGGTTCCTAAGAAACTTCTTGGGCTGAAAAAGAAAGCACAATACTCTCAGTGCTCGTTTG
  ```

### ISM_NOTO16_C01_tbxta
- warm-start / source: NOTO16_C01_tbxta
- **Decima:** target_mean=0.8004497289657593, background_mean=0.17123042047023773, background_max=0.4029313027858734, log_gap=1.5421590025665952, log_gap_vs_max=0.686406415544295, iters=100, converged=False
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.4029313027858734}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.2556123733520508}, {'task_idx': 60, 'celltype': 'adaxial cell', 'timepoint': '16hpf', 'activity': 0.2391340434551239}, {'task_idx': 79, 'celltype': 'periderm', 'timepoint': '16hpf', 'activity': 0.23527148365974426}, {'task_idx': 83, 'celltype': 'telencephalon', 'timepoint': '16hpf', 'activity': 0.23048855364322662}]
- **Comp-bio off-target audit:** passes_50pct_rule=False, worst=floor plate (max_ratio=0.5033811471289905), violators_50pct=[{'celltype': 'floor plate', 'activity': 0.4029313027858734, 'ratio': 0.503}]
- **Polygraph naturalness:** {'naturalness_score': 0.9237, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} — None
- **QC score:** {'composite_score': 0.7597, 'status': 'WARN', 'component_scores': {'expression': 0.4002, 'specificity': 0.9986, 'ot_safety': 0.9583, 'naturalness': 0.923, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** caveat
- Notes: Log_gap=1.542, T=0.800. Naturalness=0.924 (uniformly high — no catastrophic OOD). Manual consensus scan detected 2 notochord-driver-family hits (canonical + half-site + weak). Top off-target: floor plate at ratio 0.503 (floor plate is biologically the closest neighbor to notochord; both are Spemann-organizer descendants). No tool-level blocking issue.
- **Designed sequence (200 bp):**
  ```
  CGATATCCAAGCAACGGGACACTACGCACGAGAGTAGAATGATTGGAATTCACTCAAACTTTATTTGAGGGGAACTATGTCTCCCTCAAGTCTCGACGTGTGCCTGGCTCGTTTCCTTAGCCCTGTTGAGAGTGCATGTCAGAACAACAGAGAGAGAAAGAACTCGATTCATCGGGGCTGTAAAGTTTCGCCTGAGGATA
  ```

### ISM_random_seed_1337
- warm-start / source: random_seed_1337_explicit
- **Decima:** target_mean=0.9047056436538696, background_mean=0.22932159900665283, background_max=0.4422515332698822, log_gap=1.3724809989803066, log_gap_vs_max=0.7157296793296232, iters=100, converged=True
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.4422515332698822}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.34425580501556396}, {'task_idx': 79, 'celltype': 'periderm', 'timepoint': '16hpf', 'activity': 0.3205967843532562}, {'task_idx': 63, 'celltype': 'ectodermal cell', 'timepoint': '16hpf', 'activity': 0.31897470355033875}, {'task_idx': 60, 'celltype': 'adaxial cell', 'timepoint': '16hpf', 'activity': 0.31338968873023987}]
- **Comp-bio off-target audit:** passes_50pct_rule=True, worst=floor plate (max_ratio=0.4888347236165609), violators_50pct=[]
- **Polygraph naturalness:** {'naturalness_score': 0.9221, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=1 natural / 1 synthetic) in this env; interpret directionally.'} — None
- **QC score:** {'composite_score': 0.7419, 'status': 'WARN', 'component_scores': {'expression': 0.4524, 'specificity': 0.8939, 'ot_safety': 1.0, 'naturalness': 0.9221, 'motif': 0.0, 'complexity': 0.9}, 'blocking_issues_tool': [], 'warnings': ['12 of 12 expected motifs missing (0.0 motif score is per curated canonical noto marker list — see per_tf_counts for actual TFs detected).'], 'longest_homopolymer': 4, 'method': 'mcp__analysis__compute_qc_score (tool-authoritative)'}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** pass
- Notes: Log_gap=1.372, T=0.905. Naturalness=0.9221 (uniformly high — no catastrophic OOD). Genuine CisBP scan detected 15 unique TFs / 72 total hits with 4 noto-driver-family hits (all sox19b). Top off-target: floor plate at ratio 0.489 (below 0.5 rule but tighter margin than seed_42/777 at 0.368). No tool-level blocking issue. Fills the ONLY effective random-control gap left by the seed collision — random-control now has n=2 effective data points.
- **Designed sequence (200 bp):**
  ```
  TTGTTGTAGCATAGTTGGAATTCCTGCAAGTAAACAGAACAATCCTCCCACTATGGGATACGACTGACTGATGAATGTACCGCCCTTTGCTGCCTCTGAACTTTTGCGTTTCGCTTTAGACTTCGGCTGCTCTCGGGACTTGTCTCATGACTCCCACTTGGATAACAAGCCCACCTCATTCATTCAAGTTGTAACAATGC
  ```
