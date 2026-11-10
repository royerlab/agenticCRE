# Reproduce the corrected access-study analysis

Run from the repository root with Python 3.10 or later. The primary and fixed post-hoc analyses use the standard library. They do not require API credentials, model weights, HPC paths, a GPU, or a new agent run.

```bash
python scripts/tool-access-evaluation/reproduce_access_evidence.py \
  --evidence-dir analysis/tool-access-evaluation/20261109/corrected_v2/raw_evidence \
  --expected-summary analysis/tool-access-evaluation/20261109/corrected_v2/summary/summary.json \
  --expected-sensitivity analysis/tool-access-evaluation/20261109/corrected_v2/sensitivity/workflow_sensitivity.json \
  --output-dir /tmp/agenticcre-access-evidence-reproduction
```

The output directory must not already exist. The command verifies the archive checksum, byte-identical embedded and external manifests, every selected file hash, and every frozen code/input hash before writing an extracted copy. It rejects links, traversal paths, duplicate or unlisted members, and excessive sizes. Original artifacts and the frozen study manifest are preserved.

It then recomputes all 24 original validation verdicts and individual checks with the frozen scorer. The original strict scores are compared before the separate fixed shape sensitivity is applied. The reproduced summary must match the committed summary after excluding only the absolute `run_dir` and `runs_root` location fields; the entire sensitivity report must match. A mismatch fails the command. The output receipt records hashes and zero API/scientific calls.

The archive contains selected exact prompts, SDK messages, controller tool/science events, native RPC records, final artifacts, timestamped deliverable snapshots, generated code, optimizer histories, configuration, and scientific preflight evidence. A terminal response extracted from an SDK ResultMessage is explicitly marked as a derived `final_text.txt`. Optional absent artifacts remain listed in the manifest. Authentication/configuration caches, credentials, external model/data binaries, and unrelated workspace files are excluded. The original interrupted infrastructure pilot has its own archive and is not pooled with this cohort.

To regenerate the descriptive resource diagnostics from the extracted evidence:

```bash
python scripts/tool-access-evaluation/build_resource_diagnostics.py \
  --summary /tmp/agenticcre-access-evidence-reproduction/summary/summary.json \
  --output-dir /tmp/agenticcre-access-resource-diagnostics
```

The recorded predict/optimize durations are scientific-call wall time, not GPU utilization. Final-session timing includes all outcomes; first-correct timing is conditional on a strict pass and a validated timestamped snapshot. Code bytes include copied numerical arrays and do not measure human effort. SLURM reservation and SDK cost reconciliation are reported separately in `corrected_v2/resources/`.

The bounded replay study is a separate protocol and evidence package in [PR #497](https://github.com/royerlab/agenticCRE/pull/497). Its primary parser and post-hoc extraction sensitivity also remain separate. Neither portable reanalysis executes scientific tools or repeats paid agent sessions.
