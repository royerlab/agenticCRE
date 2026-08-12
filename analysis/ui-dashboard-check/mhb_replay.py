#!/usr/bin/env python
"""Replay a REAL MHB@16hpf design campaign through the mission-control dashboard.

Stitches two real artifacts into a dashboard frame sequence (no live run):
  * ISM trajectory  — results/directed_evo_celltypes_16hpf/designs/
                      midbrain_hindbrain_boundary_weighted/optimization_history.csv
  * agentic session — .../mhb_16hpf_demo_run/session_.../{metadata.json,tool_calls.jsonl}

Emits an asciinema v2 `.cast`; convert with cast_to_gif.py. The prompt/goal is
pinned at the very top of every frame.
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui_capture as U  # noqa: E402  (_ansi_frame + write_cast + REPLAY_W/H)
from agenticcre.cli.dashboard import RunState  # noqa: E402

GH = "/hpc/projects/data.science/yangjoon.kim/github_repos"
CSV_PATH = f"{GH}/agenticCRE/results/directed_evo_celltypes_16hpf/designs/midbrain_hindbrain_boundary_weighted/optimization_history.csv"
SESS = f"{GH}/agenticCRE-mhb-demo-followup/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed"
OUT = f"{GH}/agenticCRE-ui-redesign/analysis/ui-dashboard-check/outputs"

GOAL = "Design synthetic enhancers for the zebrafish MHB (midbrain-hindbrain boundary) at 16 hpf"
MODEL = "claude-opus-4-6"
REASON = (
    "MHB @ 16 hpf. Biologist discovery: confirm the target cell type, pull marker / DE genes "
    "(pax2a, en2b, fgf8a) and endogenous-anchored candidate regions with provenance. Hand the "
    "top candidates to a same-seed multi-objective ISM sweep, then optimize a 200 bp element by "
    "directed evolution to maximize the specificity objective, and report."
)
TASKS_LABELS = [
    "Biologist discovery (MHB markers + candidates)",
    "Same-seed multi-objective ISM sweep",
    "Directed-evolution optimize (200 bp)",
    "Score + master report",
]


def _tasks(done_upto, running_idx=None):
    out = []
    for i, label in enumerate(TASKS_LABELS):
        if i < done_upto:
            st = "done"
        elif i == running_idx:
            st = "running"
        else:
            st = "pending"
        out.append(dict(label=label, state=st))
    return out


def _risk(name):
    n = name.lower()
    if "optimize" in n or "evo" in n:
        return "high"
    if any(k in n for k in ("de_", "analysis", "scan", "polygraph", "score")):
        return "med"
    return "low"


def load_rounds():
    rows = []
    with open(CSV_PATH) as f:
        for r in csv.DictReader(f):
            rows.append(dict(
                round=int(r["round"]), pos=int(r["position"]), base=r["base"],
                spec=float(r["specificity"]), target=float(r["target_mean"]),
                bg=float(r["background_mean"]), seq=r["sequence"],
            ))
    return rows


def load_discovery_tools():
    tools = []
    seen = []
    try:
        with open(os.path.join(SESS, "tool_calls.jsonl")) as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rec.get("event") != "tool_start":
                    continue
                bare = rec.get("tool_name", "").split("__")[-1]
                if bare in ("record_step", "verification_subagent", "report_subagent", ""):
                    continue  # capture-noise / meta tools
                if not seen or seen[-1] != bare:
                    seen.append(bare)
    except FileNotFoundError:
        pass
    tools = seen[:6] or ["Agent", "atlas_search", "list_available_celltypes", "de_analysis"]
    return tools


def main():
    rounds = load_rounds()
    disc = load_discovery_tools()
    n = len(rounds)
    frames = []

    def add(st):
        frames.append(U._ansi_frame(st, U.REPLAY_W, U.REPLAY_H))

    # ---- Phase A: biologist discovery (reasoning grows, tools tick through) ----
    for i, cur in enumerate(disc):
        tools = [dict(name=t, risk=_risk(t), state="done", detail="", duration=f"{0.4 + 0.3 * j:.1f}s")
                 for j, t in enumerate(disc[:i])]
        tools.append(dict(name=cur, risk=_risk(cur), state="running", detail="", duration="…"))
        reasoning = REASON[: max(60, int(len(REASON) * (i + 1) / len(disc)))]
        add(RunState(goal=GOAL, status=f"biologist discovery · {cur}", reasoning=reasoning,
                     tools=tools, tasks=_tasks(0, running_idx=0), turns=i + 1, model=MODEL))

    done_tools = [dict(name=t, risk=_risk(t), state="done", detail="", duration=f"{0.4 + 0.3 * j:.1f}s")
                  for j, t in enumerate(disc)]

    # ---- Phase B: directed-evolution ISM (real 50-round trajectory) ----
    spec_hist, mutlog, mutated, prev_seq = [], [], set(), None
    for k, r in enumerate(rounds):
        spec_hist.append(r["spec"])
        mutated.add(r["pos"])
        old = prev_seq[r["pos"]] if prev_seq else "N"
        delta = (r["spec"] - rounds[k - 1]["spec"]) if k > 0 else r["spec"]
        mutlog.append(dict(round=r["round"], pos=r["pos"], old=old, new=r["base"], delta=delta))
        prev_seq = r["seq"]
        tools = done_tools + [dict(name="decima_optimize", risk="high", state="running",
                                   detail=f"round {r['round']}/{n} · pos {r['pos']} → {r['base']}", duration="…")]
        add(RunState(
            goal=GOAL, status=f"optimizing · directed evolution · round {r['round']}/{n}",
            reasoning=REASON, tools=tools, tasks=_tasks(2, running_idx=2),
            slurm=dict(job_id="—", partition="gpu:1 · DanioDecima", status="running", elapsed=f"{r['round'] * 2}m"),
            target=r["target"], background=r["bg"], gap=r["spec"], gap_history=list(spec_hist),
            sequence=r["seq"], mutated_positions=set(mutated), current_pos=r["pos"],
            mutation_log=list(mutlog), turns=len(disc) + r["round"], model=MODEL,
        ))

    # ---- Phase C: done ----
    fin = rounds[-1]
    add(RunState(
        goal=GOAL, status=f"converged @ round {fin['round']} · specificity {fin['spec']:.2f}",
        reasoning=REASON,
        tools=done_tools + [dict(name="decima_optimize", risk="high", state="done",
                                 detail=f"{n} rounds · specificity {fin['spec']:.3f}", duration="~2h")],
        tasks=_tasks(4), slurm=dict(job_id="—", partition="gpu:1 · DanioDecima", status="completed", elapsed=f"{n * 2}m"),
        target=fin["target"], background=fin["bg"], gap=fin["spec"], gap_history=list(spec_hist),
        sequence=fin["seq"], mutated_positions=set(mutated), current_pos=None,
        mutation_log=list(mutlog), turns=len(disc) + n, model=MODEL, done=True,
    ))

    os.makedirs(OUT, exist_ok=True)
    U.write_cast(frames, os.path.join(OUT, "mhb_replay.cast"), per_frame=0.8, tail_hold=4.0)
    print(f"[ok] {len(frames)} frames ({len(disc)} discovery + {n} ISM rounds + 1 done); goal pinned.")


if __name__ == "__main__":
    main()
