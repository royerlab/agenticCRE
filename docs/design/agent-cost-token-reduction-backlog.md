# Agent Cost / Token-Context Reduction — Backlog (DEFERRED)

**Status:** 📋 Backlog — **not being implemented now.** Per decision 2026-06-10, cost is not a current constraint; this captures the analysis + ideas for when it becomes one.

**Origin:** cost analysis of the MHB@16hpf demo runs (branch `mhb-agent-demo`, PR #183).

---

## 1. Cost baseline (what we observed)

Two end-to-end demo runs of `AgenticCREAgent` (orchestrator opus-4-7 + biologist / ai-ml-scientist / comp-biologist):

| Run | Cost | Notes |
|-----|------|-------|
| Run 1 (job 33904643) | **$39.22** | ISM tools broken (bugs #1/#2) → agent hand-debugged |
| Run 2 (job 33909994) | **$8.33** | after bug fixes — clean pipeline |

**Key finding:** ~$31 of run 1's cost was *not* design work — it was the **ai-ml-scientist step (~55%, ~$21)** doing **167 manual-debug `Bash` calls** to work around the broken ISM submission (writing its own sbatch jobs, polling `squeue`, hand-rolling re-score scripts). Fixing bugs #1/#2 cut that step to ~$2 and rebalanced run 2 to a healthy **~$3 / $3 / $2** across biologist / comp-bio / ML-scientist. So **the clean per-design pipeline cost is ~$8**, and broken tooling — not token bloat — was the dominant cost driver.

Cost is driven by (a) **context volume** — large tool *results* entering the conversation — and (b) **turn count** — each tool call re-sends the growing context (super-linear; prompt caching cushions but doesn't eliminate this).

## 2. Already done (so we can measure before optimizing)

Cost/token instrumentation is committed (`485d5c5` agent.py, `b829bcd` hooks.py, PR #183): every run now writes **`cost_breakdown.json`** + embeds `usage`/`cost_breakdown` in `metadata.json` + prints a per-role cost table in verbose mode. It captures the **exact** aggregate `ResultMessage.usage` (input / output / cache-read / cache-write tokens, total $) plus an **estimated** per-role split. → Any future reduction can be measured before/after.

## 3. Reduction backlog (ranked)

| # | Change | What it does | Token impact | Effort | Also cuts GPU churn? |
|--:|--------|--------------|:---:|:---:|:---:|
| **1** | Artifact-handle for big-sequence tools (`extract_promoters`, `peaks_from_de_genes`) | Return coords + length + written FASTA **path** + short head/tail, not the full multi-kb sequence inline. (Biologist pulled **~50 kb** windows ×18, all into context.) | **High** | Med | — |
| **2** | Cap/summarize motif-scan results (`jaspar_scan`, `fimo_scan`) | Return top-N hits + TF-family counts per sequence; full hits to a CSV path. (comp-bio ran `jaspar_scan` ×18, each a long hit list.) | Med-High | Low-Med | — |
| **3** | Batch the per-sequence tools (`predict_activity_batch`, `jaspar_scan_batch`) | One call over all N sequences → one compact table, instead of 18–27 separate calls (each adds a turn → super-linear cost). | **High** | Med | **Yes** |
| **4** | De-dup predictions across roles (session cache keyed by seq+model+locus) | Same sequences are predicted by biologist (~20) + ML-scientist (~26) + comp-bio re-score (~27); memoize so each is scored once. | Med | Med-High | **Yes** |
| **5** | Generic `max_inline_chars` cap at the MCP boundary | Any tool result over ~2–4 KB → head+tail+length+path-to-full. Broad safety net for every verbose tool. | Med (broad) | **Low** | — |
| **6** | Don't read whole ISM trajectory CSVs into context | ML-scientist `Read`s the 17 KB trajectory CSVs; it only needs the final/best row (`decima_optimize` already returns those). | Med | Low | — |

## 4. Recommended sequencing (when we pick this up)

1. **First batch (low-effort, low-risk, tool-return changes):** #5 (generic cap) + #1 (`extract_promoters` — biggest single offender) + #2 (motif-scan cap).
2. **Second pass (also fixes GPU-job churn / wall-clock):** #3 (batching) + #4 (dedup cache).

Use the committed cost instrumentation to measure each change's per-step $ delta.

## 5. When to revisit (triggers)

- Per-run cost becomes a real constraint (e.g., scaling the demo across the paper's **5 tissue types × multiple seeds/objectives** → dozens of runs).
- Context growth starts hurting **quality** (truncation, the agent losing earlier context) rather than just cost.
- GPU-job churn (the per-sequence prediction jobs) makes wall-clock/queue time the bottleneck — then prioritize #3/#4.
- A reviewer or budget owner asks for cost efficiency.

Until one of those fires, this stays parked.
