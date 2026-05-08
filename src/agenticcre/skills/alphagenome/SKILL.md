---
role: ai-ml-scientist-agent
loaded_when: "DO NOT load — not yet integrated. This skill exists so the agent does not hallucinate when asked about AlphaGenome."
status: not-yet-integrated
spec_anchors:
  - DECISIONS.md D-3 (stub Skills documented with full structure)
---

# alphagenome — SKILL

> **Status: not-yet-integrated.** Forward-looking blueprint only.

## What this model does

AlphaGenome (DeepMind, released 2025) is a long-context multi-task
DNA model with a **~1 Mb input window** and a broad set of regulatory
prediction tracks across multiple species. It extends the Enformer /
Borzoi line by:

- **~1 Mb context window** (~5x Borzoi, ~5x Enformer)
- **Cross-species support** (human + mouse + others, depending on
  release variants)
- **Variant-effect interpretation** as a built-in API
- **Track set comparable to or larger than Borzoi**, including
  splicing-specific outputs
- API access via Google Cloud (free tier for research, see
  https://deepmind.google/discover/blog/alphagenome-ai-for-better-understanding-the-genome/ )

## Why not yet integrated

Two reasons:

1. **Released after the design freeze.** The role-based architecture
   in this project was finalized before AlphaGenome's public release.
   Adding it would require revisiting the model-selection decision
   tree and the agent prompts; the work was deferred to keep the
   NeurIPS 2026 / Nature Methods milestone scope stable.
2. **API-only access pattern is different.** AlphaGenome is primarily
   API-served (cloud inference) rather than a local-weight model.
   The MCP execution-router design assumes local GPU inference for
   long-running optimization runs; the API pattern would need a new
   execution mode (``AGENTICCRE_EXECUTION_MODE=alphagenome_api``).

## Future integration path

If AlphaGenome becomes part of the project:

1. Add a new execution mode in ``execution.py`` for API-served models
   (rate limits, retry policy, cost tracking).
2. Add ``predict_activity(model="alphagenome", ...)`` dispatching to
   the AlphaGenome client. Forward inference is feasible; large-scale
   ISM is bounded by API cost.
3. Update ``model-selection/SKILL.md`` to add AlphaGenome with the
   1 Mb-context comparison tier — explicitly note that its main
   strength (long-range context, cross-species transfer) is orthogonal
   to the lab's near-term 200 bp design needs.
4. Flip frontmatter to ``status: production`` and write Inputs /
   Outputs / Default parameters / Tool integration / Trade-offs /
   Citation sections matching ``grelu-borzoi/SKILL.md``, with the
   added "API rate limit" caveat.

## What the agent should do if asked about AlphaGenome

1. Acknowledge AlphaGenome's longer context window and cross-species
   capability.
2. Note that local-weight, GPU-friendly Borzoi (via ``grelu-borzoi``)
   is the active integration; AlphaGenome's API-served pattern is not
   yet wired into the execution router.
3. If the user wants a long-range or cross-species prediction
   specifically, explain the gap and offer to fall back to
   ``grelu-borzoi`` with a note that the 524 kb vs 1 Mb context is
   the trade-off.
4. Do NOT attempt to call ``predict_activity(model="alphagenome")`` —
   raises ``UnknownModelError``.

## Citation

> DeepMind / Google. AlphaGenome: AI for better understanding the
> genome (2025). https://deepmind.google/discover/blog/alphagenome-ai-for-better-understanding-the-genome/

---

> **Anti-recipe disclaimer (M1-domain contract).** Forward-looking
> blueprint only. Do not use as a runtime route — see
> ``grelu-borzoi/SKILL.md`` for the active long-context integration.
