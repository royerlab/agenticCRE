#!/usr/bin/env python3
"""Matrix runner for the no-harness baseline benchmark.

Runs {harness on/off} x {model} over a fixed task and dumps comparable
per-condition artifacts + a manifest. No scoring. See
docs/superpowers/specs/2026-06-02-no-harness-baseline-design.md.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Optional

# Env keys that route the SDK to the proxy. The runner scrubs these from the
# parent environment so a Claude-native condition can NEVER inherit a proxy
# URL the user exported (the proxy serves no claude-* model — leaking it would
# break/confound the Claude arm). Non-Claude conditions inject them explicitly
# via the agent's base_url/auth_token/small_fast_model params instead.
PROXY_ENV_KEYS = (
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_SMALL_FAST_MODEL",
    "ANTHROPIC_MODEL",
)

# Friendly name -> provider config. Secrets are NOT stored here; base_url /
# auth_token come from CLI args or env at build time.
#   is_claude:            routes natively (no proxy) when True.
#   harness_on_supported: True ONLY for the production Opus harness. The 3 role
#       agents hardcode model="opus", so harness-on with any other model would
#       silently mix orchestrator!=role-agent models (e.g. "Sonnet orchestrator
#       + Opus role agents"). Until role_agent_model is wired + smoke-tested,
#       harness-on is allowed for this entry only.
#   small_fast_model:     non-Claude MUST set one (the CLI makes background
#       small-model calls that must resolve on the proxy).
MODEL_REGISTRY = {
    "claude-opus-4-8": {"model": "claude-opus-4-8", "is_claude": True,
                        "harness_on_supported": True, "small_fast_model": None},
    "gpt-5":          {"model": "openai/gpt-5", "is_claude": False,
                        "harness_on_supported": False,
                        "small_fast_model": "openai/gpt-4o-mini"},
    "gemini-2.5-pro": {"model": "gemini/gemini-2.5-pro", "is_claude": False,
                        "harness_on_supported": False,
                        "small_fast_model": "gemini/gemini-2.0-flash-lite"},
    "qwen":           {"model": "ollama/qwen2.5-coder:32b", "is_claude": False,
                        "harness_on_supported": False,
                        "small_fast_model": "ollama/qwen2.5-coder:3b"},
}


@dataclass
class Condition:
    id: str
    model_name: str          # friendly registry key
    model: str               # actual model string passed to the SDK
    use_harness: bool
    base_url: Optional[str] = None
    auth_token: Optional[str] = None
    small_fast_model: Optional[str] = None
    role_agent_model: Optional[str] = None
    label: str = ""


def scrub_proxy_env(environ: dict) -> None:
    """Remove all proxy-routing keys from `environ` in place (e.g. os.environ),
    so Claude-native conditions don't inherit an exported ANTHROPIC_BASE_URL."""
    for key in PROXY_ENV_KEYS:
        environ.pop(key, None)


def build_conditions(models, harness_modes, proxy_url=None, proxy_token=None):
    """Return (conditions, skips).

    Skips (logged, never silent):
      - harness-on for any model whose registry entry is not
        ``harness_on_supported`` (v1: production Opus only);
      - any non-Claude model when proxy_url/proxy_token are not both provided
        (would otherwise route a proxy model at the native Anthropic endpoint).
    """
    conditions: list[Condition] = []
    skips: list[str] = []
    have_proxy = bool(proxy_url) and bool(proxy_token)
    for name in models:
        cfg = MODEL_REGISTRY[name]
        is_claude = cfg["is_claude"]
        if not is_claude and not have_proxy:
            skips.append(
                f"SKIP {name}: non-Claude model requires --proxy-url and "
                f"--proxy-token (or $ANTHROPIC_BASE_URL/$ANTHROPIC_AUTH_TOKEN)."
            )
            continue
        for use_harness in harness_modes:
            if use_harness and not cfg["harness_on_supported"]:
                skips.append(
                    f"SKIP {name} harness-on: harness-on is supported only for "
                    f"the production Opus harness in v1 (role agents hardcode "
                    f"model=opus; other models need role_agent_model + smoke gate)."
                )
                continue
            cid = f"{name}__{'harness' if use_harness else 'baseline'}"
            conditions.append(Condition(
                id=cid,
                model_name=name,
                model=cfg["model"],
                use_harness=use_harness,
                base_url=None if is_claude else proxy_url,
                auth_token=None if is_claude else proxy_token,
                small_fast_model=None if is_claude else cfg["small_fast_model"],
                role_agent_model=None,
                label=cid,
            ))
    return conditions, skips


def redact_condition(cond: Condition) -> dict:
    """Condition -> JSON-safe dict with the auth token redacted."""
    d = dataclasses.asdict(cond)
    token = d.pop("auth_token", None)
    d["auth_token_present"] = token is not None
    return d


import argparse
import asyncio
import csv
import json
import os
import time
import traceback
from pathlib import Path

STDERR_TAIL_LINES = 40
# Slim keys that go into the top-level manifest (stderr_tail stays in run_meta).
_MANIFEST_KEYS = (
    "id", "model_name", "model", "use_harness", "base_url",
    "auth_token_present", "status", "wall_seconds", "num_turns",
    "n_tool_calls", "total_cost_usd", "error", "run_meta_path", "final_text_path",
)


def write_manifest(out_dir: Path, rows: list[dict]) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(json.dumps(rows, indent=2, default=str))
    if rows:
        fields = sorted({k for r in rows for k in r})
        with (out_dir / "manifest.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow(r)


async def run_condition(cond: Condition, goal: str, organism: str,
                        out_dir: Path, max_turns: int) -> dict:
    """Run one condition; write final_text.txt, design_result.json, run_meta.json
    (incl. stderr tail on failure); return the slim manifest row."""
    from agenticcre.agent import AgenticCREAgent  # lazy: heavy deps

    cond_dir = Path(out_dir) / cond.id
    cond_dir.mkdir(parents=True, exist_ok=True)
    meta = redact_condition(cond)
    meta["status"] = "ok"
    meta["run_meta_path"] = str(cond_dir / "run_meta.json")
    meta["final_text_path"] = None
    agent = None
    t0 = time.monotonic()
    try:
        agent = AgenticCREAgent(
            organism=organism, model=cond.model, verbose=False,
            log_dir=str(cond_dir), max_turns=max_turns,
            confirm_design_plan=False, clarify_at_start=False,
            use_harness=cond.use_harness, base_url=cond.base_url,
            auth_token=cond.auth_token, small_fast_model=cond.small_fast_model,
            role_agent_model=cond.role_agent_model,
        )
        result = await agent.run_once(goal)
        (cond_dir / "final_text.txt").write_text(agent.final_text or "")
        (cond_dir / "design_result.json").write_text(
            json.dumps(result.to_dict(), indent=2, default=str))
        meta["final_text_path"] = str(cond_dir / "final_text.txt")
        meta["num_turns"] = result.metadata.get("num_turns")
        meta["total_cost_usd"] = result.metadata.get("total_cost_usd")
        meta["n_tool_calls"] = len(result.tool_calls)
    except Exception as exc:  # one bad cell never aborts the matrix
        meta["status"] = "error"
        meta["error"] = f"{type(exc).__name__}: {exc}"
        (cond_dir / "error.txt").write_text(traceback.format_exc())
    finally:
        meta["wall_seconds"] = round(time.monotonic() - t0, 1)
        # Full per-condition record (with stderr tail) -> run_meta.json.
        full = dict(meta)
        if agent is not None and getattr(agent, "_stderr_lines", None):
            full["stderr_tail"] = "".join(agent._stderr_lines[-STDERR_TAIL_LINES:])
        (cond_dir / "run_meta.json").write_text(json.dumps(full, indent=2, default=str))
    # Manifest row = slim subset (no stderr_tail, no token).
    return {k: meta[k] for k in _MANIFEST_KEYS if k in meta}


async def run_all(conditions, goal, organism, out_dir, max_turns):
    rows = []
    for cond in conditions:
        print(f"[run] {cond.id} (model={cond.model}, harness={cond.use_harness})")
        rows.append(await run_condition(cond, goal, organism, out_dir, max_turns))
    write_manifest(Path(out_dir), rows)
    return rows


def main(argv=None):
    p = argparse.ArgumentParser(description="No-harness baseline matrix runner")
    p.add_argument("--task", required=True, help="design prompt, or @path/to/file")
    p.add_argument("--organism", default="zebrafish")
    p.add_argument("--models", default="claude-opus-4-8",
                   help="comma-separated registry keys: " + ",".join(MODEL_REGISTRY))
    p.add_argument("--harness", default="on,off", help="comma list of on|off")
    p.add_argument("--out", required=True)
    p.add_argument("--proxy-url", default=os.environ.get("ANTHROPIC_BASE_URL"))
    p.add_argument("--proxy-token", default=os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    p.add_argument("--max-turns", type=int, default=50)
    p.add_argument("--dry-run", action="store_true",
                   help="build matrix + write a 'planned' manifest; run no agents")
    args = p.parse_args(argv)

    # Capture proxy config from args (defaults to env), THEN scrub proxy keys from
    # the parent env so Claude-native conditions cannot inherit an exported
    # ANTHROPIC_BASE_URL. Non-Claude conditions re-inject via the agent's params.
    proxy_url, proxy_token = args.proxy_url, args.proxy_token
    scrub_proxy_env(os.environ)

    goal = args.task
    if goal.startswith("@"):
        goal = Path(goal[1:]).read_text()
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    harness_modes = [h.strip().lower() == "on"
                     for h in args.harness.split(",") if h.strip()]
    conditions, skips = build_conditions(models, harness_modes, proxy_url, proxy_token)
    for s in skips:
        print(s)

    if args.dry_run:
        rows = []
        for c in conditions:
            r = redact_condition(c)
            r["status"] = "planned"
            rows.append({k: r[k] for k in _MANIFEST_KEYS if k in r})
            print(f"[dry-run] {c.id} model={c.model} harness={c.use_harness} "
                  f"base_url={c.base_url or '-'}")
        write_manifest(Path(args.out), rows)
        return

    asyncio.run(run_all(conditions, goal, args.organism, args.out, args.max_turns))


if __name__ == "__main__":
    main()
