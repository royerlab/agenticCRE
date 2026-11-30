# Evaluate the Biologist on Zebrahub RNA

For release decisions on data retrieval, use the nine-case behavioral panel. It checks the requested cohort, observed data and public answer across three species while allowing different tools and model configurations. [Retrieval cases and readiness criteria](retrieval.md)

The panel contains 12 same-stage expression contrasts across ten Zebrahub datasets, from 10 hours to 10 days post-fertilization. Each case specifies two observed cell labels, the published dataset version and a literature-supported biological hypothesis. The baseline arm asks for the comparison. The prior arm adds that hypothesis to the same question in a fresh session. Both use the production orchestrator and Biologist with tools restricted to RNA expression and reporting. [Case definitions and sources](cases.json)

## Run the panel

Run the commands from the root of an AgenticCRE checkout. Listing cases and rebuilding a review require only Python. For live sessions, install the package in the active environment with `python -m pip install -e .`, authenticate the Claude Agent SDK with a logged-in Claude account or `ANTHROPIC_API_KEY`, and provide network access to Claude and CELLxGENE Discover. The first query downloads that stage's public H5AD. Files are reused from the AgenticCRE data cache, which can be set with `AGENTICCRE_DATA_DIR`. [Environment setup](../../README.md#environment-setup)

List the available cases and their measured group sizes.

```bash
python -m scripts.biologist_eval.run --list
```

Run one baseline session with all 285 heart cells and 167 myotome cells in the pinned 16 hpf release.

```bash
python -m scripts.biologist_eval.run --case heart-myotome-16hpf \
  --arm baseline --all-eligible --output results/heart-all
```

Run both arms for each of the twelve cases. This starts 24 independent sessions. The example uses the default total cap and SDK budget setting of $2 per session. Every live command requires a new output directory.

```bash
python -m scripts.biologist_eval.run --arm both --max-cells 1000 \
  --session-budget-usd 2 --output results/zebrahub-paired
```

By default the prompt asks the orchestrator to delegate. To observe how it routes a question without that instruction, run the same case with natural routing. A valid direct comparison passes in natural mode. The review identifies the orchestrator as the caller and records whether a Biologist ran.

```bash
python -m scripts.biologist_eval.run --case heart-myotome-16hpf \
  --all-eligible --arm baseline --routing natural --output results/heart-natural
```

To try a different hypothesis with a fixed contrast, copy `cases.json`. Edit the selected case’s `prior` and its primary-source `reference`. Then run the pair using the edited panel. The reference is available to reviewers, and the prior text is appended to the guided prompt.

```bash
cp scripts/biologist_eval/cases.json my-zebrahub-cases.json
# Edit prior and reference for the selected case in my-zebrahub-cases.json.
python -m scripts.biologist_eval.run --cases my-zebrahub-cases.json \
  --case heart-myotome-16hpf --arm both --output results/heart-custom
```

## Review the evidence

Each session writes a JSON record with the prompt, routing, observed DE evidence and public answers. The run also writes `review.md`, which compares the arms side by side. To regenerate it from saved session JSON, run the command below. It replaces the generated Markdown, so keep reviewer annotations in a separate copy.

```bash
python -m scripts.biologist_eval.run --review-only results/zebrahub-paired
```

The automated checks establish whether the orchestrator delegated, whether that Biologist ran DE, and whether the returned collection, dataset version, stage, labels, cell counts, method and gene statistics meet the requested comparison. The review records the public delegation text and whether it contains the prior verbatim. A reviewer should also look for faithful paraphrases and ask whether the reported effects support, contradict or leave the hypothesis unresolved. Cite the relevant gene, tool call or answer passage. One session per arm gives a descriptive comparison of responses. [Reviewed heart–myotome pilot and count checks](../../docs/validation/biologist-expression-eval-2026-11-25/README.md)

`--max-cells` is the **total across both groups**. It accepts 4–50,000 and defaults to 1,000. Each group needs at least two eligible cells. `--all-eligible` sets the cap to the sum of the two measured counts for that pinned case, within the same 50,000-cell limit. The production tool samples deterministically when subsampling is required. These are cell-level Wilcoxon contrasts. Assessing reproducibility across embryos requires specimen identifiers and a replicate-aware analysis.

In the direct calibration, all 12 production DE calls returned results for their pinned datasets. Eight contrasts used every eligible cell and four reached the 1,000-cell cap. The 16 hpf heart comparison used 285 heart and 167 myotome cells. The earlier handoff used 50 cells per group in a continuous session on November 24, 2026, from 4:11:49 to 4:36:35 p.m. Pacific. The direct file records the expression measurements, and the handoff file records the original delegated workflow. [Direct DE calibration](../../docs/validation/biologist-expression-eval-2026-11-25/direct.json) · [Original handoff, `continuous_session`](../../docs/validation/biologist-zebrahub-handoff-2026-11-24.json)
