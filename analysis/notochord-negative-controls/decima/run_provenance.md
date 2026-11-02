# Run provenance — SLURM job 37736586, 2026-10-29

Lines lifted from the job log. The repo does not track `slurm_*.out`, so the parts
that identify the run are kept here.

```
host=gpu-h-3 job=37736586 gpu=NVIDIA H200

[zebrahub] arm verified: {'init_mode': 'pretrained', 'n_tasks': 304,
                          'pretrained_source': 'decima-human', 'replicate': '0', 'seed': '42'}
  Checkpoint: /hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/
              decima_experiments_20250618_111138/
              pretrained_decima-human_rep0_lr3e-05_seed42/version_0/checkpoints/epoch=5-step=5514.ckpt
  Region: chr14:32662413-33186701   Length: 524288 bp
[zebrahub] tasks=304 ct_col=zebrafish_anatomy_ontology_class_fine stage_col=timepoint
           celltypes=154 stages=10 minP=129 cargo=852
[zebrahub] notochord stages: ['2dpf','5dpf','10hpf','12hpf','14hpf','16hpf','19hpf','24hpf']

[daniocell] arm verified: {'init_mode': 'pretrained', 'n_tasks': 1047,
                           'pretrained_source': 'decima-human', 'replicate': '0', 'seed': '42'}
  Checkpoint: /hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/
              daniocell_experiments_20260406_114453/
              pretrained_decima-human_rep0_lr3e-05_seed42/version_0/checkpoints/epoch=8-step=7263.ckpt
[daniocell] tasks=1047 ct_col=identity.super stage_col=stage.group
            celltypes=152 stages=14 minP=129 cargo=852

=== RECONCILIATION: parent vs committed job 37567063 ===
{"checked": true, "stage": "2dpf", "rescored_T": 2.24402, "committed_T": 1.1187,
 "abs_diff_T": 1.12532, "rescored_log_gap": 0.57048, "committed_log_gap": 1.7247,
 "abs_diff_log_gap": 1.15422, "tolerance": 0.05, "reproduces": false}
```

The gate printed FAIL because of its two hardcoded choices, not because the harness
is wrong: it compared at the best stage (2 dpf) instead of the design stage (16 hpf),
and against the superseded `designs_rescored_piglet14a.csv` (30 bp leader, 876 bp
cargo). Against `designs_rescored_piglet14a_corrected_spacer.csv` at 16 hpf the
rescore reproduces to 4.9e-4. See the README.

`seff 37736586`: COMPLETED, 52 s wall, 371.63 MB peak RSS (2.3% of the 16 G asked),
CPU efficiency 15.4%. Next run: `--mem=4G --cpus-per-task=2 --time=00:15:00`.
