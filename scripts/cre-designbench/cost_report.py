#!/usr/bin/env python
"""Where the money goes: per-run and per-tool API cost attribution.

The SDK bills per token, not per tool call, so no tool has a true price tag.
What IS measurable, and what actually drives the bill:

  * Token classes, from ``metadata.usage``. Cache CREATION dominates — on one
    $23.08 cell it was 621,436 tokens (~$11.6 at Opus cache-write rates)
    against 330,353 cache reads (~$0.50). Every time a tool dumps a large
    result into context, the next turn re-caches the grown prefix.
  * Context bytes each tool pushes into that prefix — ``full_return`` size.
    This is the causal lever: it is what turns into cache-creation tokens.
  * Wall time per tool, from ``observation_log.jsonl`` (``duration_s``),
    which the SDK's ToolCallRecord leaves unset.
  * Per-role attribution, via the log's ``agent_role``.

So per-tool dollars are reported as a SHARE of run cost apportioned by
returned bytes — a proxy, labelled as one, not a measurement.

    python cost_report.py --out results/cre-designbench/run1 [--markdown x.md]
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

# Opus 4.x/5 per-Mtok list prices, for explaining the split. total_cost_usd
# from the SDK stays authoritative; these only apportion it.
PRICE_PER_MTOK = {
    "input_tokens": 15.00,
    "output_tokens": 75.00,
    "cache_creation_input_tokens": 18.75,
    "cache_read_input_tokens": 1.50,
}


def _load_traces(out: Path) -> list[dict]:
    tdir = out / "traces"
    files = sorted(tdir.glob("*.json")) if tdir.is_dir() else []
    traces = []
    for f in files:
        try:
            traces.append(json.loads(f.read_text()))
        except json.JSONDecodeError:
            continue
    return traces


def _durations_by_tool(cell_dir: Path) -> tuple[dict, dict]:
    """(seconds_by_tool, seconds_by_role) from observation_log.jsonl — the
    only place per-call duration is recorded."""
    secs, roles = defaultdict(float), defaultdict(float)
    for log in cell_dir.rglob("observation_log.jsonl"):
        for line in log.read_text().splitlines():
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            try:
                s = float(d.get("duration_s") or 0)
            except (TypeError, ValueError):
                s = 0.0
            secs[d.get("tool") or "?"] += s
            roles[d.get("agent_role") or "orchestrator"] += s
    return dict(secs), dict(roles)


def main(argv=None):
    p = argparse.ArgumentParser(description="CRE-DesignBench cost attribution")
    p.add_argument("--out", required=True)
    p.add_argument("--markdown")
    p.add_argument("--top", type=int, default=14)
    a = p.parse_args(argv)

    out = Path(a.out)
    traces = _load_traces(out)
    if not traces:
        print(f"no traces under {out}/traces")
        return 0

    tot_cost = 0.0
    tok = defaultdict(int)
    per_item = []
    bytes_by_tool = defaultdict(int)
    calls_by_tool = defaultdict(int)
    secs_by_tool = defaultdict(float)
    secs_by_role = defaultdict(float)

    for t in traces:
        rm = t.get("run_metadata") or {}
        cost = rm.get("total_cost_usd") or 0.0
        tot_cost += cost
        for k, v in (rm.get("usage") or {}).items():
            if isinstance(v, int):
                tok[k] += v
        per_item.append((cost, rm.get("wall_seconds") or 0, t.get("item_id"),
                         t.get("status"), len(t.get("tool_calls") or [])))
        for c in t.get("tool_calls") or []:
            n = c.get("name") or "?"
            calls_by_tool[n] += 1
            bytes_by_tool[n] += len(json.dumps(c.get("full_return") or "",
                                               default=str))
        cell = out / (t.get("item_id") or "") / f"rep{t.get('replicate', 0)}"
        if cell.is_dir():
            s_tool, s_role = _durations_by_tool(cell)
            for k, v in s_tool.items():
                secs_by_tool[k] += v
            for k, v in s_role.items():
                secs_by_role[k] += v

    n = len(traces)
    tot_bytes = sum(bytes_by_tool.values()) or 1
    L = [f"# Cost report — {out.name}", "",
         f"**{n} runs · ${tot_cost:.2f} total · ${tot_cost / n:.2f} mean/run**", ""]

    # --- token split: this is where the bill actually comes from ---
    L += ["## Token classes", "",
          "| class | tokens | list $ | share |", "|---|---:|---:|---:|"]
    est_total = sum(tok.get(k, 0) / 1e6 * v for k, v in PRICE_PER_MTOK.items()) or 1
    for k, price in sorted(PRICE_PER_MTOK.items(),
                           key=lambda kv: -tok.get(kv[0], 0) / 1e6 * kv[1]):
        v = tok.get(k, 0)
        est = v / 1e6 * price
        L.append(f"| {k} | {v:,} | ${est:.2f} | {100 * est / est_total:.0f}% |")
    L += ["", f"_List-price estimate ${est_total:.2f} vs SDK-reported "
              f"${tot_cost:.2f}; the SDK figure is authoritative._"]
    if tok.get("cache_creation_input_tokens", 0) > 2 * tok.get("cache_read_input_tokens", 1):
        L += ["", "> **Cache CREATION dominates cache reads.** Context is growing "
                  "faster than it is reused — large tool returns are re-caching the "
                  "prefix each turn. Trimming the biggest returns below is the "
                  "highest-leverage cost fix."]

    # --- per-tool: bytes pushed into context = the causal lever ---
    L += ["", "## Per-tool (ranked by context bytes returned)", "",
          "| tool | calls | return MB | ctx share | wall s | apportioned $* |",
          "|---|---:|---:|---:|---:|---:|"]
    for name, b in sorted(bytes_by_tool.items(), key=lambda kv: -kv[1])[:a.top]:
        share = b / tot_bytes
        bare = name.split("__")[-1] if name else "?"
        L.append(f"| `{name}` | {calls_by_tool[name]} | {b / 1e6:.2f} | "
                 f"{100 * share:.0f}% | {secs_by_tool.get(bare, 0):.0f} | "
                 f"${tot_cost * share:.2f} |")
    L += ["", "_*apportioned by returned bytes — a proxy for the cache-creation "
              "each tool causes, NOT a measured per-tool price._"]

    if secs_by_role:
        L += ["", "## Wall time by role", "", "| role | seconds |", "|---|---:|"]
        for r, s in sorted(secs_by_role.items(), key=lambda kv: -kv[1]):
            L.append(f"| {r} | {s:.0f} |")

    # --- per item: which tasks are expensive ---
    per_item.sort(reverse=True)
    L += ["", "## Most expensive items", "",
          "| item | $ | wall min | calls | status |", "|---|---:|---:|---:|---|"]
    for cost, wall, item, status, ncalls in per_item[:a.top]:
        L.append(f"| {item} | ${cost:.2f} | {wall / 60:.0f} | {ncalls} | {status} |")

    over = [x for x in per_item if x[0] > 100]
    if over:
        L += ["", "## ⚠ OVER $100/TASK CEILING",
              *[f"- {i}: ${c:.2f}" for c, _, i, _, _ in over]]

    report = "\n".join(L)
    print(report)
    if a.markdown:
        Path(a.markdown).write_text(report)
    return 1 if over else 0


if __name__ == "__main__":
    raise SystemExit(main())
