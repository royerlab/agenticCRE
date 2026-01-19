# Parallelized Genome-Wide Prediction - READY TO RUN! 🚀

## ✅ What We've Implemented

All files for the **49-job parallelized prediction pipeline** are ready:

### Core Modules
1. **`src/agenticcre/analysis/genome_wide_predictor.py`**
   - GenomeWidePredictor class with batch processing
   - Lazy model loading (60-90s per job)
   - Checkpoint/resume support via NPZ files
   - Error handling with NaN fallback

2. **`scripts/predict_single_batch.py`**
   - Worker script for each SLURM array job
   - Processes 512 genes per batch
   - Saves predictions to batch_{idx:03d}.npz
   - Comprehensive logging and error reporting

3. **`scripts/submit_parallel_prediction.sh`**
   - SLURM array job submission (49 jobs)
   - Genomepy cache isolation (prevents race conditions)
   - GPU resource allocation (A100/H100/H200)
   - 2-hour time limit (actual: 4-8 minutes per job)

4. **`scripts/consolidate_predictions.py`**
   - Merges 49 batch NPZ files into final CSV
   - Validation of all batch completion
   - Summary statistics and QC checks
   - Final output: promoter_activity_matrix.csv (25,048 × 304)

5. **`scripts/test_single_batch.sh`**
   - Quick validation test (batch 0 only)
   - Run before full 49-job submission

### Data Preparation ✅
- Gene metadata: `results/all_promoters_analysis/gene_metadata.csv` (25,048 genes)
- Promoter sequences: `results/all_promoters_analysis/promoter_sequences.fa` (25,048 × 200bp)
- QC report: `results/all_promoters_analysis/qc_report.txt`

---

## 🧪 Testing Workflow (Recommended)

### Option 1: Test Single Batch First (Recommended)
```bash
# Test with just batch 0 (512 genes, ~4-8 minutes)
bash scripts/test_single_batch.sh

# Verify output
ls -lh results/all_promoters_analysis/batches/batch_000.npz

# If successful, proceed to full run (Option 2)
```

### Option 2: Full 49-Job Parallel Run
```bash
# Submit all 49 jobs (25,048 genes total)
sbatch scripts/submit_parallel_prediction.sh

# Monitor progress
squeue -u $USER --array
watch -n 5 'ls -1 results/all_promoters_analysis/batches/*.npz | wc -l'

# Check specific job logs
tail -f reports/pred_<JOB_ID>_<ARRAY_TASK_ID>.log

# After all jobs complete (49 batch files exist)
ls -1 results/all_promoters_analysis/batches/*.npz | wc -l  # Should be 49

# Consolidate results
python scripts/consolidate_predictions.py \
    --output results/all_promoters_analysis \
    --n-batches 49

# Verify final output
ls -lh results/all_promoters_analysis/promoter_activity_matrix.csv
head results/all_promoters_analysis/promoter_activity_matrix.csv
```

---

## ⏱️ Expected Timeline

### Test Run (Single Batch)
- **Batch 0 only:** 4-8 minutes
- **Output:** batch_000.npz (512 genes × 304 tasks)

### Full Parallelized Run (49 Jobs)
```
Per-job breakdown:
  Model init:        60-90s
  Context load:      10-30s
  Predictions:       51-102s (512 genes × 100-200ms)
  Save checkpoint:   1-2s
  ──────────────
  Total per job:     ~4-8 minutes

Wall-clock time:     ~5-10 minutes (all 49 jobs in parallel)
Consolidation:       ~1-2 minutes
════════════════
Total end-to-end:    ~10-15 minutes
```

**Speedup vs serial:** 10-20× faster! 🚀

---

## 📊 Expected Outputs

### Batch Checkpoints (Intermediate)
```
results/all_promoters_analysis/batches/
├── batch_000.npz  # Genes 0-511 × 304 tasks (~600 KB)
├── batch_001.npz  # Genes 512-1023 × 304 tasks
├── ...
└── batch_048.npz  # Genes 24,576-25,047 × 304 tasks
```

### Final Output
```
results/all_promoters_analysis/
└── promoter_activity_matrix.csv  # 25,048 genes × 304 tasks (~150-200 MB)
```

---

## 🔍 Quality Control Checklist

### Before Submission
- [x] Sanity check data copied to results/all_promoters_analysis/
- [x] All scripts created and executable
- [x] Checkpoint directory accessible

### During Execution
- [ ] Monitor job array status: `squeue -u $USER --array`
- [ ] Check batch completion: `ls results/all_promoters_analysis/batches/*.npz | wc -l`
- [ ] Watch for failed jobs (non-zero exit codes)

### After Completion
- [ ] All 49 batch NPZ files exist
- [ ] promoter_activity_matrix.csv created
- [ ] Matrix dimensions: 25,048 rows × 304 columns
- [ ] Check for NaN values (<1% expected)
- [ ] Prediction values in reasonable range

### Biological Validation
- [ ] Sample muscle genes (myod1, myogenin) - check patterns
- [ ] Sample housekeeping genes (actb, gapdh) - expect ubiquitous activity
- [ ] Sample tissue-specific TFs - expect tissue-specific patterns

---

## 🚨 Troubleshooting

### If Test Fails
1. Check environment: `conda activate gReLu && python --version`
2. Verify checkpoint accessible: `ls -d /hpc/scratch/group.data.science/mathias.voges/...`
3. Check GPU available: `nvidia-smi`
4. Review error logs in script output

### If Jobs Fail
1. Check job logs: `cat reports/pred_<JOB_ID>_<ARRAY_TASK_ID>.err`
2. Identify failed batch indices
3. Resubmit specific jobs: `sbatch --array=<FAILED_IDX> scripts/submit_parallel_prediction.sh`
4. Resume from checkpoints (already completed batches skipped automatically)

### If Consolidation Fails
1. Check all 49 batches exist: `ls results/all_promoters_analysis/batches/*.npz | wc -l`
2. Identify missing batches
3. Rerun missing batches individually
4. Retry consolidation

---

## 📁 File Locations

### Created Files
```
src/agenticcre/analysis/genome_wide_predictor.py
scripts/predict_single_batch.py
scripts/submit_parallel_prediction.sh
scripts/consolidate_predictions.py
scripts/test_single_batch.sh
```

### Data Files
```
results/all_promoters_analysis/
├── gene_metadata.csv
├── promoter_sequences.fa
├── qc_report.txt
├── batches/          # Will be created during run
└── promoter_activity_matrix.csv  # Final output
```

### Log Files
```
reports/pred_<JOB_ID>_<ARRAY_TASK_ID>.log  # Standard output
reports/pred_<JOB_ID>_<ARRAY_TASK_ID>.err  # Standard error
```

---

## 🎯 Next Steps

1. **Test single batch:**
   ```bash
   bash scripts/test_single_batch.sh
   ```

2. **If test succeeds, submit full run:**
   ```bash
   sbatch scripts/submit_parallel_prediction.sh
   ```

3. **Monitor and consolidate:**
   ```bash
   # Wait for all 49 jobs to complete
   python scripts/consolidate_predictions.py \
       --output results/all_promoters_analysis \
       --n-batches 49
   ```

4. **Review predictions with user before clustering**

---

## 🎉 Ready to Go!

All implementation files are in place. The pipeline is ready to predict activity for **25,048 genes across 304 celltype-timepoint tasks** in ~10-15 minutes wall-clock time.

Run the test, then submit the full array when ready! 🚀
