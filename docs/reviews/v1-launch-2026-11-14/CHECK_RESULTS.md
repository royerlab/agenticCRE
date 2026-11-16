# Executed launch checks — 14 November 2026

The corrected public checkpoint now works through the installed Linux CPU loader.
Interactive refusal and cancellation work through the installed terminal callback. The candidate
still needs a complete installed design and an independent user rehearsal before
a full public design-workflow claim.

GPT-6-Astra coordinated two review workers. The workers repaired and cross-reviewed
outcomes, seed-test isolation, and interactive controls. The parent integrated the
changes, acquired public weights, ran installed checks, and opened
[PR #514](https://github.com/royerlab/agenticCRE/pull/514).
The [original assessment](README.md) remains a record of main at `7d2bd61b`.
This document records the follow-up work.

## Results

| Check | Result | Evidence and limit |
| --- | --- | --- |
| Correct public acquisition | Passed | Empty destination; production fetch CLI; record `23699899`; MD5 `c15bb5c184ac8685253dde9b1fc01388`; 2,062,750,524 bytes. [Receipt](evidence/public-acquisition.json). |
| Real Danio inference | Passed | Candidate wheel, fresh public source at `4fdf4eee`, CPU, three forward passes. All 304 outputs were finite, repeatable, and input-sensitive. Notochord at 16 hpf resolved to head 75 with 24 background heads. [Receipt](evidence/public-danio-inference.json). |
| Base installed package | Passed | Fresh environment, outside checkout, no system-site packages. Six MCP servers, 64 tools, and a real stdio `pareto_rank` call. Optional runtimes failed with actionable messages. [Receipt](evidence/installed-base-smoke.json). |
| Seed-test isolation and outcome handling | Passed focused tests | Synthetic tests no longer inherit checkpoint configuration. Production refusal to guess a checkpoint remains. Oracle failure, missing design, refusal, cancellation, and successful analysis have distinct outcomes. |
| Interactive refusal | Passed live | Four startup answers, two-choice Proceed/Decline approval, then `declined`, `success: false`, exit 1. No scientific execution or specialist delegation. |
| Interactive cancellation | Passed live | Ctrl-D at the first question produced `cancelled`, `success: false`, exit 130. No scientific execution. [Terminal receipt](evidence/interactive-terminal.json). |
| Full CI and native installs | Tracked on PR | [Latest checks](https://github.com/royerlab/agenticCRE/pull/514/checks) are authoritative for the final revision. Native Ubuntu/Python 3.12 and macOS/Python 3.11 installs passed at runtime commit `8d934398`. Focused tests alone do not close the Python 3.10–3.12 gate. |
| Complete optimization and independent rehearsal | Not run | Existing pilot remains prepared. Public inference does not establish final DNA, FASTA, reporter context, rescoring, or a second user's installation. |

The two live terminal checks cost $0.186 in total. Their saved results and traces
agreed on refusal and cancellation. The [terminal receipt](evidence/interactive-terminal.json)
records exact wheel hashes, tool calls, answers, versions, and exit codes.

The inference helper took 316.84 seconds for loading and three forwards; the complete
process took 324.35 seconds and used 4.31 GiB maximum RSS. It ran with four CPU
threads in a bounded Slurm allocation. This is direct model inference on a compute
node. It does not qualify the installed AgenticCRE scheduler path.

The inference used deterministic synthetic DNA in a 524,288-base context. It did
not fetch a reference genome or validate a reporter scaffold. The receipt records
the source revision, checkpoint SHA256, and ordered task-metadata SHA256. It does
not establish biological accuracy.

## Changes included

- Pin the new version DOI, filename, size, and checksum. Keep the loader's
  `*epoch*.ckpt` destination layout.
- Isolate numeric-seed fixtures from local checkpoint configuration.
- Preserve oracle errors and incomplete-design outcomes in SDK and legacy results.
  Analysis-only work can succeed without designed DNA. Valid candidate sets remain valid.
- Connect `AskUserQuestion` to actual terminal answers. Stop scientific work after
  refusal or cancellation. Require startup clarification and plan approval for
  the interactive design path. Reset plan approval for a later REPL request.
- Use the SDK's bundled CLI. Pin Claude Agent SDK `0.2.165` in the package and CI.
  The live set was Claude Code `2.1.294`, MCP `2.3.0`, and Linux/Python `3.11.3`.
  Separate compatibility tests also cover CI's MCP `1.26.0`.
  The [unit receipt](evidence/runtime-unit-validation.json) records 455 contract tests,
  191 prompt/turn tests, 346 SDK compatibility tests, and clean full-source lint.
  These sets overlap; do not add their counts as unique tests.
- Define `design --no-ui` as batch mode and reject its combination with
  `--interactive`. Keep terminal questions in rich design and interactive stream.
- Align active setup, execution-profile, CPU-support, checkpoint, and citation text.

## Remaining launch gates

| Gate | Follow-up decision |
| --- | --- |
| L01. Public checkpoint | Acquisition and pretrained numerical acceptance pass. Reference/scaffold acceptance belongs to L03. Other checkpoint files remain unqualified. |
| L02. Clean CI | Close only when the final PR's Python 3.10–3.12 checks pass. |
| L03. Installed design rehearsal | Run the [existing bounded pilot](../../reference/danio-optimization-pilot.md) outside the checkout without lab mounts. Retain sequence, FASTA, reports, independent rescoring, effective limits, runtime, memory, and cost. Have a second user repeat it. |
| L04. Honest outcomes | Code and [focused regressions](evidence/runtime-unit-validation.json) are fixed. Live refusal and cancellation are verified. Preserve complete-workflow acceptance as part of L03. |
| L05. Interactive control | Follow the [HPC terminal procedure](../../reference/interactive-hpc-validation.md). Multi-target specialist clarification and the stale spinner are not qualified by these checks. |
| L06. Public instructions | Active instructions are aligned. The independent copy-paste rehearsal remains part of L03. |
| L07. Release package | Set the security contact. Obtain content-owner approval for review material. Publish the exact tag, wheel/sdist, hashes, notes, and citation after the release gates pass. This PR does not publish a release. |

The live LLM proposed an unverified GPU/Slurm runtime despite the CPU/direct test
settings. Treat that as a plan-quality defect. Do not use the refusal session as
scientific-plan or runtime-estimate validation. The terminal spinner also retained
completed tools as running. Neither observation is hidden by the passing control check.

The test environments were on HPC. Lab mounts were not hidden. They are fresh
installed environments, not an independent external clean-room rehearsal.
Interactive permission callbacks are not an operating-system sandbox. Trusted-shell
mode can execute explicitly allowed tools without asking about every command.

## Realistic V1 model scope

Keep one pinned Danio checkpoint and one qualified optimization path as the core.
The [model assessment](MODEL_SUPPORT.md) gives operation-specific acceptance work:

1. MPRA-Gosai is the first additional candidate. Historical real CPU inference
   receipts exist. Repeat current installed prediction, then qualify one bounded
   ISM run and final rescoring for its three assay cell lines.
2. Human CATlas is next. It needs a real-weight receipt and accessibility-specific
   task and objective checks.
3. Keep Borzoi and native human Decima as prospective prediction previews until
   their context, assembly, task, and runtime checks pass. Native human Decima
   optimization is not implemented.
4. Qualify additional Danio files separately. Their initialization names do not
   add human or mouse prediction support.

No additional biological model was executed in this follow-up. Broader discovery,
platform, accelerator, and biological-efficacy claims retain the limits in the
original assessment. New frameworks do not close the current release gates.
