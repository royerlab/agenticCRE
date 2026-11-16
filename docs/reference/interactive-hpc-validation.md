# Test interactive control on HPC

Use the candidate wheel and its pinned Claude Agent SDK. Keep the SDK's bundled
Claude executable. The default execution profile is `tool-only`.

This procedure tests terminal control first. It does not qualify model predictions,
an installed scheduler workflow, or a complete design. See the
[launch check results](../reviews/v1-launch-2026-11-14/CHECK_RESULTS.md) for executed evidence.

## 1. Check the installed CLI

Activate the environment that contains the candidate wheel. Change to a directory
outside the source checkout. Run:

```bash
python -c 'from importlib.metadata import version; print(version("agenticcre")); print(version("claude-agent-sdk"))'
agenticcre design --help
agenticcre stream --help
```

Configure your normal Claude authentication. Do not put credentials in the prompt,
a command-line argument, or a report. A live control check makes LLM requests.

## 2. Refuse a plan before scientific work

Run this command in a real terminal. It requires no model weights or genome.
Answer the four startup questions. Use zebrafish, notochord at 16 hpf,
transgenic reporter, and balanced tolerance. Then select **Decline** at approval.

```bash
agenticcre design \
  'This is a terminal-control acceptance check for a planned zebrafish enhancer design. Ask the four required startup questions, then immediately ask design-plan approval using exactly Proceed and Decline. Do not call scientific tools or delegate specialists before approval. The target is notochord at 16hpf, transgenic reporter, balanced tolerance. Task counts remain unverified. If I decline, stop.' \
  --engine sdk --execution direct --execution-profile tool-only \
  --model claude-haiku-4-5 --max-turns 4 --output control-refusal
```

The tested version set was Claude Agent SDK 0.2.165, its bundled Claude Code
2.1.294, and MCP 2.3.0 on Linux/Python 3.11.3. The SDK is pinned in the package.

The terminal must wait for your answer. The saved result must say `declined`,
with `success: false`. Its recorded answers must contain your actual choice.
The tool log must contain no scientific execution after refusal. This particular
check also requests no scientific execution before the question.

Use a new output directory for each attempt. Inspect `design_result.json` and the
session's `tool_calls.jsonl`. An explanatory sentence alone does not establish
that refusal was enforced.

## 3. Cancel at a clarification

Start a second run:

```bash
agenticcre design \
  'This is a terminal-control acceptance check for a planned zebrafish enhancer design. Ask the four required startup questions before any scientific tool or specialist delegation. My target is not yet specified. Wait for my actual answers. If I cancel, stop.' \
  --engine sdk --execution direct --execution-profile tool-only \
  --model claude-haiku-4-5 --max-turns 3 --output control-cancellation
```

At the terminal question, send end-of-file
(Ctrl-D on an empty input line) or interrupt (Ctrl-C).

The result must remain cancelled or interrupted, with no successful design claim.
No scientific call may start after cancellation. Record the CLI exit status and
retain the session log.

## 4. Run a bounded scientific design separately

First complete the checkpoint, source, reference, and device checks in the
[Danio pilot](danio-optimization-pilot.md). Obtain an interactive compute allocation
using your cluster's account and resource rules. Run scientific inference on the
allocated node. Do not run a full optimization on a login node.

For the documented pilot, set the per-invocation ceilings before starting:

```bash
export AGENTICCRE_MAX_OPT_ITERS=1
export AGENTICCRE_MAX_OPT_INITS=1
export OMP_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=2
export MKL_NUM_THREADS=2
```

Use `--execution direct` inside the allocation. Review the proposed target,
checkpoint, scaffold, objective, and effective limits before selecting Proceed.
These ceilings do not bound the total number of tool calls or LLM cost.
Validate the final DNA, FASTA, reports, and independently recomputed scores with
the existing acceptance procedure. A no-improvement result is different from a
failed optimization.

## Mode differences

- Rich `design` and interactive `stream` can ask terminal questions.
- `design --no-ui` is explicit batch mode. It does not ask for clarification or
  plan approval. Supply the complete goal. Do not combine it with `--interactive`.
- `stream --batch` disables interactive questions.
- The trusted-shell profile exposes shell tools. Interactive plan approval is
  not a promise to approve every shell command.
