# Muscle Enhancer Design Jobs - Submission Summary

**Date:** 2025-11-21
**Purpose:** Execute both gReLU and zebrafish-specific approaches for muscle enhancer design

---

## Jobs Submitted

### Job 1: gReLU Approach (Fast)
- **Job ID:** 24821026
- **Status:** PENDING → will run when GPU available
- **Script:** `scripts/submit_grelu_design.sh`
- **Expected runtime:** ~10-15 minutes
- **Output directory:** `reports/muscle_promoters_gReLu/`
- **GPU requirement:** 1 GPU, 32GB RAM

### Job 2: Zebrafish-Specific Approach (Genomic Context)
- **Job ID:** 24821009
- **Status:** RUNNING (started at 10:06:13)
- **Script:** `scripts/submit_zebrafish_design.sh`
- **Expected runtime:** ~1-2 hours
- **Output directory:** `reports/muscle_promoters_decima_zf/`
- **GPU requirement:** 1 GPU, 32GB RAM

---

## Monitoring Jobs

### Check Job Status
```bash
# Quick status check
squeue -u $USER

# Detailed status
sacct -j 24821026,24821009 --format=JobID,JobName,State,Start,Elapsed,NodeList

# Watch in real-time
watch -n 5 'squeue -u $USER'
```

### Check Job Logs

**gReLU approach:**
```bash
# Standard output
tail -f reports/muscle_promoters_gReLu/slurm_24821026.log

# Errors
tail -f reports/muscle_promoters_gReLu/slurm_24821026.err
```

**Zebrafish-specific:**
```bash
# Standard output
tail -f reports/muscle_promoters_decima_zf/slurm_24821009.log

# Errors
tail -f reports/muscle_promoters_decima_zf/slurm_24821009.err
```

---

## Expected Outputs

### gReLU Approach
**Directory:** `reports/muscle_promoters_gReLu/`

Files:
- `muscle_enhancer_14_19hpf.fasta` - Designed sequences
- `muscle_enhancer_results.txt` - Detailed results
- `slurm_24821026.log` - Job execution log
- `slurm_24821026.err` - Error log (empty if successful)

### Zebrafish-Specific Approach
**Directory:** `reports/muscle_promoters_decima_zf/`

Files:
- `zebrafish_muscle_enhancer_16hpf.fasta` - Designed sequences + full construct
- `zebrafish_muscle_enhancer_results.txt` - Detailed results
- `zebrafish_muscle_enhancer_opt_history.csv` - Iteration-by-iteration history
- `slurm_24821009.log` - Job execution log
- `slurm_24821009.err` - Error log (empty if successful)

---

## What Each Approach Designs

### gReLU Approach
- **Target:** Myotome + somite + adaxial cells at 14-19 hpf
- **Off-targets:** Brain, heart, neural tube, neural crest, notochord
- **Sequence length:** 200 bp
- **Max iterations:** 20
- **Loss function:** SimpleLoss (target - 0.5 × off-target)
- **Output:** Element sequence only

### Zebrafish-Specific Approach
- **Target:** Myotome at 16 hpf
- **Background:** All other cell types at 16 hpf
- **Sequence length:** 200 bp element
- **Cargo:** EBFP (750 bp) for experimental validation
- **Max iterations:** 50 (with early stopping)
- **Loss function:** Specificity (target_mean - background_mean)
- **Output:** Element + EBFP construct (950 bp total)

---

## Troubleshooting

### If Jobs Fail

1. **Check error logs:**
   ```bash
   tail -50 reports/muscle_promoters_gReLu/slurm_*.err
   tail -50 reports/muscle_promoters_decima_zf/slurm_*.err
   ```

2. **Common issues:**
   - **Conda not found:** Fixed in current scripts
   - **Module not found:** Fixed - created virtual_lab package
   - **GPU out of memory:** Reduce batch size or sequence length
   - **Checkpoint not found:** Check path in scripts

3. **Resubmit failed job:**
   ```bash
   # gReLU approach
   sbatch scripts/submit_grelu_design.sh

   # Zebrafish-specific
   sbatch scripts/submit_zebrafish_design.sh
   ```

### If Jobs Are Stuck in Queue

Check GPU availability:
```bash
sinfo -p gpu
```

See your position in queue:
```bash
squeue -p gpu -o "%.10i %.9P %.8j %.8u %.2t %.10M %.6D %R"
```

---

## Post-Job Analysis

### Compare Results

Once both jobs complete, compare:

1. **Sequence similarity:**
   ```python
   from Bio import SeqIO

   grelu_seq = SeqIO.read('reports/muscle_promoters_gReLu/muscle_enhancer_14_19hpf.fasta', 'fasta')
   zf_seq = SeqIO.read('reports/muscle_promoters_decima_zf/zebrafish_muscle_enhancer_16hpf.fasta', 'fasta')

   # Compare sequences
   similarity = sum(a == b for a, b in zip(grelu_seq, zf_seq)) / len(grelu_seq)
   print(f"Sequence similarity: {similarity:.1%}")
   ```

2. **Score improvements:**
   - Check `*_results.txt` files
   - Compare baseline vs optimized scores

3. **Optimization trajectories:**
   - Zebrafish approach has CSV with iteration history
   - Can plot convergence curves

---

## Next Steps

### When Jobs Complete:

1. **Review designed sequences:**
   ```bash
   cat reports/muscle_promoters_gReLu/muscle_enhancer_14_19hpf.fasta
   cat reports/muscle_promoters_decima_zf/zebrafish_muscle_enhancer_16hpf.fasta
   ```

2. **Compare approaches:**
   - Score improvements
   - Number of mutations
   - Target vs off-target activities

3. **Choose sequence for experimental validation:**
   - Use zebrafish-specific construct (includes EBFP cargo)
   - Extract from FASTA:
     ```bash
     grep -A1 "full_construct_for_cloning" \
       reports/muscle_promoters_decima_zf/zebrafish_muscle_enhancer_16hpf.fasta
     ```

4. **Experimental validation:**
   - Order gene block (950 bp: element + EBFP)
   - Clone into expression vector
   - Inject into zebrafish embryos (1-cell stage)
   - Image EBFP fluorescence at 14-19 hpf
   - Quantify myotome-specific expression

---

## Files Modified

### Scripts Updated:
1. `scripts/design_muscle_enhancer.py` - Updated output directory
2. `scripts/design_muscle_enhancer_zebrafish.py` - Updated output directory

### Scripts Created:
1. `scripts/submit_grelu_design.sh` - Slurm submission for gReLU
2. `scripts/submit_zebrafish_design.sh` - Slurm submission for zebrafish

### Packages Created:
1. `src/virtual_lab/__init__.py` - Virtual lab package
2. `src/virtual_lab/agent.py` - Base Agent class

### Directories Created:
1. `reports/muscle_promoters_gReLu/` - gReLU outputs
2. `reports/muscle_promoters_decima_zf/` - Zebrafish outputs

---

## Documentation

For more details:
- **Approach comparison:** `ZEBRAFISH_DECIMA_OPTION.md`
- **Technical details:** `technical_details.md`
- **How-to guide:** `HOW_TO_RUN_MUSCLE_DESIGN.md`
- **Organism clarification:** `ORGANISM_NAMING_CLARIFICATION.md`

---

**Jobs submitted successfully! Monitor progress with the commands above.** 🚀
