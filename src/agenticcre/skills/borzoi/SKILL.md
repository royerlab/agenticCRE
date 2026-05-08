---
role: ai-ml-scientist-agent
loaded_when: "DO NOT load — not yet integrated. This skill exists so the agent does not hallucinate when asked about Borzoi as a standalone integration."
status: not-yet-integrated
spec_anchors:
  - DECISIONS.md D-3 (stub Skills documented with full structure for forward-looking visibility)
---

# borzoi (standalone) — SKILL

> **Status: not-yet-integrated.** This file documents Borzoi as a
> potential standalone integration so the agent does not hallucinate
> when asked about it. Borzoi IS available in this project — but
> through the gReLU wrapper. See ``grelu-borzoi/SKILL.md`` for the
> active integration. This file is a **forward-looking blueprint** for
> a direct Borzoi integration if the lab ever needs to bypass gReLU.

## What this model does

Borzoi (Calico, Linder et al. 2025) is a multi-task track predictor
that successor to Enformer. It takes a 524 kb DNA context window and
predicts 7611 tracks — RNA-seq, CAGE, ATAC, DNase, ChIP-seq histone
marks and TF binding — across human and mouse genomes. The architecture
adds a 5'/3' UTR-aware decoder over Enformer.

Key distinguishing features:

- **524 kb context**, ~196 kb effective receptive field
- **7611 tracks** spanning RNA + chromatin
- **UTR-aware decoder** for terminal exon / poly-A site signals
- **Trained on Calico's internal data** with public ENCODE / FANTOM
  contributions

## Why not yet integrated (standalone)

Borzoi is wrapped via the gReLU library at https://genentech.github.io/gReLU/ ,
and the gReLU integration is the active path in this project (see
``grelu-borzoi/SKILL.md``). The standalone Borzoi repository
(https://github.com/calico/borzoi) is not directly wired into the
prediction / optimization MCP servers because:

1. gReLU already exposes Borzoi behind a stable, documented Python
   API that the rest of the project's gReLU family uses.
2. The standalone Borzoi inference path requires Calico's TFRecord
   format and a more bespoke pre-processing pipeline. The project's
   construct-registry abstraction would need a parallel adapter.
3. There is no current design need that gReLU-Borzoi cannot serve.

If we DO need standalone Borzoi (e.g. to access an internal Calico
weight checkpoint not exposed by gReLU, or to run a comparison vs the
gReLU wrapper), this file becomes the integration blueprint.

## Future integration path

If standalone Borzoi becomes necessary:

1. Add a new MCP tool ``predict_activity(model="borzoi", ...)``
   dispatching to a Calico-format inference wrapper.
2. Build a construct-to-TFRecord adapter so the construct registry
   can produce Borzoi inputs.
3. Reconcile the track index between gReLU's curated subset and the
   full 7611-track output — the comparison itself is a useful science
   sanity check.
4. Update ``model-selection/SKILL.md`` to add a row for "borzoi
   (standalone) — research / debugging only" with a tie-breaker rule
   vs ``grelu-borzoi``.
5. Flip this file's frontmatter to ``status: production`` and write
   the same Inputs / Outputs / Default parameters / Tool integration /
   Trade-offs / Citation sections that ``grelu-borzoi/SKILL.md`` has.

## What the agent should do if asked about Borzoi

1. Acknowledge that Borzoi is the underlying model.
2. Route to ``grelu-borzoi/SKILL.md`` for the active integration.
3. If the user explicitly asks for "standalone Borzoi" or "Calico
   Borzoi," explain that the standalone path is not wired up yet and
   redirect them to gReLU-Borzoi.
4. Do NOT attempt to call ``predict_activity(model="borzoi")`` — the
   dispatcher will reject the model name with an
   ``UnknownModelError``. (gReLU-Borzoi uses ``model="grelu-borzoi"``.)

## Citation

> Linder, J., Srivastava, D., Yuan, H., Agarwal, V., Kelley, D.R.
> *"Predicting RNA-seq coverage from DNA sequence as a unifying model
> of gene regulation."* Nature Genetics (2025). Calico repo:
> https://github.com/calico/borzoi.

---

> **Anti-recipe disclaimer (M1-domain contract).** Forward-looking
> blueprint only. Do not use as a runtime route — see
> ``grelu-borzoi/SKILL.md``.
