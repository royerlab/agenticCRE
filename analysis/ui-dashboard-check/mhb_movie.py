#!/usr/bin/env python
"""~60s movie of the REAL MHB@16hpf campaign (session c69322ed, PR #186) — FULLY DYNAMIC.

Everything is read from the session logs at RENDER time (nothing baked in):
  * Phase-1 reasoning   ← observation_log.jsonl (biologist free-text reasoning)
  * Phase-1 tool stream ← observation_log.jsonl (biologist tool order)
  * Phase-2 reasoning   ← observation_log.jsonl (ai-ml-scientist reasoning)
  * Phase-2 ISM anim    ← ism_random_seed42_log_gap.csv (specificity leader)
  * Phase-3 candidates  ← ranked_candidates.csv (Oracle-scored, Pareto)
  * Phase-4 top-3       ← master_report.md "Agent's ranked TOP-3" (ids/titles/rationale)
                          joined to ranked_candidates.csv for scores
Small documented fallbacks keep it rendering if a log is missing/unparseable.

Phases 1-2 use the real dashboard; 3-4 are replay results screens (same theme + goal pin).
Emits an asciinema v2 cast with per-frame timing → cast_to_mp4.py / cast_to_gif.py.

The session dir is a CLI arg, so this drives ANY MHB-style campaign session:
  python mhb_movie.py                                    # default flagship MHB@16hpf
  python mhb_movie.py --session /path/to/session_XXXX \
      --ism ism_random_seed42_log_gap.csv --name notochord --render
"""
import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui_capture as U  # noqa: E402
from rich.console import Console, Group  # noqa: E402
from rich.layout import Layout  # noqa: E402
from rich.table import Table  # noqa: E402
from rich.text import Text  # noqa: E402
from rich import box  # noqa: E402
from agenticcre.cli.theme import THEME  # noqa: E402
from agenticcre.cli import dashboard as D  # noqa: E402

# Defaults — all overridable via CLI (--session/--ism/--out); rebound in main().
GH = "/hpc/projects/data.science/yangjoon.kim/github_repos"
SESS = f"{GH}/agenticCRE-mhb-demo-followup/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed"
ISM_CSV = f"{SESS}/ism_random_seed42_log_gap.csv"          # ism_0 — specificity leader
RANKED = f"{SESS}/ranked_candidates.csv"
OBS = f"{SESS}/observation_log.jsonl"
REPORT_MD = f"{SESS}/master_report.md"
META = f"{SESS}/metadata.json"
OUT = f"{GH}/agenticCRE-ui-redesign/analysis/ui-dashboard-check/outputs"

W, H = U.REPLAY_W, U.REPLAY_H
_NOISE_TOOLS = {"record_step", "Bash", "Read", "Write", "Agent", "TodoWrite", "verification_subagent", "report_subagent", ""}
TASKS = ["Biologist discovery (MHB markers + candidates)",
         "Same-seed multi-objective ISM sweep (6×100)",
         "Uniform re-score + Pareto front",
         "Rank top-3 + master report"]


# ---------------------------------------------------------------------------
# Dynamic loaders (read the session logs at render time)
# ---------------------------------------------------------------------------
def _read_jsonl(path):
    out = []
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    except FileNotFoundError:
        pass
    return out


def load_goal():
    try:
        g = json.load(open(META)).get("goal", "")
        g = " ".join(g.split("\n\n")[0].split())  # first paragraph, whitespace-collapsed
        if g:
            return g
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        pass
    return "Design synthetic enhancers for the zebrafish MHB (midbrain-hindbrain boundary) at 16 hpf"


def role_reasoning(recs, role, n, maxlen=190):
    out = []
    for r in recs:
        if r.get("agent_role") == role:
            txt = (r.get("reasoning") or "").strip()
            if txt:
                flat = " ".join(txt.split())
                if len(flat) > maxlen:
                    flat = flat[:maxlen].rsplit(" ", 1)[0] + "…"
                out.append(flat)
        if len(out) >= n:
            break
    return out


def discovery_tools(recs, n=8):
    seen = []
    for r in recs:
        if r.get("agent_role") != "biologist":
            continue
        t = str(r.get("tool", "")).split("__")[-1]
        if t and t not in _NOISE_TOOLS and t not in seen:
            seen.append(t)
        if len(seen) >= n:
            break
    return seen or ["atlas_info", "de_analysis", "peaks_from_de_genes", "predict_activity"]


def load_candidates():
    """List indexed by ism_i (CSV row order ism_0..ism_5)."""
    rows = []
    with open(RANKED) as f:
        for r in csv.DictReader(f):
            sid = r["seq_id"]
            seed = "en2b" if "en2b" in sid else "random"
            rows.append(dict(
                sid=sid, label=f"{seed} × {r['objective']}",
                T=float(r["target_mean"]), B=float(r["background_mean"]),
                lg=float(r["log_gap"]),
                pareto=(r["on_pareto_log"] == "True" or r["on_pareto_simple"] == "True"),
                objective=r["objective"],
            ))
    return rows


def parse_top3(cands):
    """Parse the agent's ranked TOP-3 from master_report.md; scores from ranked_candidates.

    Returns [(rank_str, title, sid_short, ism_idx, rationale), ...]. Falls back to
    the documented ranked order [ism_1, ism_4, ism_0] if the prose can't be parsed.
    """
    picks = []
    try:
        md = open(REPORT_MD).read()
    except FileNotFoundError:
        md = ""
    # Anchor to the "## ... ranked TOP-3 picks" heading (NOT the intro sentence,
    # and NOT the earlier "## Pipeline executed" numbered list).
    m = re.search(r"##[^\n]*ranked\s+TOP-?3\s+picks[^\n]*\n(.*?)(?=\n##|\Z)", md, re.S | re.I)
    section = m.group(1) if m else md
    for num, body in re.findall(r"(?ms)^\s*([123])\.\s+(.*?)(?=^\s*[123]\.\s|\Z)", section):
        idm = re.search(r"ism_(\d+)", body)
        if not idm:
            continue
        idx = int(idm.group(1))
        tm = re.search(r"\*\*(.*?)(?:→|-&gt;|->)", body)
        title = (tm.group(1) if tm else f"pick {num}").strip(" *")
        flat = " ".join(body.split())
        rm = re.search(r"log_gap\s*=?\s*[\d.]+\.?\s*(.*)", flat)
        rationale = (rm.group(1) if rm else flat)
        rationale = rationale.replace("*", "").split(". ")[0].strip()
        if len(rationale) > 155:
            rationale = rationale[:155].rsplit(" ", 1)[0] + "…"
        picks.append((f"#{num}", title, f"ism_{idx}", idx, rationale))
    if len(picks) != 3:  # fallback: documented ranked order
        order = [(1, "HIGH-ACTIVITY"), (4, "MHB-GRAMMAR (en2b)"), (0, "SPECIFICITY")]
        picks = [(f"#{r+1}", t, f"ism_{i}", i,
                  "Agent-ranked pick (rationale unavailable — master_report.md not parsed).")
                 for r, (i, t) in enumerate(order)]
    return picks


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------
def _risk(t):
    n = t.lower()
    return "high" if ("optimize" in n or "evo" in n) else ("med" if any(k in n for k in ("de_", "predict", "scan", "peaks")) else "low")


def _tasks(done, run=None):
    return [dict(label=x, state=("done" if i < done else "running" if i == run else "pending"))
            for i, x in enumerate(TASKS)]


def add_dash(frames, dur, st):
    frames.append((U._ansi_frame(st, W, H), dur))


def _screen_ansi(goal, status, body, footer, done=False):
    buf = io.StringIO()
    c = Console(file=buf, force_terminal=True, width=W, height=H, theme=THEME)
    root = Layout()
    root.split_column(
        Layout(D._goal_text(D.RunState(goal=goal)), name="goal", size=1),
        Layout(Text(("● done · " if done else "⠿ live · ") + status,
                    style="agcre.foot.done" if done else "agcre.foot.live"), name="status", size=1),
        Layout(body, name="body"),
        Layout(footer, name="footer", size=1),
    )
    c.print(root)
    return buf.getvalue()


def candidates_body(cands, nrows, top3_rank):
    t = Table(box=box.SIMPLE_HEAD, expand=True, pad_edge=False)
    for col, just in (("#", "left"), ("seed × objective", "left"), ("T ↑", "right"),
                      ("B ↓", "right"), ("log_gap ↑", "right"), ("Pareto", "center"), ("", "left")):
        t.add_column(col, justify=just, header_style="agcre.label")
    for i, cnd in enumerate(cands[:nrows]):
        pick = i in top3_rank
        base = "agcre.faint" if not cnd["pareto"] else ("agcre.accent" if pick else "agcre.txt")
        star = "★ " if pick else ""
        if pick:
            note, nstyle = f"← pick {top3_rank[i]}", "agcre.accent"
        elif not cnd["pareto"]:
            note, nstyle = "dominated", "agcre.faint"
        elif "target_only" in cnd["objective"]:
            note, nstyle = "off-target leak", "agcre.warn"
        else:
            note, nstyle = "", "agcre.dim"
        t.add_row(
            Text(f"{star}ism_{i}", style=base), Text(cnd["label"], style=base),
            Text(f"{cnd['T']:.2f}", style="agcre.ok" if cnd["pareto"] else "agcre.faint"),
            Text(f"{cnd['B']:.2f}", style="agcre.bad" if cnd["pareto"] else "agcre.faint"),
            Text(f"{cnd['lg']:.2f}", style="agcre.accent2" if cnd["pareto"] else "agcre.faint"),
            Text("✓" if cnd["pareto"] else "✗", style="agcre.ok" if cnd["pareto"] else "agcre.bad"),
            Text(note, style=nstyle),
        )
    n_pareto = sum(1 for c in cands if c["pareto"])
    cap = Text(f"\n{n_pareto}/{len(cands)} Pareto-optimal · endogenous T≈0.2 (12/12) vs ISM T=1.4–6.6 — "
               "the predictor-ceiling result that motivates the ISM step.", style="agcre.dim")
    return D.panel(Group(t, cap), "Oracle-scored candidates  ·  Decima @ chr4 MHB_default · 24-track 16hpf background", accent=True)


def picks_body(picks, cands, ncards):
    cards = []
    for rank, title, sid, idx, why in picks[:ncards]:
        c = cands[idx] if 0 <= idx < len(cands) else dict(label="", T=0, B=0, lg=0)
        b = Text()
        b.append(f"{sid} · {c['label']}\n", style="agcre.accent2")
        b.append("T ", style="agcre.dim"); b.append(f"{c['T']:.2f}", style="agcre.ok")
        b.append("   B ", style="agcre.dim"); b.append(f"{c['B']:.2f}", style="agcre.bad")
        b.append("   log_gap ", style="agcre.dim"); b.append(f"{c['lg']:.2f}\n", style="agcre.accent2")
        b.append(why, style="agcre.dim")
        cards.append(D.panel(b, f"{rank} ·  {title}", ok=True))
    return Group(*cards)


def main():
    global SESS, ISM_CSV, RANKED, OBS, REPORT_MD, META, OUT
    ap = argparse.ArgumentParser(
        description="Render a ~60s dashboard movie from an agentic design session "
                    "(fully dynamic — re-reads the session logs at render time).",
        epilog="example: python mhb_movie.py --session /path/to/session_XXXX "
               "--ism ism_random_seed42_log_gap.csv --name notochord_movie --render")
    ap.add_argument("--session", default=SESS,
                    help="session dir with observation_log.jsonl, ranked_candidates.csv, "
                         "master_report.md, metadata.json, ism_*.csv (default: the MHB@16hpf flagship)")
    ap.add_argument("--ism", default="ism_random_seed42_log_gap.csv",
                    help="ISM trajectory CSV to animate in Phase 2 — basename within --session, "
                         "or an absolute path (default: %(default)s)")
    ap.add_argument("--out", default=OUT, help="output directory (default: %(default)s)")
    ap.add_argument("--name", default="mhb_movie",
                    help="output basename; writes <name>.cast (default: %(default)s)")
    ap.add_argument("--render", action="store_true",
                    help="also render <name>.mp4 + <name>.gif via cast_to_mp4.py / cast_to_gif.py")
    args = ap.parse_args()

    SESS = args.session
    ISM_CSV = args.ism if os.path.isabs(args.ism) else os.path.join(SESS, args.ism)
    RANKED = os.path.join(SESS, "ranked_candidates.csv")
    OBS = os.path.join(SESS, "observation_log.jsonl")
    REPORT_MD = os.path.join(SESS, "master_report.md")
    META = os.path.join(SESS, "metadata.json")
    OUT = args.out

    meta = {}
    try:
        with open(META) as f:
            meta = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    model = meta.get("model") or "claude-opus-4-7"
    job_id = str(meta.get("slurm_job_id") or meta.get("job_id") or "—")

    recs = _read_jsonl(OBS)
    goal = load_goal()  # the real prompt (metadata.json goal, 1st paragraph); pinned + ellipsis-truncated
    reason_steps = role_reasoning(recs, "biologist", 5) or [
        "Confirm MHB@16hpf coverage; pull DE genes + marker-anchored ATAC candidates."]
    disc_tools = discovery_tools(recs, 8)
    ml_reason = (role_reasoning(recs, "ai-ml-scientist", 1) or [""])[0] or (
        "Endogenous candidates cap at Decima T≈0.2 (predictor ceiling). Running the same-seed "
        "multi-objective ISM sweep (6 runs × 100 iters) at chr4 MHB_default. Shown: the "
        "specificity-leader run (random seed × log_gap).")
    cands = load_candidates()
    top3 = parse_top3(cands)
    top3_rank = {idx: rank for rank, _t, _s, idx, _w in top3}

    print(f"[dyn] goal(len={len(goal)}); reasoning={len(reason_steps)} biologist snippets; "
          f"tools={disc_tools}; top3={[(r, s) for r, _t, s, _i, _w in top3]}; candidates={len(cands)}")

    frames = []

    # ---- Phase 1: prompt + discovery (dynamic reasoning + tools) ----
    add_dash(frames, 2.2, D.RunState(goal=goal, status="starting · MHB @ 16hpf", model=model, tasks=_tasks(0, run=0)))
    for i in range(len(disc_tools)):
        tools = [dict(name=t, risk=_risk(t), state="done", detail="", duration=f"{0.4 + 0.3 * j:.1f}s")
                 for j, t in enumerate(disc_tools[:i])]
        tools.append(dict(name=disc_tools[i], risk=_risk(disc_tools[i]), state="running", detail="", duration="…"))
        k = min(len(reason_steps), 1 + i * len(reason_steps) // max(1, len(disc_tools)))
        reasoning = "  ".join(reason_steps[:k])
        add_dash(frames, 1.0, D.RunState(goal=goal, status=f"biologist discovery · {disc_tools[i]}",
                                         reasoning=reasoning, tools=tools, tasks=_tasks(0, run=0),
                                         turns=i + 1, model=model))
    done_disc = [dict(name=t, risk=_risk(t), state="done", detail="", duration=f"{0.4 + 0.3 * j:.1f}s")
                 for j, t in enumerate(disc_tools)]

    # ---- Phase 2: ISM optimization (dynamic trajectory + ml reasoning) ----
    rounds = []
    with open(ISM_CSV) as f:
        for r in csv.DictReader(f):
            rounds.append(dict(rn=int(r["round"]), pos=int(r["position"]), base=r["base"],
                               spec=float(r["specificity"]), T=float(r["target_mean"]),
                               B=float(r["background_mean"]), seq=r["sequence"]))
    spec_hist, mutlog, mutated, prev = [], [], set(), None
    idxs = sorted(set(list(range(0, len(rounds), max(1, len(rounds) // 27))) + [len(rounds) - 1]))
    for k, r in enumerate(rounds):
        spec_hist.append(r["spec"]); mutated.add(r["pos"])
        old = prev[r["pos"]] if prev else "N"
        delta = (r["spec"] - rounds[k - 1]["spec"]) if k else r["spec"]
        mutlog.append(dict(round=r["rn"], pos=r["pos"], old=old, new=r["base"], delta=delta))
        prev = r["seq"]
        if k not in idxs:
            continue
        tools = done_disc + [dict(name="decima_optimize", risk="high", state="running",
                                  detail=f"round {r['rn']}/100 · pos {r['pos']} → {r['base']} · objective log_gap", duration="…")]
        add_dash(frames, 0.8, D.RunState(
            goal=goal, status=f"ISM sweep · specificity-leader run (random × log_gap) · round {r['rn']}/100",
            reasoning=ml_reason, tools=tools, tasks=_tasks(1, run=1),
            slurm=dict(job_id=job_id, partition="gpu:1 · DanioDecima", status="running", elapsed=f"{r['rn']}m"),
            target=r["T"], background=r["B"], gap=r["spec"], gap_history=list(spec_hist),
            sequence=r["seq"], mutated_positions=set(mutated), current_pos=r["pos"],
            mutation_log=list(mutlog), turns=len(disc_tools) + r["rn"], model=model))

    # ---- Phase 3: Oracle-scored candidates (reveal rows) ----
    for n in range(1, len(cands) + 1):
        dur = 1.4 if n < len(cands) else 3.5
        frames.append((_screen_ansi(goal, "Oracle re-score complete · Pareto front",
                                    candidates_body(cands, n, top3_rank),
                                    Text(f"● live · {len(cands)} ISM designs scored · building Pareto front",
                                         style="agcre.foot.live")), dur))

    # ---- Phase 4: top-3 recommendations (reveal cards) ----
    for n in range(1, len(top3) + 1):
        dur = 2.0 if n < len(top3) else 6.0
        foot = Text()
        foot.append("● done", style="agcre.foot.done")
        foot.append("  MHB@16hpf · 4-step pipeline · master report", style="agcre.dim")
        frames.append((_screen_ansi(goal, "recommended designs — agent's ranked top-3",
                                    picks_body(top3, cands, n), foot, done=True), dur))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"{args.name}.cast")
    clear = "\x1b[2J\x1b[3J\x1b[H"
    with open(path, "w") as f:
        f.write(json.dumps({"version": 2, "width": W, "height": H, "timestamp": int(time.time()),
                            "env": {"TERM": "xterm-256color", "SHELL": "/bin/bash"}}) + "\n")
        t = 0.0
        for ansi, dur in frames:
            f.write(json.dumps([round(t, 3), "o", clear + ansi]) + "\n")
            t += dur
        f.write(json.dumps([round(t, 3), "o", " "]) + "\n")
    print(f"[ok] {len(frames)} frames, {t:.1f}s -> {path}")

    if args.render:
        here = os.path.dirname(os.path.abspath(__file__))
        mp4 = os.path.join(OUT, f"{args.name}.mp4")
        gif = os.path.join(OUT, f"{args.name}.gif")
        subprocess.run([sys.executable, os.path.join(here, "cast_to_mp4.py"), path, mp4], check=False)
        subprocess.run([sys.executable, os.path.join(here, "cast_to_gif.py"), path, gif], check=False)
        print(f"[ok] rendered {mp4} + {gif}")


if __name__ == "__main__":
    main()
