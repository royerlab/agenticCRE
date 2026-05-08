---
role: ai-ml-scientist-agent
loaded_when: "DO NOT load — not yet integrated. This skill exists so the agent does not hallucinate when asked about Enformer."
status: not-yet-integrated
spec_anchors:
  - DECISIONS.md D-3 (stub Skills documented with full structure)
---

# enformer — SKILL

> **Status: not-yet-integrated.** Forward-looking blueprint only.

## What this model does

Enformer (Avsec et al., DeepMind 2021) is a long-context Transformer
predictor of regulatory features from DNA sequence. It accepts a
**~200 kb context window** and predicts ~5,000 tracks across human and
mouse — RNA-seq, CAGE, DNase / ATAC, ChIP histone marks, and TF
binding.

Key distinguishing features:

- **~200 kb context window** (smaller than Borzoi's 524 kb)
- **~5,000 tracks** (subset of what Borzoi covers)
- **First long-context regulatory Transformer** — historical reference
  point for the field, predates Borzoi
- Pretrained weights publicly available; multiple wrappers exist
  (TensorFlow Hub, gReLU)

## Why not yet integrated

Enformer is **superseded by Borzoi** for this project's needs:

1. Borzoi covers a strict superset of Enformer's tracks (7611 vs 5000)
   with longer context (524 kb vs 200 kb).
2. The active gReLU integration (``grelu-borzoi``) exposes Borzoi
   behind the same dispatcher; a parallel ``grelu-enformer`` wrapper
   would duplicate the integration cost.
3. The only research case for Enformer specifically is reproducibility
   of older lab benchmarks that used Enformer-only predictions. None
   of the active milestones require this.

If we DO need Enformer (e.g. comparison study for a manuscript revision,
or a public-data reproducibility check that requires the exact
Enformer weights), this file becomes the integration blueprint.

## Future integration path

1. Add ``predict_activity(model="grelu-enformer", ...)`` (gReLU exposes
   Enformer in addition to Borzoi).
2. Update ``model-selection/SKILL.md`` to add Enformer as a comparison-
   only option with a tie-breaker rule vs ``grelu-borzoi`` (Enformer
   only when reproducing pre-2024 benchmarks).
3. Flip frontmatter to ``status: production`` and write Inputs /
   Outputs / Default parameters / Tool integration / Trade-offs /
   Citation sections matching ``grelu-borzoi/SKILL.md``.

## What the agent should do if asked about Enformer

1. Acknowledge Enformer's role as a long-context regulatory Transformer.
2. Recommend ``grelu-borzoi`` for the same use case (superset of tracks,
   longer context).
3. If the user explicitly asks for an Enformer comparison, explain
   the integration is not wired up yet and ask whether they want to
   open an issue to integrate it.
4. Do NOT attempt to call ``predict_activity(model="enformer")`` or
   ``model="grelu-enformer"`` — the dispatcher will raise
   ``UnknownModelError``.

## Citation

> Avsec, Ž., Agarwal, V., Visentin, D., et al. *"Effective gene
> expression prediction from sequence by integrating long-range
> interactions."* Nature Methods 18, 1196-1203 (2021). DeepMind repo:
> https://github.com/deepmind/deepmind-research/tree/master/enformer.

---

> **Anti-recipe disclaimer (M1-domain contract).** Forward-looking
> blueprint only. Do not use as a runtime route — see
> ``grelu-borzoi/SKILL.md``.
