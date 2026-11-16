# V1 launch review — 14 November 2026

Follow-up: [executed checks and remaining gates](CHECK_RESULTS.md).
The assessment below records the original main snapshot.

The intended DanioDecima checkpoint is now public. This closes the publication blocker.
AgenticCRE still needs to adopt that release and complete the installed design rehearsal.
Current CI and interactive outcome handling also need repair before the advertised V1 launch.

Recommend one qualified zebrafish design workflow first. Consider MPRA-Gosai as the first
additional human model to qualify. Human CATlas is the next candidate. See
[model support](MODEL_SUPPORT.md) for the evidence, limits, and acceptance work.

This review uses short sentences, explicit actions, and consistent technical terms.
It follows ASD-STE100 writing principles; it is not a certified vocabulary audit.

## Scope

- Reviewed main: `7d2bd61b7dd7850db94b741c0bbce7ea52930ca9`.
- Review branch: `review/v1-launch-2026-11-14`.
- Intended product: a research tool run under one user's account.
- Recommended initial qualification: Linux, one pinned Danio checkpoint, direct execution,
  a declared starting sequence, and a bounded optimization run.
- Evidence: current source, GitHub status, public model metadata, and existing runtime receipts.
- This review did not download weights, run new predictions, submit jobs, or invoke a live LLM.
  It did not change production code or GitHub issue states.

A source-code release, a working installed design workflow, and biological efficacy are separate claims.
A model adapter is not a qualified model runtime. Census is a data service, not a prediction model.

## Verified progress

| Item | Current state |
| --- | --- |
| Intended zebrafish weights | Published. Zenodo version `23699899` reports the approved rep0 MD5. |
| Four small bug fixes | Merged in [PR #513](https://github.com/royerlab/agenticCRE/pull/513): numeric seeds, DE target ambiguity, FIMO database failures, and demo exit status. |
| Streaming startup deadlock | Fixed in [PR #509](https://github.com/royerlab/agenticCRE/pull/509). The prior live HPC test established chat, retained context, a catalog MCP call, and clean exit. It did not establish approval controls or GPU design. |
| Software version | `pyproject.toml` now declares `0.1.0`; version surfaces have a shared source. Release publication remains open. |
| Installation | Historical native Linux and Mac installation receipts exist. Current installation checks do not establish a complete Danio design run. |
| Evaluation replay | [PR #496](https://github.com/royerlab/agenticCRE/pull/496) and [PR #497](https://github.com/royerlab/agenticCRE/pull/497) add portable study reanalysis and retained evidence. Do not describe all benchmark replay as missing. |

The [GitHub snapshot](evidence/github-status.json) records the reviewed status.
Open historical issues are not sufficient evidence that an old defect remains.
For example, issue #444 still names 50 failures; current CI has a different failure.

## Remaining launch checklist

Suggested owners are roles, not assignments. A gate closes when its acceptance evidence exists.

| Gate | State and required action | Acceptance evidence | Suggested owner |
| --- | --- | --- | --- |
| L01. Adopt the public checkpoint | Publication is complete. Update the version, DOI, checksum, and active setup text. Main still pins the previous record. | An empty-cache acquisition matches the approved digest. The production loader selects that file. Predictions are finite, repeatable, and input-sensitive. Source revision, task metadata, and reference identity are recorded. | Model/runtime maintainer |
| L02. Restore clean CI | Current main fails in the new numeric-seed test module. Make its synthetic stage configuration explicit. Preserve production refusal to guess an unknown checkpoint. | Python 3.10–3.12 checks pass without HPC checkpoint paths or user configuration. | Test maintainer |
| L03. Complete the installed design rehearsal | The committed pilot still says prepared, not executed. Run it with the corrected public asset. | Install the candidate wheel outside the checkout, without lab mounts. Check result, FASTA, reports, and independently recomputed scores. Record effective limits, hashes, device, time, memory, and LLM cost. Have a second user repeat the instructions. | Runtime maintainer + independent tester |
| L04. Report task outcomes accurately | A requested design can report completion after oracle failure. A declined plan can also report successful completion. Address [#511](https://github.com/royerlab/agenticCRE/issues/511) and [#512](https://github.com/royerlab/agenticCRE/issues/512). | Inject oracle failures and plan refusal. Confirm that the result, reports, and CLI status distinguish failure, incomplete design, refusal, cancellation, and success. Analysis-only tasks may correctly finish without designed DNA. | Harness maintainer |
| L05. Qualify interactive controls | `AskUserQuestion` has no SDK permission callback. Interactive instructions still contain headless text. Address [#508](https://github.com/royerlab/agenticCRE/issues/508), [#506](https://github.com/royerlab/agenticCRE/issues/506), and recorded-answer handling [#507](https://github.com/royerlab/agenticCRE/issues/507). | A real terminal session asks a clarification, waits for approval, records the actual answers, and performs no scientific work after refusal. Plain-text and rich modes have explicit behavior. Select the tested CLI/SDK/MCP version set at runtime; resolve PATH overrides in [#510](https://github.com/royerlab/agenticCRE/issues/510). | CLI/harness maintainer |
| L06. Align public instructions | Reconcile README, quick start, responsible-use guidance, checkpoint setup, and citations. Old text still describes default unrestricted shell and dry-run scheduler jobs. | Copy-paste the declared path in the qualified environment. Each command states prerequisites, expected output, and limits. Document model terms separately from the AgenticCRE software license. | Documentation maintainer |
| L07. Publish an approved release package | A version exists, but no software release/tag exists. The security contact remains unset. The previously identified reviewer-anonymity inconsistency remains in tracked material. | Publish the chosen tag, wheel/sdist, asset hashes, release notes, support/security contact, and versioned citation. Obtain content-owner approval for public review material and inspect release content/history. | Release maintainer + content owners |

L04 is a core correctness gate. L05 is required if V1 advertises interactive clarification or approval.
A documented batch-only release could omit interactive approval, but it must still pass L04.
The prior chat smoke does not close either gate.

### The checkpoint update is now concrete

[Zenodo record 23699899](https://zenodo.org/records/23699899) is published as `v0.1.1-preprint`.
The public API reports the intended file and digest:

| Manifest field | Required value |
| --- | --- |
| `source.record_id` | `23699899` |
| `source.doi` | `10.5281/zenodo.23699899` |
| `source.filename` | `DanioDecima-Human_Decima_rep0.ckpt` |
| `checksum` | `md5:c15bb5c184ac8685253dde9b1fc01388` |

Keep the local `*epoch*.ckpt` destination layout. The production selector depends on it.
Pin the version DOI for acquisition; the concept DOI may be used for discovery and citations.
The filename is unchanged between releases, but the bytes differ.
The old version remains reproducible and must not be silently substituted for the new one.

Evidence: [checkpoint verdict](evidence/checkpoint-verdict.json),
[new record metadata](evidence/zenodo-20348535.json),
[old record metadata](evidence/zenodo-20348536.json), and the
[published model manifest](https://zenodo.org/records/23699899/files/MANIFEST.md?download=1).
The local untracked draft called `zenodo-v0.2.0` does not describe the actual published version.
No checkpoint bytes were downloaded in this review. Byte verification and runtime selection remain L01/L03 evidence.

### Current CI failure

[CI run 43114607077](https://github.com/royerlab/agenticCRE/actions/runs/43114607077)
ran against the reviewed main commit. Python 3.11 reported 4,486 passes, one failure,
and 14 errors. Python 3.10 and 3.12 were cancelled.

All reported failures/errors are in `tests/unit/test_decima_seed_selection.py`.
The synthetic fixture calls `resolve_stage()` without a configured checkpoint.
The parallel-seed test also omits a stage. Clean CI correctly raises
`StageCheckpointUndeterminedError`. The earlier local tests inherited HPC configuration.
Fix the test isolation. Do not weaken the production checkpoint check.

## Conditional gates and scope cuts

| Capability or claim | V1 decision |
| --- | --- |
| Zebrafish atlas/ATAC discovery-to-design | Publish and qualify the required data subset before advertising this path. Eight discovery artifacts have no public record ID. [#349](https://github.com/royerlab/agenticCRE/issues/349) remains open. An explicit-seed optimization release can exclude this path. |
| All declared external assets | The manifest has 28 entries. Ten lack a resolved public source; 13 lack a concrete license field. These are inventory findings, not a requirement to ship every asset. Resolve the subset used by the promised workflow. See [#455](https://github.com/royerlab/agenticCRE/issues/455). |
| Installed scheduler and optional workflows | Qualify them separately. Checkout-relative lookup remains in paths covered by [#450](https://github.com/royerlab/agenticCRE/issues/450). A successful editable HPC checkout does not qualify an installed wheel. |
| Census | Keep bounded access within demonstrated limits. [#99](https://github.com/royerlab/agenticCRE/issues/99) is closed, but the retained 100,000-cell timeout and unmeasured population accuracy limit the performance claim. |
| Platforms and accelerators | Qualify Linux design first. Mac base installation does not establish Mac Danio inference, MPS, CUDA, or Windows support. State the tested platform/device for each model. |
| Biological efficacy and benchmarking | Preserve the scaffold/TSS limitation in [#342](https://github.com/royerlab/agenticCRE/issues/342). Software acceptance does not prove enhancer activity. Broader manuscript benchmarks and comparative claims need their own evidence. |
| More models, a GUI, or new paid benchmark cohorts | Optional. These do not close the current launch gates. |

The stale tool spinner observed in the prior HPC test is a display issue.
Repair it before presenting polished live demos, but prioritize outcome correctness and approval behavior first.
Also resolve the trace-status contract in [#503](https://github.com/royerlab/agenticCRE/issues/503)
when using that trace as public success evidence.

## Recommended order

1. Adopt the corrected checkpoint and repair clean CI.
2. Repair task outcomes and the interactive behavior promised by the release.
3. Run the existing installed Danio pilot. Retain failed attempts as well as the successful receipt.
4. Complete the independent first-user rehearsal and public documentation/content checks.
5. Freeze the candidate and publish its exact evidence and platform limits.
6. Qualify one additional biological model at a time under the same acceptance contract.

Use [the existing pilot](../../reference/danio-optimization-pilot.md) and
[installation requirements](../../reference/installation-validation.md). Do not replace them
with another broad checklist or count passing unit tests as an external rehearsal.
