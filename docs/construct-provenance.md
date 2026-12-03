# Reporter scaffold provenance and limits

The default scaffold uses the 129 bp mouse beta-globin minimal promoter,
`GCAAAC` minP-to-mNeonGreen spacer (a Kozak sequence), 711 bp mNeonGreen,
and the registry's 135 bp SV40 polyA sequence: 852 bp modeled cargo.
The compatibility field `transcript_leader` names the spacer after the cloned
promoter fragment; it does **not** establish the biological TSS or full 5′ UTR.

Independent sequence extraction on 2026-10-01 from the seven returned GenBank
maps under `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation/constructs`
found six exact minP copies, each followed by `GCAAAC` then the exact registry FP.
The three NOTO_v2 maps have minP at 2473–2601 and FP at 2608 (1-based).
The Hs_T3 map has minP at 2682–2810 and FP at 2817; both MHB maps match
NOTO coordinates. The promoter-proximal control has no minP. File SHA-256 hashes
and extracted coordinates are in `data/construct_map_verification.json`.
Regenerate it with `python scripts/constructs/verify_reporter_maps.py /path/to/constructs`.
The verifier requires Biopython (`pip install "biopython>=1.80"`), which is also
included in `pip install -e ".[dev]"` so CI runs the GenBank regression.
The verifier requires unique forward-strand, non-origin-spanning registry parts,
which these source maps provide; other layouts require explicit normalization.
These are sequence-map observations, not measurements of transcription initiation.

The old 30 bp value `GGAGCGCCAGCTGGAGGTGCAGGTGCAGCA` belongs to another vector
lineage (see the corrected provenance in issue #341). It is not a fabricated
sequence, but does not match these ordered minP-bearing maps. Historical default
runs scored 876 bp cargo. To reproduce that scaffold explicitly at registry level,
use `build_scaffold(leader="GGAGCGCCAGCTGGAGGTGCAGGTGCAGCA")`.
The bare EBFP legacy mode is unchanged. Previously published predictions and
DanioCell temporal profiles need rerunning before making claims for this corrected
scaffold; the reported Zebrahub shift is not a universal correction factor.

## SDK and MCP semantics

Omitted cargo, or exactly the EBFP default sentinel, selects the realistic scaffold.
`cargo_seq=""`, any other cargo, or `fp_name` with `cargo_seq=""` selects
bare-element placement without minP. This preserves historical predictions and
now emits a warning both as a Python warning and in `scaffold_warning`.
`fp_name` alone retains its existing conflict error with the nonempty cargo default.
Set `legacy_scaffold=True` to acknowledge bare-element placement explicitly.
This flag does not select a locus: use `insertion_site="MHB_default"` as well
to reproduce the chr4 EBFP baseline. Results record actual branch, lengths,
sequence hashes, locus name, and the placement assumption. MCP exposes the flag;
`return_full=True` exposes checkpoint-ordered per-task predictions for off-target
analysis. Match indices with the same checkpoint's task metadata.

## Importing a reporter map

`agenticcre design --cassette-file` reads a single local FASTA or GenBank record.
The CLI identifies registry parts by sequence and shows their coordinates when
asking for missing settings. The user chooses the editable enhancer interval,
the integrated cassette interval within a plasmid, and the zebrafish genomic
insertion site. The orchestrator confirms this context with the experimental
goal in the interactive design plan. GenBank parsing uses Biopython.

The supported cassette contains up to 2,000 upstream regulatory bases, a forward
registry minimal promoter, a 0–100 bp spacer, a forward registry fluorescent
protein, a 0–100 bp linker and one terminal registry SV40 polyA sequence. The
importer records the orientation of the polyA match and preserves the bases as
supplied. This records sequence identity and orientation only. Both file
intervals are contiguous and 1-based inclusive. The genomic insertion site is
a separate coordinate supplied by the construct registry.

For example, in the archived `5_NOTO_v2_ISM_NOTO16_C02_noto_v2_mNeongreen_tol2_v2.gb`
map, bases 2273–2472 are the 200 bp immediately upstream of the minimal promoter.
Selecting bases 2273–3500 as the modeled cassette retains the six-base spacer,
mNeonGreen, the 47 bases following the reporter, and the reverse-oriented SV40
match. To model this cassette at pIGLET14a, run

```bash
agenticcre design "Optimize the editable enhancer for zebrafish notochord at 16 hpf" \
  --cassette-file 5_NOTO_v2_ISM_NOTO16_C02_noto_v2_mNeongreen_tol2_v2.gb \
  --cassette-interval 2273-3500 --editable-interval 2273-2472 \
  --cassette-site pIGLET14a --output results/notochord-reporter
```

Both ISM and Ledidi start from the supplied element. Each model call places the full
selected cassette at the registered genomic site with every base outside the
editable interval fixed. A verified selected result includes the original
cassette identity, intervals, site and executed objective in `design_result.json`.
Look for `checkpoint_provenance` in the prediction and optimizer results for
the weight file the worker loaded. The CPU dry-run records its simulated
oracle there. The CLI saves the reconstructed insert as
`optimized_cassette.fasta` under `--output`.

### Internal agent dry-run and launch check

Internal reporter testing temporarily uses **Ledidi**. From an installed source
checkout, run the live SDK agent against the CPU fixture and a synthetic reporter.
Use a new output directory and an authenticated agent account.

```bash
python scripts/validation/cassette_agent_dry_run.py --optimizer ledidi --output results/cassette-ledidi-01
```

The dry-run uses an agent session and simulated activity scores. It checks the
optimizer call and the exported cassette against the supplied editable interval.
For internal runs of `agenticcre design`, select `--optimizer ledidi` explicitly.
Ledidi starts once from the imported interval. The optimizer returns its hard
sequence score as `objective_mode=simple` (target minus mean background) by default.
For a log-gap run, add `--cassette-ledidi-objective log_gap` to either the
agent dry-run above or the `design` command. The optimizer uses
`ln(target + 0.1) − ln(background + 0.1)` for gradient updates and final scoring.
During training, its loss combines a squared deviation from the specificity
setpoint with an edit penalty. Compare the baseline and edited sequence using
the same score.

**Before launch**, change `INTERNAL_TEST_OPTIMIZER` in
`scripts/validation/cassette_agent_dry_run.py` back to **`ism`**. Clear any
`AGENTICCRE_DEFAULT_OPTIMIZER=ledidi` override and repeat the cassette smoke
test with the restored default. Run the installed DanioDecima optimization
pilot on the intended checkpoint and verify the optimizer in the tool trace and
the fixed bases in the export. [Installed pilot](reference/danio-optimization-pilot.md)

## TSS remains unvalidated (#342)

Current placement ends the cloned minP at the model's anchor; it does not locate
an experimentally measured +1. Results explicitly report
`tss_validation_status="unvalidated_modeling_assumption"` and
`placement_anchor="minimal_promoter_3prime_end"`. No default coordinate changed.
TATA spacing alone cannot establish the correct TSS in this reporter or tissue.

A sensitivity experiment should hold enhancer, corrected spacer, FP, polyA,
checkpoint, locus, background window, task selection and objective epsilon fixed,
and translate the entire construct relative to a fixed model anchor by 0, +48,
and +53 bp (the latter two correspond to hypothetical TSSs upstream of the minP
end). Use `assemble_scaffolded_window` with placement offsets `anchor + shift`,
keeping the genomic window unchanged and constructing the insert mask from the
same placement. Record all offsets and per-task predictions. This is a hypothesis
sweep, not validation of either shifted coordinate; changing the genomic window
or only cargo is a different experiment. No GPU experiment was run for this fix.
The previously reported 0.175 log-gap spread between two six-mers is a particular
sensitivity observation, not a statistically established noise floor.
Measured initiation evidence (e.g. construct-specific 5′RACE/CAGE in relevant
conditions) and assessment of checkpoint input conventions are needed before
choosing a replacement anchor. Keep #342 open.
