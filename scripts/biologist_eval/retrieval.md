# Evaluate Biologist data retrieval

Use this panel to assess a change to the Orchestrator, Biologist, model, or atlas integration. Nine questions cover human, mouse, and zebrafish RNA retrieval. The agent chooses its tools, model-supported workflow and sample size within the question’s constraints. The 16 hpf zebrafish case accepts both the historical 100-cell comparison and the later 452-cell comparison. Neither the gene order nor a universal cell count is part of its acceptance criteria. The separate paired-prior experiment holds inputs constant for a different question. [Retrieval cases](retrieval_cases.json) · [Paired-prior experiment](README.md)

## What needs to pass

| Question | Required evidence |
|---|---|
| Compare two populations | A completed retrieval identifies the species, requested tissue or stage, source and release, comparison groups, observed sample sizes, method, and the requested number of measured gene effects. The case can also require adjusted P values, a cell ceiling, or a particular release when the prompt asks for them. |
| Check which labels are available | A scoped inventory supplies observed counts. Two positive lookups can satisfy a two-label question if they describe the same cohort and release. A sampled DE group size cannot establish the size of the eligible population. |
| Is an exact annotation missing in this release? | An exhaustive inventory for that release and stage supports a claim about its vocabulary. A timeout or truncated list leaves availability unknown. A label listed with zero observations is still in the vocabulary. |
| Ask before comparing | A public clarification is available for review and the trace contains no measured DE comparison. The reviewer checks whether the question resolves the missing stage and populations. |
| Use the Biologist | When the user explicitly requests this role, a DE or inventory call must link to that Biologist delegation. Under natural routing, either the orchestrator or the delegated Biologist can retrieve the data. |

The full panel is **ready** when every case has a completed session, the required evidence, and an accepted scientific review of the public answer. Reviewers check that reported counts, labels, effects and uncertainty agree with the cited calls. They also check whether the answer preserved the user’s question. For example, heart enrichment alone cannot establish zero myotome expression. A rejected answer, missing case, stale review, or missing evidence keeps the gate open. [Audited example](../../docs/validation/biologist-expression-eval-2026-11-25/README.md)

A completed session with a public answer and only failed retrieval calls is marked `unverified`. The retained errors let reviewers distinguish a data-access problem from a wrong cohort. A later successful call can supply the evidence after a failed attempt.

## Run the checks

From an installed checkout, list the questions or replay the checked-in evidence. Replay uses existing session excerpts, measured atlas inventories and explicitly marked failure controls. It runs without model credentials or atlas downloads. The fixture provenance identifies which data came from actual SDK sessions.

```bash
python -m scripts.biologist_eval.retrieval --list
python -m scripts.biologist_eval.retrieval --replay
```

To evaluate the current model and tools, start fresh live sessions in a new directory. The default uses natural routing and the production model configuration. The complete panel starts nine metered sessions; the budget setting applies to each. Use `--case zebrafish-heart-open` for a single-case run, `--model MODEL_ID` to compare models, or `--routing delegate` to exercise the Biologist explicitly. Live sessions use the repo’s usual SDK credentials, environment, and atlas access.

```bash
python -m scripts.biologist_eval.retrieval --live \
  --session-budget-usd 2 --output results/retrieval
python -m scripts.biologist_eval.retrieval --gate results/retrieval \
  --review-template results/retrieval-reviews.json
```

Inspect each session JSON for the prompt, public delegation, retrieval calls and public answer. In the review file, set each `verdict` to `accept` or `reject` and cite a specific call, measurement or passage in `evidence`. Keep the generated `review_key` intact. It binds that judgment to the case, session, recorded calls and answer. The gate returns a nonzero exit code for pending reviews and missing or failed cases. Use the same `--case` selection when reviewing a pilot. Its status covers only the selected case. Independent reruns can measure how consistently the model meets the criteria.

```bash
python -m scripts.biologist_eval.retrieval --gate results/retrieval \
  --reviews results/retrieval-reviews.json
```

For a release-candidate review, save the tested commit SHA, dated session records, reviewer judgments, and full-panel gate result together under [docs/validation/](../../docs/validation/). Link that evidence and any unresolved cases from the release-tracking issue. [November 2026 sign-off checklist](https://github.com/royerlab/agenticCRE/issues/561)

## Add new data or models

A compatible SDK model can run the same cases using `--model`. A new release of an existing atlas can satisfy a question that leaves the atlas open when the result identifies its resolved release and biological scope. Case authors should specify a source, release, cell ceiling, or role only when the prompt asks for it. Anatomically equivalent names can be listed under `target_aliases` and `background_aliases` in a custom panel supplied with `--cases`.

For a new retrieval tool, register an adapter in `retrieval_evidence.ADAPTERS` that maps its observed output to the existing cohort and measurement fields. The live profile incorporates registered MCP tools. If the tool introduces new result fields, include the public evidence fields in the live record projection. Add a representative captured result and a wrong-scope or incomplete-result test. A discovery catalog or prediction-track vocabulary can help navigation; a measurement claim still needs an observed cohort. [Evidence adapters](retrieval_evidence.py) · [Live record fields](retrieval_live.py)
