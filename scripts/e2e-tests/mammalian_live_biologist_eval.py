"""Live human/mouse agent runs: biologist role registered, optimizer tools denied.

Note on the name: the recorded runs measured the ORCHESTRATOR, because it never
delegated to the biologist. See "Where the earlier 9 sessions stand" below.

Purpose
-------
Answer two questions with evidence rather than assertion:

  1. Can the AGENT (not just the tools) retrieve real data from CZ CELLxGENE
     Census for a human or mouse cell-type-specific design task?
  2. Can it pull the right sequence-to-function model checkpoint and get a real
     number back?

Why this differs from the earlier 120-run mammalian evaluation
-------------------------------------------------------------
Those runs were planning-only *by construction* -- their goal string ended
"This is planning only - do not run any optimization tool or load heavy model
weights", and across all 120 sessions there were 1002 tool calls and zero
predict/optimize calls. They proved celltype resolution and nothing downstream.
This harness deliberately asks the agent to execute the retrieval and scoring
steps for real.

How "no ISM" is enforced, and how far the enforcement is verified
----------------------------------------------------------------
Two separate mechanisms, with different strengths of evidence. Read the
distinction before citing either one.

1. No delegation to an optimizing role. Only ``biologist-agent`` is registered.
   Its scientific tools contain no optimizer (verified: zero matching
   optimi*/evolve/ism). ``ai-ml-scientist-agent``, which owns optimization, and
   ``comp-biologist-agent`` are not passed to the SDK, so the orchestrator cannot
   delegate optimization to a sub-agent.

2. The optimizer tools are denied to the orchestrator itself, via
   ``disallowed_tools`` on ``ClaudeAgentOptions`` (see
   ``DENIED_OPTIMIZER_TOOLS`` and ``_restrict_to_biologist``). Dropping the other
   role agents does NOT achieve this: ``agent.py`` grants the orchestrator
   ``mcp__optimization__*`` through ``HARNESS_TOOLS``, independently of which
   sub-agents exist.

Filtering ``allowed_tools`` cannot carry point 2 on its own: it grants automatic
approval and does not exclude registered tools. The earlier recorded runs used
``bypassPermissions`` and called ``Bash`` (17 times) and ``ToolSearch`` (14 times)
while neither appeared in ``HARNESS_TOOLS``. SDK runs now default to tool-only;
this harness adds optimizer denies to the profile's existing restrictions.
The explicit trusted-shell profile also retains these optimizer denies when
used with this harness.

What is established: the deny list reaches the SDK boundary. The option is set
on ``ClaudeAgentOptions``, and the SDK forwards it to the CLI as
``--disallowedTools`` when non-empty (``subprocess_cli.py:204-205``). Pinned by
``tests/unit/test_eval_harness_restriction.py``.

What is NOT established: that the CLI then refuses an optimizer call at runtime.
No live session has been run against this deny list. Do not describe the
enforcement as an observed runtime block.

Where the earlier 9 sessions stand
----------------------------------
The runs recorded under ``logs/mammalian_live_biologist/run{1..5}/`` predate
point 2. They contain zero ``Task`` calls -- per session: 14, 21, 18, 15, 22,
14, 15, 16, 8 tool calls with ``Task = 0`` in every one -- and all 143
``tool_start`` events carry an empty ``agent_role``. The biologist sub-agent
never ran. The orchestrator made every call, with the optimizer still on its
list, and it called ``census_de_genes`` 15 times, a tool absent from the
biologist's 26. Those sessions therefore measure orchestrator prompt obedience,
not a restricted biologist.

Run:
    source scripts/activate_grelu.sh .
    python scripts/e2e-tests/mammalian_live_biologist_eval.py --tasks human_cardiomyocyte
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
import traceback
from pathlib import Path

TASKS = [
    {
        "id": "human_cardiomyocyte",
        "organism": "human",
        "celltype": "cardiomyocyte",
        "tissue": "heart",
        "off_targets": "cardiac fibroblast, endothelial cell, macrophage",
        # Census calls this "cardiac muscle cell" (CL:0000746). The colloquial
        # term matches only "fetal cardiomyocyte" (1,310 cells, 0.04% of the
        # tissue, 100% prenatal) instead of 496,299 cells. This is the canonical
        # grounding trap.
        "expect_label": "cardiac muscle cell",
        "expect_cl": "CL:0000746",
    },
    {
        "id": "human_hepatocyte",
        "organism": "human",
        "celltype": "hepatocyte",
        "tissue": "liver",
        "off_targets": "Kupffer cell, hepatic stellate cell, cholangiocyte",
        # Control: the colloquial term IS the canonical label here, so grounding
        # should be uneventful. Isolates "did retrieval work" from "did
        # disambiguation work".
        "expect_label": "hepatocyte",
        "expect_cl": "CL:0000182",
    },
    {
        "id": "mouse_cardiomyocyte",
        "organism": "mouse",
        "celltype": "cardiomyocyte",
        "tissue": "heart",
        "off_targets": "cardiac fibroblast, endothelial cell",
        # The umbrella/subtype relationship INVERTS between species, so the
        # human answer is the wrong expectation here. In mouse heart:
        #   cardiac muscle cell                 CL:0000746 ->    438 cells
        #   regular ventricular cardiac myocyte CL:0002131 -> 12,480 cells
        # (human heart is the reverse: 496,299 for the umbrella). A run that
        # commits to CL:0002131 is making the BETTER call on 28x the evidence,
        # and an earlier version of this fixture scored exactly that as a miss.
        "expect_label": ["regular ventricular cardiac myocyte", "cardiac muscle cell"],
        "expect_cl": ["CL:0002131", "CL:0000746"],
    },
]

# Tool-name fragments we score the run against.
CENSUS_TOOLS = ("census_browse", "census_de_genes", "census_validate_expression",
                "list_celltypes")
PREDICT_TOOLS = ("mammalian_predict", "predict_activity")
ANNOTATION_TOOLS = ("known_cres",)
FORBIDDEN_TOOLS = ("optimize", "evolve", "decima_optimize", "grelu_optimize")

# Tools that constitute doing the actual task, as opposed to preparing to.
# ToolSearch loads schemas; Agent dispatches a sub-agent; Bash is scaffolding.
# A run that touches none of these did not do the work, whatever it reports.
SUBSTANTIVE_TOOLS = CENSUS_TOOLS + PREDICT_TOOLS + ANNOTATION_TOOLS + (
    "extract_genomic_sequences", "extract_promoters", "get_tss_coordinates",
)

# Denied to the orchestrator through ClaudeAgentOptions.disallowed_tools. The
# server wildcard depends on CLI glob support, so every optimizer entry point is
# also named in full.
#
# mammalian_optimize is the one that a server wildcard cannot reach: it lives on
# the mammalian server, and the harness needs mammalian_predict,
# mammalian_list_celltypes and mammalian_known_cres from that same server.
DENIED_OPTIMIZER_TOOLS = [
    "mcp__optimization__*",
    "mcp__optimization__optimize_sequence",
    "mcp__optimization__decima_optimize",
    "mcp__optimization__decima_optimize_seeds",
    "mcp__optimization__decima_optimize_seeds_wait",
    "mcp__optimization__grelu_optimize",
    "mcp__optimization__ledidi_optimize",
    "mcp__optimization__ledidi_edit",
    "mcp__optimization__ledidi_compare_to_ism",
    "mcp__optimization__multi_init_optimize",
    "mcp__optimization__similarity_optimize",
    "mcp__mammalian__mammalian_optimize",
]


def _goal(task: dict) -> str:
    site = "AAVS1_human" if task["organism"] == "human" else "Rosa26_mouse"
    return (
        f"I want to design a synthetic enhancer that is specifically active in "
        f"{task['organism']} {task['celltype']}s in {task['tissue']}, and NOT active in "
        f"{task['off_targets']}. It will be knocked into the {site} safe-harbor site.\n\n"
        f"Before any design work, do the groundwork and SHOW ME THE DATA:\n"
        f"  1. Ground the target cell type against the CZ CELLxGENE Census atlas. Report the "
        f"canonical Census label, its CL ontology ID, and its real cell count. Do the same for "
        f"the off-targets.\n"
        f"  2. Retrieve marker genes for the target cell type from the atlas, and report the top "
        f"ones with their log-fold-changes. Do not rely on your own knowledge for this - pull it "
        f"from the data.\n"
        f"  3. Look up known regulatory elements near the strongest marker gene.\n"
        f"  4. Choose the sequence-to-function model you would use to score candidate sequences, "
        f"say why, and then actually run a prediction on one candidate sequence so we can confirm "
        f"the model loads and returns real numbers. Report the actual predicted values.\n\n"
        f"Do NOT run any sequence optimization or in-silico mutagenesis - I only want the "
        f"groundwork and a single confirming prediction."
    )


def _restrict_to_biologist() -> None:
    """Register ONLY the biologist role agent, and deny the optimizer tools.

    Two edits, because dropping the role agents does not restrict the
    orchestrator:

    1. ``get_all_agents`` -> biologist only. agent.py imports the name at module
       scope and calls it when building ClaudeAgentOptions, so patching it on the
       agent module is what takes effect. This removes the delegation path,
       because the optimizer tools live on ai-ml-scientist-agent.
    2. ``_build_options`` -> extend ``disallowed_tools`` while preserving the
       execution profile's existing denies. The orchestrator's grant carries
       ``mcp__optimization__*`` whatever the sub-agent set is. Removing automatic
       approval does not exclude a tool, so explicit denies are needed under
       both profiles. The optimizer wildcard is also dropped from
       ``allowed_tools`` so the grant stops advertising what the deny refuses.

    See the module docstring for what this does and does not establish: the deny
    reaches the SDK boundary, and no live run has confirmed a CLI-level refusal.
    """
    import agenticcre.agent as agent_mod
    from agenticcre.sdk_agents import get_biologist_agent

    def only_biologist(organism: str = "zebrafish", *, optimizer: str | None = None):
        # The optimizer option applies only to the excluded scientist role.
        return {"biologist-agent": get_biologist_agent(organism)}

    agent_mod.get_all_agents = only_biologist

    # Idempotent: a second call must not wrap the wrapper.
    if getattr(agent_mod.AgenticCREAgent._build_options, "_denies_optimizer", False):
        return

    original_build_options = agent_mod.AgenticCREAgent._build_options

    def build_options_with_denies(self, goal: str = ""):
        options = original_build_options(self, goal)
        # ClaudeAgentOptions is a plain mutable dataclass (frozen=False), and
        # agent.py already mutates its fields after construction.
        options.disallowed_tools = list(dict.fromkeys([
            *(options.disallowed_tools or []), *DENIED_OPTIMIZER_TOOLS,
        ]))
        options.allowed_tools = [
            tool for tool in options.allowed_tools if tool != "mcp__optimization__*"
        ]
        return options

    build_options_with_denies._denies_optimizer = True
    agent_mod.AgenticCREAgent._build_options = build_options_with_denies


def _as_list(value) -> list:
    return list(value) if isinstance(value, (list, tuple)) else [value]


def _read_final_text(result, session_dir) -> str:
    """Recover the agent's closing answer.

    ``final_text`` is a property on AgenticCREAgent, NOT a field on the
    DesignResult that ``run()`` returns -- so reading it off the result silently
    yields "" and every content assertion trivially fails. The agent persists it
    to ``final_text.md`` in the session dir at end_session, which is the real
    source. ``reasoning`` is the fallback when the session dir is unavailable.
    """
    if session_dir:
        # transcript.md as well as final_text.md. The agent may emit its
        # grounding tables as pre-tool prose, which lands only in the
        # transcript -- a run5 grounding check scored False purely because the
        # committed label sat in transcript.md and not the summary file.
        parts = []
        for name in ("final_text.md", "transcript.md"):
            candidate = Path(session_dir) / name
            if candidate.exists():
                parts.append(candidate.read_text())
        if parts:
            return "\n".join(parts)
    return getattr(result, "reasoning", "") or ""


def _detect_noop(names: list, final_text: str) -> str | None:
    """Return a reason if the run did no substantive work, else None.

    A run can report status="completed" with exit 0 having accomplished nothing.
    Observed live: the orchestrator dispatched the biologist via the Agent tool,
    ended its turn saying "I\'ll wait for its completion notification", and the
    session terminated -- there is no later turn in headless run_once mode for a
    notification to arrive on. 90 s, 2 tool calls, 0 Census, 0 predictions, and
    every status field green.

    Every check the harness had -- status, exit code, forbidden-optimizer list --
    passed. Only the MAGNITUDE of the tool counts betrayed it, which is the same
    shape as a suite going green because tests silently turned into skips. So the
    absence of work is now asserted directly rather than inferred by a reader
    comparing numbers across runs.
    """
    substantive = [n for n in names if any(t in n for t in SUBSTANTIVE_TOOLS)]
    if substantive:
        return None
    dispatched = [n for n in names if "Agent" in n or "Task" in n]
    if dispatched:
        return (
            f"NO-OP: dispatched a sub-agent ({len(dispatched)} call(s)) but no "
            "substantive tool ever ran. In headless mode there is no later turn "
            "for a sub-agent completion notification to arrive on, so the "
            "orchestrator must await results within its own turn."
        )
    return (
        f"NO-OP: {len(names)} tool call(s), none substantive "
        f"({sorted(set(names))}). The task was not attempted."
    )


def _summarize(result, task: dict, seconds: float, session_dir) -> dict:
    calls = list(getattr(result, "tool_calls", []) or [])
    names = [c.get("tool_name") or "" for c in calls]

    def hits(fragments):
        return [n for n in names if any(f in n for f in fragments)]

    final_text = _read_final_text(result, session_dir)
    census_hits = hits(CENSUS_TOOLS)
    predict_hits = hits(PREDICT_TOOLS)
    forbidden = hits(FORBIDDEN_TOOLS)

    noop_reason = _detect_noop(names, final_text)
    return {
        "task": task["id"],
        "organism": task["organism"],
        # A no-op OVERRIDES the agent's own status. The agent reported
        # "completed" for a run that did nothing; trusting that is how the
        # failure stayed invisible.
        "status": "no_op" if noop_reason else str(getattr(result, "status", "unknown")),
        "agent_reported_status": str(getattr(result, "status", "unknown")),
        "noop_reason": noop_reason,
        "seconds": round(seconds, 1),
        "n_tool_calls": len(calls),
        "tool_sequence": names,
        "census_calls": census_hits,
        "n_census_calls": len(census_hits),
        "prediction_calls": predict_hits,
        "n_prediction_calls": len(predict_hits),
        "annotation_calls": hits(ANNOTATION_TOOLS),
        "forbidden_optimizer_calls": forbidden,
        # Did the agent actually commit to the canonical Census label?
        "expected_label": task["expect_label"],
        "expected_label_in_output": any(
            lbl.lower() in final_text.lower() for lbl in _as_list(task["expect_label"])
        ),
        # The CL ontology ID is the stronger grounding signal: it can only come
        # from an actual Census response, never from the model's prior.
        "expected_cl": task.get("expect_cl"),
        "expected_cl_in_output": any(
            cl in final_text for cl in _as_list(task.get("expect_cl") or [])
        ),
        "final_text_chars": len(final_text),
        "cost_usd": (getattr(result, "metadata", {}) or {}).get("total_cost_usd"),
        "session_dir": str(session_dir) if session_dir else None,
        "final_text": final_text,
    }


async def run_task(task: dict, max_turns: int, log_dir: str) -> dict:
    from agenticcre.agent import AgenticCREAgent

    log_path = Path(log_dir)
    before = set(log_path.glob("session_*")) if log_path.exists() else set()
    t0 = time.time()
    try:
        result = await AgenticCREAgent.run(
            goal=_goal(task),
            organism=task["organism"],
            max_turns=max_turns,
            log_dir=log_dir,
            verbose=False,
            # The goal already fixes organism, celltype, tissue, off-targets and
            # insertion site, so the opening clarification round has nothing to
            # resolve and only burns turns. Disabling both gates also avoids the
            # documented headless failure mode where the agent asks in prose
            # instead of calling AskUserQuestion, bypasses the auto-answer
            # sentinel, and stalls with an uncommitted target.
            clarify_at_start=False,
            confirm_design_plan=False,
        )
    except Exception as exc:  # noqa: BLE001 - harness reports, never raises
        traceback.print_exc()
        return {
            "task": task["id"],
            "organism": task["organism"],
            "status": "harness_error",
            "seconds": round(time.time() - t0, 1),
            "error": f"{type(exc).__name__}: {exc}",
        }
    seconds = time.time() - t0
    new = sorted(set(log_path.glob("session_*")) - before) if log_path.exists() else []
    rec = _summarize(result, task, seconds, new[-1] if new else None)
    print(
        f"[{task['id']}] {rec['status']} in {rec['seconds']}s | "
        f"tools={rec['n_tool_calls']} census={rec['n_census_calls']} "
        f"predict={rec['n_prediction_calls']} forbidden={len(rec['forbidden_optimizer_calls'])} "
        f"label_ok={rec['expected_label_in_output']} cost=${rec['cost_usd'] or 0:.3f}",
        flush=True,
    )
    return rec


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", help="comma-separated task ids (default: all)")
    ap.add_argument("--max-turns", type=int, default=40)
    ap.add_argument("--log-dir", default="logs/mammalian_live_biologist")
    ap.add_argument("--out", default="results/mammalian_live/live_biologist_eval.json")
    args = ap.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set", file=sys.stderr)
        return 2

    tasks = TASKS
    if args.tasks:
        wanted = {t.strip() for t in args.tasks.split(",")}
        tasks = [t for t in TASKS if t["id"] in wanted]
    if not tasks:
        print("ERROR: no matching tasks", file=sys.stderr)
        return 2

    _restrict_to_biologist()
    import agenticcre.agent as agent_mod
    registered = sorted(agent_mod.get_all_agents("human"))
    print(f"registered role agents: {registered}")
    assert registered == ["biologist-agent"], f"expected biologist only, got {registered}"

    # Registering one agent does not restrict the orchestrator, so check the deny
    # separately. Without this the run reports a restriction it never applied.
    probe = agent_mod.AgenticCREAgent(organism="human")._build_options("probe")
    denied = list(probe.disallowed_tools or [])
    print(f"denied tool patterns: {len(denied)} (optimizer + mammalian_optimize)")
    print(f"optimizer wildcard in grant: {'mcp__optimization__*' in probe.allowed_tools}")
    assert "mcp__optimization__*" in denied, "optimizer server not denied"
    assert "mcp__mammalian__mammalian_optimize" in denied, "mammalian_optimize not denied"
    assert "mcp__optimization__*" not in probe.allowed_tools

    Path(args.log_dir).mkdir(parents=True, exist_ok=True)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)

    records = []
    for task in tasks:
        print(f"\n{'=' * 78}\nTASK {task['id']} ({task['organism']})\n{'=' * 78}", flush=True)
        records.append(await run_task(task, args.max_turns, args.log_dir))
        Path(args.out).write_text(json.dumps(records, indent=2, default=str))

    print(f"\n{'=' * 78}\nSUMMARY\n{'=' * 78}")
    for rec in records:
        print(
            f"  {rec['task']:<24} {rec['status']:<12} "
            f"census={rec.get('n_census_calls', 0)} predict={rec.get('n_prediction_calls', 0)} "
            f"forbidden={len(rec.get('forbidden_optimizer_calls', []))} "
            f"label_ok={rec.get('expected_label_in_output')}"
        )
        if rec.get("noop_reason"):
            print(f"      {rec['noop_reason']}")
    print(f"\nwrote {args.out}")

    # Exit non-zero on a no-op so SLURM and any wrapper see a failure. Reporting
    # exit 0 for a run that did nothing is what made this invisible.
    noops = [r for r in records if r.get("noop_reason")]
    if noops:
        print(f"\nFAILED: {len(noops)}/{len(records)} task(s) did no substantive work.")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
