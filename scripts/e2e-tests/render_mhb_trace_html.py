#!/usr/bin/env python
"""Render a zebrafish MHB biologist pre-ISM session as a standalone HTML walkthrough.

Reuses the styling + step-card helpers from ``render_mammalian_traces_html.py``
(same directory) but adds an MHB-specific deliverable header:

  - run metadata (goal, model, timing, status),
  - the DE / marker genes the biologist anchored on,
  - the chosen candidate peaks table (gene, source, coords, ATAC fold-enrichment,
    MHB specificity = top1-vs-top2 celltype z, DE stats, composite rank, PMIDs),
  - the full step-by-step reasoning trace (one card per biologist tool call,
    amber reasoning callouts where a rationale was recorded).

The per-step reasoning is read from ``biologist_observation_log.jsonl`` (the
role-specific log where ``record_step`` rationales are spliced in by
``end_session``), falling back to ``observation_log.jsonl``.

Run (gReLu env):

    python scripts/e2e-tests/render_mhb_trace_html.py \
        --session examples/mhb_16hpf_biologist_pre_ism/session_20260604_120046_19712fb3 \
        --out     examples/mhb_16hpf_biologist_pre_ism/biologist_reasoning_trace.html
"""

import argparse
import html
import json
import sys
from pathlib import Path

# Reuse the committed renderer's CSS + helpers (same directory).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_mammalian_traces_html import (  # noqa: E402
    CSS,
    _ok_badge,
    _pretty_args,
    _pretty_result,
    _risk_badge,
)


def _load_jsonl(path: Path) -> list:
    out = []
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def _cand_cells(c: dict) -> dict:
    """Pull display fields from a candidate, tolerant of both schemas."""
    gene = c.get("gene") or c.get("anchor_gene") or "?"
    source = c.get("source") or c.get("candidate_type") or "?"
    coords = c.get("coords")
    if not coords:
        chrom, start, end = c.get("chrom"), c.get("start"), c.get("end")
        if chrom is not None and start is not None:
            coords = f"{chrom}:{start}-{end}" if end is not None else f"{chrom}:{start}"
    coords = coords or "?"
    p = c.get("provenance") or {}
    atac = p.get("atac_fold_enrichment", c.get("atac_peak_score"))
    # MHB specificity = how far the top (MHB) celltype z sits above the runner-up.
    t1c, t1z = p.get("v3_top1_celltype"), p.get("v3_top1_z")
    t2c, t2z = p.get("v3_top2_celltype"), p.get("v3_top2_z")
    if t1z is not None and t2z is not None:
        spec = f"{t1z:.2f} vs {t2c or '?'} {t2z:.2f}"
    else:
        spec = "—"
    de = p.get("de_rank")
    de_fc = p.get("de_log2fc")
    de_str = f"#{de} (log2FC {de_fc:.2f})" if de is not None and de_fc is not None else (f"#{de}" if de is not None else "—")
    rank = p.get("rank_score", c.get("rank_score"))
    rank_str = f"{rank:.3f}" if isinstance(rank, (int, float)) else "—"
    pmids = ", ".join(p.get("literature_citations", []) or []) or "—"
    return {
        "gene": gene, "source": source, "coords": coords,
        "atac": f"{atac:.2f}" if isinstance(atac, (int, float)) else "—",
        "spec": spec, "de": de_str, "rank": rank_str, "pmids": pmids,
    }


def _master_deliverable_html(report: dict) -> str:
    """Deliverable section for a full-pipeline master_report (Pareto + picks)."""
    pareto = report.get("pareto_front", []) or []
    picks = report.get("final_picks", []) or []
    ranked = report.get("ranked_candidates", []) or []
    summary = report.get("summary_markdown", "") or ""
    cb = report.get("cost_breakdown")

    def _num(v):
        return f"{v:.4f}" if isinstance(v, (int, float)) else "—"

    pick_rows = "".join(
        f"<tr><td>{i}</td><td><strong>{html.escape(str(p.get('seq_id', '?')))}</strong></td>"
        f"<td>{html.escape(str(p.get('role') or p.get('why') or ''))}</td></tr>"
        for i, p in enumerate(picks, 1)
    )
    front_rows = "".join(
        "<tr>"
        f"<td><strong>{html.escape(str(r.get('seq_id', '?')))}</strong></td>"
        f"<td>{html.escape(str(r.get('source', '')))}</td>"
        f"<td>{html.escape(str(r.get('objective', '')))}</td>"
        f"<td>{_num(r.get('target_mean'))}</td>"
        f"<td>{_num(r.get('background_mean'))}</td>"
        f"<td>{_num(r.get('log_gap'))}</td>"
        f"<td>{'✓' if r.get('on_pareto_log') else ''}</td>"
        f"<td>{'✓' if r.get('on_pareto_simple') else ''}</td>"
        "</tr>"
        for r in pareto
    )
    cost_block = ""
    if cb:
        cost_block = (
            '<div class="section-label" style="margin-top:1rem">Cost breakdown</div>'
            f'<pre class="result">{html.escape(json.dumps(cb, indent=2)[:1800])}</pre>'
        )
    return f"""
  <h2>Deliverable — master report (Pareto + ranked picks)</h2>
  <h3>Agent's ranked top-3 picks</h3>
  <table class="summary"><thead><tr><th>#</th><th>seq_id</th><th>role / rationale</th></tr></thead>
  <tbody>{pick_rows or '<tr><td colspan="3">(none)</td></tr>'}</tbody></table>

  <h3 style="margin-top:1.2rem">Pareto front ({len(pareto)} of {len(ranked)} ranked)</h3>
  <table class="summary"><thead><tr>
    <th>seq_id</th><th>source</th><th>objective</th><th>T</th><th>B</th><th>log_gap</th>
    <th>Pareto (log)</th><th>Pareto (simple)</th>
  </tr></thead><tbody>{front_rows or '<tr><td colspan="8">(none)</td></tr>'}</tbody></table>
  {cost_block}

  <div class="section-label" style="margin-top:1rem">Agent's summary (master_report.md)</div>
  <pre class="goal-box" style="max-height:none">{html.escape(summary)}</pre>
"""


def _deliverable_html(report: dict) -> str:
    if any(k in report for k in ("pareto_front", "final_picks", "ranked_candidates")):
        return _master_deliverable_html(report)
    de_genes = report.get("de_genes", [])
    cands = report.get("candidates", [])
    de_chips = " ".join(
        f'<code style="background:var(--soft);padding:1px 5px;border-radius:3px;'
        f'font-size:0.8rem">{html.escape(g)}</code>' for g in de_genes
    )
    rows = []
    for i, c in enumerate(cands, 1):
        d = _cand_cells(c)
        rows.append(
            "<tr>"
            f"<td>{i}</td>"
            f"<td><strong>{html.escape(d['gene'])}</strong></td>"
            f"<td>{html.escape(d['source'])}</td>"
            f"<td style='font-family:ui-monospace,monospace;font-size:0.8rem'>{html.escape(d['coords'])}</td>"
            f"<td>{html.escape(d['atac'])}</td>"
            f"<td style='font-size:0.82rem'>{html.escape(d['spec'])}</td>"
            f"<td style='font-size:0.82rem'>{html.escape(d['de'])}</td>"
            f"<td>{html.escape(d['rank'])}</td>"
            f"<td style='font-size:0.8rem'>{html.escape(d['pmids'])}</td>"
            "</tr>"
        )
    notes = report.get("notes", "")
    return f"""
  <h2>Deliverable — what the biologist produced</h2>
  <div class="meta meta-grid">
    <div><strong>Cell type:</strong></div><div>{html.escape(str(report.get('celltype')))}</div>
    <div><strong>Timepoint:</strong></div><div>{html.escape(str(report.get('timepoint')))}</div>
    <div><strong>ATAC available:</strong></div><div>{html.escape(str(report.get('atac_available')))}</div>
    <div><strong>DE genes:</strong></div><div>{len(de_genes)}</div>
    <div><strong>Candidate peaks:</strong></div><div>{len(cands)}</div>
  </div>

  <h3 style="margin-top:1.2rem">DE / marker genes anchored on ({len(de_genes)})</h3>
  <p style="line-height:2">{de_chips}</p>

  <h3 style="margin-top:1.2rem">Chosen candidate peaks ({len(cands)})</h3>
  <table class="summary"><thead><tr>
    <th>#</th><th>Gene</th><th>Source</th><th>Coords (GRCz11)</th>
    <th>ATAC z</th><th>MHB specificity (top1 z vs runner-up)</th>
    <th>DE rank</th><th>Rank score</th><th>PMIDs</th>
  </tr></thead><tbody>{''.join(rows)}</tbody></table>

  <div class="section-label" style="margin-top:1rem">Biologist notes</div>
  <pre class="goal-box" style="max-height:none">{html.escape(notes)}</pre>
"""


def _steps_html(records: list, all_roles: bool = False) -> str:
    parts = []
    for rec in records:
        role = rec.get("agent_role") or "orchestrator"
        if not all_roles and rec.get("agent_role") not in (None, "", "biologist"):
            continue
        step = rec.get("step", "?")
        tool = rec.get("tool", "?")
        args_pretty = _pretty_args(rec.get("args_summary", ""))
        reasoning = rec.get("reasoning", "")
        result_pretty = _pretty_result(rec.get("result_summary", ""))
        duration = rec.get("duration_s")
        timing = f"{duration:.3f}s" if isinstance(duration, (int, float)) else "?"
        head = (
            '<div class="step-head">'
            f'<span class="step-num">Step {html.escape(str(step))}</span>'
            f'<span class="badge badge-med">{html.escape(role)}</span>'
            f'<span class="tool-name">{html.escape(str(tool))}</span>'
            f'{_risk_badge(rec.get("risk_tier", ""))}{_ok_badge(rec.get("success"))}'
            f'<span class="timing">{html.escape(str(rec.get("timestamp", "")))} &middot; {timing}</span>'
            "</div>"
        )
        args_block = (
            f'<div class="section-label">Args</div><pre class="args">{html.escape(args_pretty)}</pre>'
            if args_pretty else ""
        )
        reasoning_block = (
            f'<div class="section-label">Reasoning</div><div class="reasoning">{html.escape(reasoning)}</div>'
            if reasoning else ""
        )
        result_block = ""
        if result_pretty:
            result_block = (
                '<div class="section-label">Result</div>'
                '<details><summary>Show result</summary>'
                f'<pre class="result">{html.escape(result_pretty)}</pre></details>'
            )
        parts.append(
            f'<article class="step">{head}{args_block}{reasoning_block}{result_block}</article>'
        )
    return "".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True, help="session_* directory")
    ap.add_argument("--out", required=True, help="output .html path")
    ap.add_argument("--log-file", default="biologist_observation_log.jsonl")
    ap.add_argument("--report", default="biologist_report.json")
    ap.add_argument("--all-roles", action="store_true",
                    help="render steps from ALL roles (full pipeline), not biologist-only")
    ap.add_argument("--title",
                    default="Zebrafish MHB @ 16hpf — Biologist Pre-ISM Reasoning Trace")
    ap.add_argument("--subtitle",
                    default="Endogenous-anchored candidate discovery (DE genes + ATAC peaks). "
                            "Stops before ISM/optimization. No GPU / no model scoring.")
    args = ap.parse_args()

    sess = Path(args.session).resolve()
    meta = json.loads((sess / "metadata.json").read_text())
    report = json.loads((sess / args.report).read_text())

    records = _load_jsonl(sess / args.log_file)
    if not records:
        records = _load_jsonl(sess / "observation_log.jsonl")
    n_reason = sum(1 for r in records if r.get("reasoning"))

    head_meta = [
        ("Session ID", meta.get("session_id", sess.name)),
        ("Model", meta.get("model", "")),
        ("Started", meta.get("start_time", "")),
        ("Ended", meta.get("end_time", "")),
        ("Status", meta.get("status", "")),
        ("Tool calls", str(len(records))),
        ("Calls with recorded reasoning", str(n_reason)),
    ]
    meta_rows = "".join(
        f"<div><strong>{html.escape(k)}:</strong></div><div>{html.escape(str(v))}</div>"
        for k, v in head_meta
    )

    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<title>{html.escape(args.title)}</title>
<style>{CSS}</style></head><body><div class="wrap">
  <h1>{html.escape(args.title)}</h1>
  <p class="meta">{html.escape(args.subtitle)}</p>
  <div class="meta meta-grid">{meta_rows}</div>

  <h2>Goal</h2>
  <pre class="goal-box">{html.escape(meta.get('goal', ''))}</pre>

  {_deliverable_html(report)}

  <h2>Step-by-step reasoning trace ({len(records)} call{"" if len(records) == 1 else "s"}, {n_reason} with recorded reasoning)</h2>
  {_steps_html(records, all_roles=args.all_roles) or '<p>No steps recorded.</p>'}

  <div class="footer">Generated by render_mhb_trace_html.py · source: <code>{html.escape(str(sess))}</code></div>
</div></body></html>
"""
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    print(f"wrote {out}  ({len(page)} bytes; {len(records)} steps, {n_reason} with reasoning)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
