# Checkpoint-gated Danio optimization pilot

Status on 2026-11-14: prepared, **not executed**. The corrected checkpoint is
published at [Zenodo version 23699899](https://zenodo.org/records/23699899), with
publisher MD5 `c15bb5c184ac8685253dde9b1fc01388`. The manifest now pins this file.
The October 8 staged inference receipt does not establish public acquisition or
completion of this installed design pilot.
MPRA-Gosai is outside the release scope.

The first case is a small, optimization-only software acceptance run for
notochord at 16hpf, using a 200 bp random start and the pIGLET14a scaffold. It
follows the existing target in `configs/eval_targets/03_notochord_16hpf.yaml`,
but intentionally reduces the search budget. It does not exercise zebrafish
atlas/ATAC discovery, establish enhancer activity, or compare optimizer quality.
Census human/mouse data are a separate capability and are not this case's
zebrafish seed source.

## Conditions before execution

For the launch rehearsal, explicitly select **ISM**. Internal reporter
cassette testing temporarily uses Ledidi. Clear the internal optimizer override
and rerun the cassette agent check with `--optimizer ism` before the installed
pilot. Confirm the optimizer from the recorded tool call.
[Reporter dry-run and launch check](../construct-provenance.md#internal-agent-dry-run-and-launch-check)

1. Obtain the owner's corrected immutable checkpoint source or local file and
   independently confirmed SHA256. Verify the downloaded bytes and configure
   the actual production checkpoint selector to use that file. The runtime's
   selected path/hash must agree with the declared asset; hashing a file alone
   does not prove the model loaded it. The case asset is the checkpoint **file**;
   `DECIMA_CHECKPOINT_DIR` must instead point to its containing directory tree.
   The production selector chooses the first sorted `**/*epoch*.ckpt` match.
   Use a dedicated tree containing only the intended matching checkpoint and
   verify the selected path; do not point the directory variable at a file.
2. Record the compatible Danio source commit and dependency snapshot. Inspect
   the corrected checkpoint's actual task metadata. Confirm literal notochord
   and 16hpf resolution, including off-target indices. Do not reuse the old
   304-head expectation or silently substitute a stage if the new checkpoint
   differs. Select a new, explicitly recorded case if that target is absent.
3. Stage and hash the compatible GRCz11 reference FASTA and its index, then
   verify the pIGLET14a genomic window and scaffold. Declare both FASTA and
   `.fai` as hashed case assets. Set `DECIMA_SRC_DIR` to the compatible source
   directory, `DECIMA_CHECKPOINT_DIR` to the dedicated checkpoint tree described
   above, and `AGENTICCRE_GRCZ11_FASTA` to the FASTA file.
   Record the selected device and available resources. One ISM iteration still
   evaluates many variants; successful CPU inference does not establish that
   CPU optimization will finish within the time limit.
4. Install the candidate AgenticCRE wheel in an isolated environment and select
   an available, authenticated LLM model. Run the corrected-checkpoint inference
   smoke first. Preserve its real provenance and finite-output results before
   launching optimization.

## Prepare and run the case after the checkpoint gate clears

Copy [the case template](../../configs/validation/danio-optimization-pilot.template.json)
outside the checkout. Replace every `REPLACE_WITH_...` value with the verified
model, file paths and hashes. The deliberately invalid placeholder hashes make
the existing acceptance runner reject the untouched template before launching
an LLM or model process.

The goal requests seed 42 and one iteration; those words alone are not
enforcement. Set both production optimizer ceilings and retain their reported
effective values:

```bash
export AGENTICCRE_DEFAULT_OPTIMIZER=ism
export AGENTICCRE_MAX_OPT_ITERS=1
export AGENTICCRE_MAX_OPT_INITS=1
export OMP_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=2
export MKL_NUM_THREADS=2
unset PYTHONPATH PYTHONHOME

python scripts/check_design_acceptance.py run \
  --case /absolute/path/to/filled-danio-pilot.json \
  --output /absolute/path/to/new-danio-pilot-output \
  --python /absolute/path/to/installed-env/bin/python
```

Use a new output directory. The runner selects direct, tool-only execution,
caps agent turns at 12 and applies a 1,800-second process wall limit. The
iteration/start limits apply per optimizer invocation, not to the total number
of invocations. Neither these limits nor the prompt are a monetary spending
cap or a total-process memory limit. Observe resources and retain the actual
LLM cost; stop and diagnose a timeout or budget exhaustion rather than counting
it as a successful pilot. No scheduler submission is part of this case.

## Evidence required for a passing pilot

Run the existing [artifact acceptance check](design-acceptance.md). It requires
a successful tool-derived design, the expected DNA length/target, finite
required scores, consistent selected DNA across result/report/FASTA, and the
three role reports. Preserve the case hash, tool trace and all failure evidence.
Its role-report check verifies presence, not semantic freshness.

Additionally inspect the actual runtime checkpoint/source/reference identities,
resolved heads, objective definition, seed and effective iteration/start counts.
The generic artifact checker does not independently enforce all of these claims
or prove which checkpoint produced the DNA. Re-predict the initial and final
sequences using the same verified model and objective and reconcile them with
the reported scores. No improvement from a one-iteration pilot is itself a
scientific conclusion; a valid no-improvement result must remain distinguishable
from an optimizer failure.

Report measured runtime, peak memory, compute device and LLM cost. Label the
result `scientific_validation: not_assessed`, and retain the current unvalidated
TSS/scaffold-anchor assumption tracked in #342. A passing pilot narrows the
software integration gap; public data discovery (#349), biological validation,
and native Apple Silicon Danio inference remain separate acceptance checks.
