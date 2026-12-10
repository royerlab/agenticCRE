# Negative controls for the notochord reporter panel

The wet-lab collaborator sent five dinucleotide-shuffled versions of the validated notochord
enhancer and asked which one to order as the negative control. This directory holds
the two tests that answer that, the inputs, and the raw output.

**Recommendation: order `scram1`. Take `scram4` as a second if the panel has room.
Do not order `scram3`.**

| Candidate | DanioDecima 16 hpf | CIS-BP | Verdict |
|---|---|---|---|
| **scram1** | T=0.388, 1.24× over background, the lowest notochord drive of the five | 57 hits, 0.2nd percentile of the shuffle null — the motif-poorest | **Order this one** |
| scram4 | T=0.089, the quietest in absolute terms, 1.53× | 150 hits, 19th percentile | Acceptable second |
| scram5 | T=0.404, 1.22× | 140 hits, 16th percentile | No reason to prefer it |
| scram2 | T=1.227 — not inert; it raises expression in every cell type | 117 hits, 9th percentile | Avoid: high absolute signal |
| scram3 | T=0.388, 1.44× | 3 T-box hits at 3 positions | **Exclude** |

`scram3` carries three T-box matches at positions 48, 81 and 174. T-box is the
family the notochord design is built on, so a shuffle that rebuilt it is the one
control that can fail for a reason the experiment cannot distinguish from a leak.
The collaborator excluded it on their own motif count; both databases agree.

## What ran

Two independent passes over the same 10 sequences: the collaborator's 6, plus the 4 committed
notochord designs as positives. The scan set is `sequences/scan_set.fa`.

**FIMO**, MEME Suite 5.5.5 (`module load meme/5.5.5`), against CIS-BP v2
*Danio rerio* (5,298 matrices), `--thresh 1e-4 --text`, both strands, two background
models (uniform and the database's own). Output in `fimo/`.

**DanioDecima**, both checkpoints, 200 bp insert in the pIGLET14a reporter scaffold
(mouse β-globin minP 129 bp + mNeonGreen + SV40 polyA, 852 bp cargo), 524 kb window,
full task vector. SLURM job 37736586, 52 s on an H200. Harness in `decima/`.

## DanioDecima, Zebrahub checkpoint, 16 hpf

16 hpf is the stage the designs were optimised at. These designs peak at 2 dpf, where
the gap collapses — do not read the best-stage row.

| Sequence | Role | T | Background | log_gap | T/B | Off-target >50% |
|---|---|--:|--:|--:|--:|--:|
| ISM_random_seed_42 | positive, lab-validated | 1.512 | 0.387 | +1.362 | 3.90× | 0/24 |
| ISM_NOTO16_C02_noto_v2 | positive | 1.535 | 0.382 | +1.390 | 4.01× | 0/24 |
| scram1 | control | 0.388 | 0.312 | +0.216 | 1.24× | 24/24 |
| scram2 | control | 1.227 | 1.017 | +0.187 | 1.21× | 24/24 |
| scram3 | control | 0.388 | 0.269 | +0.367 | 1.44× | 22/24 |
| scram4 | control | 0.089 | 0.058 | +0.426 | 1.53× | 20/24 |
| scram5 | control | 0.404 | 0.332 | +0.197 | 1.22× | 24/24 |

The two scales separate cleanly. Both positives sit near 4× notochord over
background with no cell type above half the target mean. All five scrambles sit
between 1.21× and 1.53× with 20–24 of 24 background cell types above that line,
which is the signature of a sequence that is not notochord-specific.

The DanioCell checkpoint (1,047 tasks, stage bin 14–21) preserves the ordering:
positives T=0.407 and 0.551 at log_gap +1.658 with 3–4 off-targets of 73; the
scrambles T=0.075–0.327 at log_gap +0.754 to +1.263 with 14–21 of 73.

**`scram2` is not transcriptionally inert.** Its background mean is 1.017 against
0.31–0.39 for the others. It has the lowest notochord ratio of all seven sequences
and the highest absolute expression — it raises output everywhere rather than in the
notochord. That makes it the wrong shape for a negative control, even though the
ratio looks reassuring.

## FIMO against CIS-BP v2

A dinucleotide-shuffled 200 bp sequence is not motif-free. The null is 2,000 shuffled
200 bp sequences scanned the same way: median 231 hits, mean 275, sd 172, 5th–95th
percentile 98–618, range 46–1467. The null lives at
`/hpc/projects/data.science/yangjoon.kim/motif_nulls/cisbp_v2_danio_dinuc_shuffle_2000/`.
The question is therefore a rate against that null, not presence against absence.

| Sequence | Role | Total hits | Null percentile | Notochord-specific | T-box (ta/tb) | T-box positions |
|---|---|--:|--:|--:|--:|---|
| ISM_random_seed_42 | positive | 431 | 86.9 | 37 | 0 | — |
| ISM_NOTO16_C02_noto_v2 | positive | 202 | 39.0 | 8 | 3 | 125, 135 |
| scram1 | control | 57 | 0.2 | 1 | 1 | 11 |
| scram2 | control | 117 | 9.1 | 0 | 0 | — |
| scram3 | control | 101 | 5.4 | 4 | 3 | 48, 81, 174 |
| scram4 | control | 150 | 19.1 | 20 | 0 | — |
| scram5 | control | 140 | 15.8 | 7 | 0 | — |

"Notochord-specific" counts hits from matrices whose factors pass the database-share
rule below: `ta`, `tb`, `foxa1`, `foxa2`, `foxa3`.

### Three limits that belong in the methods

**Hit count does not predict activity.** The two positives score within 2% of each
other on DanioDecima while differing two-fold in total hits, in opposite directions
on T-box. `ISM_NOTO16_C01_tbxta`, also a positive, returns 93 hits — fewer than four
of the five scrambles. Read this table for which scramble kept notochord grammar,
never as a ranking of function.

**CIS-BP cannot test either designed site.** The database holds no `foxh1` matrix and
no `rbpj`. At the FoxH1 window (68–75) FIMO returns 58 OTX/PITX homeodomain hits; at
the Su(H) window (78–83) it returns SOX hits. Neither is evidence about the site that
was designed.

**A panel count cannot carry a tissue claim.** CIS-BP builds most zebrafish matrices
by transferring a measured matrix across DNA-binding-domain homology, so one matrix
maps to a median of 6 factors and up to 108. `noto` alone claims 706 matrices, 13.3%
of the database. Keep only factors below ~5% database share — that keeps `ta` (0.21%),
`tb` (0.30%) and `foxa1/2/3` (~1%), and drops `noto`. The control run makes the point:
scored the naive way, `ISM_NOTO16_C02_noto_v2` returns 33 hits on a pancreas panel
against 13 on notochord, and `scram5` returns 27 on hindbrain against 5 on notochord.

**One more caveat on selection.** The collaborator's five scrambles are not a random draw from
the shuffle null — they sit at the 0.2nd to 19th percentile, which is the low tail.
They were already filtered for being motif-poor. Their counts describe the filter as
much as the sequences.

## Provenance

The collaborator's FASTA came from the collaborator's file itself, not from the PDF.
All six records are 200 bp at 51.5% GC with 8 CpGs. Their `original_synthetic_notochord
_enhancer_200bp` is byte-identical to the committed `ISM_random_seed_42`
(md5 `85c88ae60aa1ece866904eb9ba1d1e2a`); `sequences/scan_set.fa` asserts that rather
than assuming it.

The scoring harness runs a reconciliation gate before it reports any control number:
it rescores the parent design and compares against the committed row. At 16 hpf
against `designs_rescored_piglet14a_corrected_spacer.csv` the rescore reproduces —
T 1.511980 vs 1.512471, B 0.387440 vs 0.387483, log_gap 1.361620 vs 1.361829, maximum
absolute difference 4.9e-4. The gate itself printed FAIL, quoted in
`decima/run_provenance.md`, because it was hardcoded against the superseded
`designs_rescored_piglet14a.csv`
(30 bp leader, 876 bp cargo) and at the best stage rather than 16 hpf. The harness was
right and the reference row was stale. Anything rescoring these designs must compare
against the corrected-spacer file at 16 hpf.

### Incidental finding

`ISM_random_seed_42` and `ISM_random_seed_777` in
`analysis/scaffold-campaigns/sequences/notochord_final_sequences.fasta` share one md5.
That panel holds 5 unique sequences, not 6, which is why the two carry identical
committed scores. Not fixed here — it needs its own decision about which name to keep.

## Files

```
sequences/gordon_controls.fa   the collaborator's 6 records, verbatim from the collaborator's file
sequences/scan_set.fa          10 unique sequences with role annotations
fimo/hits_uniform.tsv          FIMO, uniform background (the headline table)
fimo/hits_nrdb.tsv             FIMO, database background — same ordering
decima/score_negative_controls.py   scoring harness, both checkpoints
decima/submit_score.sbatch     SLURM wrapper (4 G and 15 min is enough; 16 G was over-asked)
decima/negctrl_scores.csv      10 sequences x 2 checkpoints x all notochord stages
decima/run_provenance.md       checkpoint paths, task counts, the reconciliation gate
report.html                    standalone report for sharing
```
