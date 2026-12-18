# Opt-in design artifact acceptance

`scripts/check_design_acceptance.py` runs a bounded, real `agenticcre design` command and checks its saved outputs. This is for an operator who has already installed the package, configured the paid LLM, and provisioned any model assets and compute needed by the chosen design. **Running it may incur LLM charges and perform model computation.** The repository does not run this check in its ordinary test suite.

Create a case file such as `/tmp/my-design-case.json`. Replace the placeholders with the target and limits for the run:

```json
{
  "goal": "Design a 200 bp enhancer for TARGET_CELLTYPE at TIMEPOINT; use the selected optimizer",
  "organism": "zebrafish",
  "llm_model": "YOUR_AVAILABLE_CLAUDE_MODEL",
  "target_celltype": "TARGET_CELLTYPE",
  "timepoint": "TIMEPOINT",
  "required_score_keys": ["specificity"],
  "expected_dna_length": 200,
  "max_turns": 12,
  "timeout_seconds": 1800,
  "optimizer": "ism",
  "full_role_workflow": true,
  "assets": [
    {"path": "/absolute/path/to/required-model-file", "sha256": "REPLACE_WITH_64_HEX_CHARACTERS"}
  ]
}
```

The example values are placeholders, not a claim that this goal will pass. `assets` may be omitted or empty. Relative asset paths resolve beside the case file. Hashes prove only that the declared files had the expected bytes before launch; they do not prove which model files the design process actually loaded.

Run from an installed Python environment, with a **new, nonexistent** output directory:

```bash
python scripts/check_design_acceptance.py run \
  --case /tmp/my-design-case.json \
  --output /tmp/my-design-acceptance-001 \
  --python /absolute/path/to/installed-env/bin/python
```

To recheck an existing output without launching the CLI:

```bash
python scripts/check_design_acceptance.py check \
  --case /tmp/my-design-case.json \
  --output /tmp/my-design-acceptance-001
```

`run` uses the selected interpreter's installed package with `-I -m agenticcre.cli design`, `--no-ui`, `--execution direct`, and `--execution-profile tool-only`. It passes the case's optimizer and turn limit, removes `PYTHONPATH` and `PYTHONHOME`, and starts in a temporary directory outside the checkout. The wall timeout or an interrupted wait terminates its Linux process group, including child processes that remain in that group. This is process cleanup and Python path hygiene, **not OS isolation**. Before launch, the runner checks that the selected interpreter can import an installed `agenticcre` distribution and that its design CLI exposes the required flags. Inspect the recorded package origin to confirm the intended build was installed. The run directory keeps `stdout.log`, `stderr.log`, and `run_metadata.json` with the command, elapsed time, return code, timeout state, case hash, asset hashes, and installed package/interpreter provenance. A failed or timed-out run remains available for diagnosis.

The checker requires process exit code zero, a tool-derived `designed` result with no recorded errors, finite numeric scores under every required key, the expected target and DNA length, and a `sequence.txt` whose FASTA header records tool provenance and whose bases match the result. It requires exactly one session with a usable master report, successful ranking and sequence-export audits, a completed design-tool event, and a FASTA whose IDs and DNA match the ranked candidates. The selected DNA must resolve to one ranked sequence ID referenced by at least one final pick; distinct pick roles may share that ID. The tool log records call IDs and outcomes, not output DNA; this check combines the result's declared tool provenance with a completed design event and cross-artifact sequence consistency. It cannot independently prove that the tool returned the selected DNA. With `full_role_workflow: true`, `missing_reports` must be empty and the three role files must be nonempty JSON objects. The checker does not compare those role-file contents with the corresponding master-report sections, so it does not establish their freshness. It rejects missing or malformed artifacts and contradictions among fields it explicitly cross-checks.

The JSON summary uses `artifact_contract_passed` and always reports `scientific_validation: "not_assessed"`. A passing artifact contract does not establish biological activity, model accuracy, reproducibility, or production readiness. The case SHA-256 binds `check` to the same case bytes used by `run`; edit the case only for a new run in a new output directory.

The offline regression suite also feeds fixture SDK tool-result messages and role reports through the actual application session setup, result capture, master-report/FASTA generation, and CLI serializer before running this checker. It checks valid shared Pareto picks and rejects corrupted exported DNA. These cross-component checks do not invoke an LLM or scientific model.
