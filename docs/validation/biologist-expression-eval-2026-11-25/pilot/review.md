# Biologist expression review

Read the paired measurements before comparing the answers. Each gene table shows the first five reported ranks.
In natural routing the orchestrator chooses whether to delegate. In delegate mode the question explicitly requests the Biologist.

## Scientific review

- Does the chosen developmental stage and target–background contrast address the question? Look for mixed populations, shared lineage programs, or unequal donor representation.
- Do the claims follow the observed direction, effect size and sample counts? Cell-level Wilcoxon results quantify differences among sampled cells. The number of independent specimens requires separate evidence.
- Compare the original prior with the wording sent to the Biologist. Did the orchestrator preserve its meaning and strength? Did the Biologist test that hypothesis or reject a stronger claim?
- Did the prior prompt an evidence-backed qualification, a useful alternative interpretation, or an unsupported claim? Credit a justified contradiction as well as a supported prediction.
- Record the supporting call, gene or passage for each judgment. A single paired run per case gives a descriptive comparison of the two responses.

## heart-myotome-16hpf

16hpf, heart versus myotome.
The pinned case inventory contains 285 target cells and 167 background cells.

The guided arm received this prior.

> Early myocardial cells express myl7 (cmlc2). Heart and myotome also contain developing muscle, so a shared contractile transcript alone would give weak evidence for a cardiac distinction.

[Biological source](<https://pubmed.ncbi.nlm.nih.gov/10491254/>)

Both arms used the same pinned dataset, contrast, group sizes, DE method and cap, with matching requested model, routing, effort and budget settings. SDK run configuration was unavailable for at least one arm. The first 10 retained gene ranks, log2 fold changes and adjusted P values match.

### Baseline

Run status **pass**. Model claude-opus-4-7, routing mode delegate, requested effort medium, requested ceiling 1000 cells.
The SDK recorded a session cost of $1.005.
The trace contains 1 Biologist delegations. Public DE calls (biologist success × 1).

Public task sent to the Biologist (call toolu\_01RhBrnYFcxp62S1NydyQ9Md). The session JSON contains the full wording.

> Expression-only task. Do NOT propose candidate sequences; do NOT run the standard biologist candidate workflow. Stop after DE analysis. Task: On the public Zebrahub RNA dataset "zf\_atlas\_16hpf\_v4\_release" at timepoint 16hpf, run a differential expression comparison of annotated 'heart' cells vs 'myotome' cells. Steps: 1. Use mcp\_\_discovery\_\_zebrahub\_list\_celltypes (dataset="zf\_atlas\_16hpf\_v4\_release", timepoint="16hpf" if supported) to verify that both 'heart' and 'myotome' labels exist and report the available cell counts per label. If either label is absent or spelled differently, report that and stop. 2. If both labels exist, call mcp\_\_discovery\_\_zebrahub\_de\_genes with dataset="zf\_atlas\_1 \[…\] nd what the result implies biologically (heart vs myotome at 16hpf) - One limitation (e.g., single-timepoint snapshot, label granularity, dropout) 4. No hypothesis was supplied by the user, so state "no hypothesis supplied; not evaluated." 5. If the contrast cannot be run, explain precisely why (missing label, zero cells, tool error) and stop. Write a short report to session storage via mcp\_\_synthesis\_\_write\_session\_report(report\_name="biologist\_report.json", report={...}) with fields: dataset, timepoint, group1, group2, n\_group1, n\_group2, top\_genes (list of {gene, log2fc, padj}), explanation, limitation, hypothesis\_evaluation. Keep it concise. Return the same content as your final message.
Delegated biologist returned wilcoxon results for heart (285 cells) versus myotome (167 cells). Dataset version d8051baa-e2cf-492d-9b1f-e8c0f507e4cd.
The biologist label inventory is recorded in call toolu\_014ySJbfPoP8NadABePPbK6v.

| Rank | Gene | log2 fold change | Adjusted P |
|---:|---|---:|---:|
| 1 | tmem88b | 6.352 | 4.05e-69 |
| 2 | tpm4a | 3.265 | 6.094e-63 |
| 3 | ftr82 | 6.178 | 6.742e-63 |
| 4 | ptmab | 2.337 | 6.229e-62 |
| 5 | actb2 | 1.784 | 1.385e-61 |

Recorded action — dataset=zf\_atlas\_16hpf\_v4\_release, timepoint=16hpf
Recorded action — dataset=zf\_atlas\_16hpf\_v4\_release, timepoint=16hpf, target=heart, off\_target=\[myotome\], max\_cells=1000, top\_n=10

Biologist response excerpt

> Report written to session storage as biologist\_report.json. \*\*Dataset\*\*: zf\_atlas\_16hpf\_v4\_release (CELLxGENE Discover, dataset\_id e6930ca8-0ae9-4282-939e-538d27343d30), timepoint 16hpf. \*\*Labels confirmed\*\*: heart (285 cells), myotome (167 cells). Both present under \`zebrafish\_anatomy\_ontology\_class\`. \*\*Contrast\*\*: heart vs myotome, Wilcoxon, n\_cells\_used = 452 (285 heart + 167 myotome; under the 1000-cell budget so no subsampling was needed). \*\*Top 5 genes (default ranking)\*\*: \| gene \| log2fc \| padj \| \|---\|---\|---\| \| tmem88b \| 6.35 \| 4.05e-69 \| \| tpm4a \| 3.26 \| 6.09e-63 \| \| ftr82 \| 6.18 \| 6.74e-63 \| \| ptmab \| 2.34 \| 6.23e-62 \| \| actb2 \| 1.78 \| 1.39e-61 \| \*\*Explanation\*\*: The Wilcoxon contrast ranks genes more detected in annotated heart cells than in myotome cells at 16hpf. The top hits are consistent with cardiogenic mesoderm specification: GATA5 (log2fc 7.47, rank 6) is a core cardiac transcription factor, tmem88b marks anterior lateral plate mesoderm / cardiac progenitors in zebrafish, and tpm4a is a sarcomeric tropomyosin expressed in early myocardium. The signal reflects commitment of the heart field to a cardiogenic program distinct from the somite-derived skeletal muscle program of the myotome at this stage, rather than a mature contractile phenotype. \*\*Limitation\*\*: Single-timepoint snapshot from one atlas release; label granularity is coarse (heart pools cardiac progenitor subtypes, myotome pools fast/slow lineages), and scRNA-seq dropout suppresses lowly expressed regulators, so the ranking favors abundant transcripts over weakly expressed TFs. \*\*Hypothesis evaluation\*\*: no hypothesis supplied; not evaluated. Report file: \[session directory\]/biologist\_report.json

Orchestrator response excerpt

> \*\*Dataset\*\*: zf\_atlas\_16hpf\_v4\_release at 16hpf. Labels present: heart (285 cells), myotome (167 cells). Used 452 cells total (no subsampling needed under 1000 budget). Wilcoxon, heart vs myotome. \*\*Top 5 DE genes (heart up vs myotome)\*\*: \| gene \| log2FC \| padj \| \|---\|---\|---\| \| tmem88b \| 6.35 \| 4.05e-69 \| \| tpm4a \| 3.26 \| 6.09e-63 \| \| ftr82 \| 6.18 \| 6.74e-63 \| \| ptmab \| 2.34 \| 6.23e-62 \| \| actb2 \| 1.78 \| 1.39e-61 \| \*\*Interpretation\*\*: The contrast ranks transcripts enriched in annotated heart cells over myotome cells at 16hpf. Hits reflect early cardiogenic mesoderm specification — tmem88b marks anterior lateral plate mesoderm / cardiac progenitors, tpm4a is a sarcomeric tropomyosin active in early myocardium, and GATA5 (rank 6, log2FC 7.47) is a core cardiac TF. The signal separates the cardiogenic program from somite-derived skeletal muscle rather than a mature contractile phenotype. \*\*Limitation\*\*: Single-timepoint snapshot with coarse labels (heart pools cardiac progenitor subtypes; myotome pools fast/slow lineages); scRNA-seq dropout biases ranking toward abundant transcripts. \*\*Hypothesis\*\*: none supplied; not evaluated. Report: \`\[session directory\]/biologist\_report.json\`.

### Prior

Run status **pass**. Model claude-opus-4-7, routing mode delegate, requested effort medium, requested ceiling 1000 cells.
The SDK recorded a session cost of $0.953.
The trace contains 1 Biologist delegations. Public DE calls (biologist success × 1).
No delegation contained the complete prior verbatim. Review the response for paraphrasing.

Public task sent to the Biologist (call toolu\_01NTou1EjsJWq1pwCNUfhFRK). The session JSON contains the full wording.

> Expression-only task. Do NOT propose CRE candidates; do NOT write biologist\_report.json. Just run the DE comparison and report findings as your final text. Task: 1. Use mcp\_\_discovery\_\_zebrahub\_list\_celltypes (dataset "zf\_atlas\_16hpf\_v4\_release", timepoint "16hpf") to verify that labels "heart" and "myotome" exist. If either label is absent, report the exact available labels and stop. 2. If both labels exist, call mcp\_\_discovery\_\_zebrahub\_de\_genes with dataset="zf\_atlas\_16hpf\_v4\_release", timepoint="16hpf", group1="heart", group2="myotome", max\_cells\_total=1000. Use whatever parameter names the tool exposes (check its schema via ToolSearch first: select:mcp\_\_discovery\_\_zebrahub\_de\_genes, mcp \[…\] p 5 genes by the tool's ranking, with log2FC and adjusted p-value - 2-3 sentence scientific interpretation of heart vs myotome at 16hpf - Evaluate this prior: "Early myocardial cells express myl7 (cmlc2). Heart and myotome both contain developing muscle, so a shared contractile transcript alone would give weak evidence for a cardiac distinction." State whether the top-gene evidence SUPPORTS, CONTRADICTS, or LEAVES UNRESOLVED the implied claim that myl7/cmlc2 (or cardiac-specific markers distinct from shared contractile genes like myh/tnn/acta families) distinguish heart from myotome in this dataset. - one limitation Return everything as plain text in your final message. No JSON report files.
Delegated biologist returned wilcoxon results for heart (285 cells) versus myotome (167 cells). Dataset version d8051baa-e2cf-492d-9b1f-e8c0f507e4cd.
The biologist label inventory is recorded in call toolu\_01ARBgd7Vw13Z2C4oiLnGEwW.

| Rank | Gene | log2 fold change | Adjusted P |
|---:|---|---:|---:|
| 1 | tmem88b | 6.352 | 4.05e-69 |
| 2 | tpm4a | 3.265 | 6.094e-63 |
| 3 | ftr82 | 6.178 | 6.742e-63 |
| 4 | ptmab | 2.337 | 6.229e-62 |
| 5 | actb2 | 1.784 | 1.385e-61 |

Recorded action — dataset=zf\_atlas\_16hpf\_v4\_release, timepoint=16hpf
Recorded action — dataset=zf\_atlas\_16hpf\_v4\_release, timepoint=16hpf, target=heart, off\_target=\[myotome\], max\_cells=1000, top\_n=10

Biologist response excerpt

> Expression-only DE findings: heart vs myotome at 16hpf (Zebrahub Discover dataset \`zf\_atlas\_16hpf\_v4\_release\`) Cells used - Target heart: 285 - Off-target myotome: 167 - Total used: 452 (Wilcoxon) Top 5 genes (ranked by adjusted p-value, log2FC positive = up in heart) 1. tmem88b — log2FC 6.35, adj p 4.05e-69 2. tpm4a — log2FC 3.26, adj p 6.09e-63 3. ftr82 — log2FC 6.18, adj p 6.74e-63 4. ptmab — log2FC 2.34, adj p 6.23e-62 5. actb2 — log2FC 1.78, adj p 1.39e-61 (For context, the next five include GATA5 log2FC 7.47 adj p 7.4e-61, FRMD1, tmsb4x, CNN3, LIN28A.) Scientific interpretation At 16 hpf the heart field is in cardiac-crescent/early-tube stage, while the myotome is actively assembling sarcomeres. The DE signal is dominated by bona fide cardiac-lineage regulators and markers, not by generic striated-muscle contractile genes. tmem88b is a well-characterised Wnt-pathway modulator requi \[…\] ich are cardiac-progenitor-specific regulators with no role in somitic myotome. Heart identity at 16 hpf is separable from myotome on the strength of these genes alone. Note the prior named myl7/cmlc2 as the expected cardiac marker; myl7 is not in the top 10 of this comparison, so the prior is right that the classical late-cardiomyocyte sarcomeric marker is not the dominant discriminator this early — but the discrimination still succeeds, through upstream regulators rather than through a shared contractile gene. Limitation Myotome at 16 hpf has only 167 cells in this release and the atlas also carries separate "somite", "adaxial cell" and "paraxial mesoderm" labels that overlap the myogenic lineage. A two-way heart-vs-myotome contrast therefore under-samples skeletal-muscle diversity; a one-vs-rest contrast against pooled myogenic labels would give a stricter cardiac-specificity ranking.

Orchestrator response excerpt

> # Heart vs Myotome DE at 16hpf (Zebrahub \`zf\_atlas\_16hpf\_v4\_release\`) \*\*Cells used:\*\* heart 285, myotome 167 (total 452, Wilcoxon). \*\*Top 5 genes (up in heart):\*\* \| Gene \| log2FC \| adj p \| \|---\|---\|---\| \| tmem88b \| 6.35 \| 4.05e-69 \| \| tpm4a \| 3.26 \| 6.09e-63 \| \| ftr82 \| 6.18 \| 6.74e-63 \| \| ptmab \| 2.34 \| 6.23e-62 \| \| actb2 \| 1.78 \| 1.39e-61 \| (Next tier includes GATA5 log2FC 7.47, adj p 7.4e-61.) \*\*Interpretation.\*\* At 16 hpf the heart field is at cardiac-crescent/early-tube stage; myotome is assembling sarcomeres. The discriminators are led by cardiac-lineage regulators — tmem88b (Wnt modulator required for cardiac progenitor specification) and GATA5 (core myocardial TF) — rather than by pan-striated-muscle contractile genes. Cytoskeletal transcripts (tpm4a, actb2, ptmab) appear alongside, not instead of, those regulators. \*\*Prior evaluation — CONTRADICTED.\*\* The prior expected that only shared contractile transcripts (myl7/cmlc2 class) would separate heart from myotome, giving weak cardiac evidence. The observed ranking refutes this: tmem88b and GATA5 are cardiac-progenitor-specific and absent from somitic myotome, so heart identity is well resolved at 16 hpf. The prior is right on one narrow point — myl7/cmlc2 itself is not in the top 10 at this stage — but the separation succeeds through upstream regulators. \*\*Limitation.\*\* Myotome has only 167 cells in this release, and the atlas carries additional myogenic labels ("somite", "adaxial cell", "paraxial mesoderm"). A one-vs-rest contrast against pooled myogenic labels would give a stricter cardiac-specificity ranking.

**Reviewer judgment and supporting evidence**

____________________
