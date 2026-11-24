#!/usr/bin/env python
"""~60 s replay movie of the notochord@16hpf V2 campaign (SLURM 34667012), plus poster stills.

Same dashboard and four phases as mhb_movie.py. It differs in three places, because the
V2 session data differ from the MHB session:

  * Phase 1 shows the real outcome of each biologist tool call. In this run 6 of the 9
    discovery tools failed or returned an error payload. The dashboard has no "failed"
    state, so a failed tool shows as a pending row with a "failed" detail. It never shows
    a green tick it did not earn.
  * Phase 2 animates the optimizer trajectory exactly as the agent saw it. Those scores
    used a 30 bp minP->ATG leader that the built plasmids lack. The status line says so.
  * Phases 3 and 4 read the corrected rescore (6 bp leader, the built plasmid) from
    designs_rescored_piglet14a_corrected_spacer.csv. They never read the session's
    ranked_candidates.csv, which holds the superseded numbers.

Usage (gReLu env, from the repo root):
  source ./scripts/activate_grelu.sh
  python analysis/ui-dashboard-check/notochord_movie.py --render --stills
"""
import argparse
import csv
import io
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mhb_movie as M  # noqa: E402  (reuses its dashboard helpers; its main() is guarded)
from rich import box  # noqa: E402
from rich.console import Group  # noqa: E402
from rich.table import Table  # noqa: E402
from rich.text import Text  # noqa: E402

D, W, H = M.D, M.W, M.H
RUN = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf/piglet14a_minP_mNG_job_34667012"
SESS = f"{RUN}/session_20260703_105455_2e82a7ed"
ISM_CSV = f"{RUN}/ism_csv/random_seed_42_ism.csv"
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
CORRECTED = os.path.join(REPO, "analysis/manuscript-figs/data/designs_rescored_piglet14a_corrected_spacer.csv")
OUT = os.path.join(HERE, "outputs", "notochord")
JOB_ID = "34667012"
N_BACKGROUND = 24

M.TASKS = ["Biologist discovery (notochord markers + candidates)",
           "ISM optimization (random + warm-start seeds × 100 rounds)",
           "Comp-biologist re-score + 50% off-target audit",
           "Rank top-5 + master report"]

# The agent's own ranking, from master_report.md "Ranked top-5" (rank 1-3). Numbers are NOT taken
# from there: they come from the corrected CSV.
AGENT_TOP3 = [
    ("ISM_random_seed_42", "random start · injected arm"),
    ("ISM_NOTO16_C02_noto_v2", "warm-start from endogenous noto"),
    ("ISM_NOTO16_C03_foxa2", "warm-start from endogenous foxa2"),
]
NOISE = M._NOISE_TOOLS | {"ToolSearch"}


def biologist_tool_rows(recs, n=9):
    """One row per distinct biologist MCP tool, with the outcome the log records."""
    rows, seen = [], set()
    for r in recs:
        if r.get("agent_role") != "biologist":
            continue
        name = str(r.get("tool", "")).split("__")[-1]
        if not name or name in NOISE or name.startswith("Task") or name in seen:
            continue
        seen.add(name)
        summ = str(r.get("result_summary") or "")
        try:
            top = json.loads(summ)
        except json.JSONDecodeError:
            top = {}
        if not r.get("success"):
            outcome = "failed"
        elif isinstance(top, dict) and (top.get("error") or top.get("available") is False):
            outcome = "unavailable"  # top-level keys only: atlas_info nests "available": false per local file
        else:
            outcome = "ok"
        rows.append(dict(name=name, outcome=outcome, dur=float(r.get("duration_s") or 0.0)))
        if len(rows) >= n:
            break
    return rows


TOOL_ROWS = 7  # rows the dashboard's Tool calls panel shows at 140x42; extra rows are cut off


def tool_dict(row, state):
    """One dashboard row. A failed tool gets a pending icon and its outcome on the same line
    (a separate detail line would use a second panel row)."""
    ok = row["outcome"] == "ok"
    st = state if (ok or state == "running") else "pending"
    dur = "…" if state == "running" else (f"{row['dur']:.1f}s" if ok else f"{row['dur']:.1f}s  ✗ {row['outcome']}")
    return dict(name=row["name"], risk=M._risk(row["name"]), state=st, detail="", duration=dur)


def load_corrected():
    rows = {}
    with open(CORRECTED) as f:
        for r in csv.DictReader(f):
            rows[r["name"]] = dict(
                name=r["name"], T=float(r["T"]), B=float(r["B"]), lg=float(r["log_gap_eps0p1"]),
                n_off=int(r["n_offtargets_above_half"]), passes=(r["passes_50pct_rule"] == "True"))
    dup = rows.pop("ISM_random_seed_777", None)  # byte-identical to seed_42
    if dup is not None:
        assert abs(dup["T"] - rows["ISM_random_seed_42"]["T"]) < 1e-9, "seed_777 is no longer a duplicate"
    return rows


def short(name):
    return name.replace("ISM_NOTO16_", "").replace("ISM_", "")


def candidates_body(rows, injected):
    order = sorted(rows.values(), key=lambda r: -r["lg"])
    t = Table(box=box.SIMPLE_HEAD, expand=True, pad_edge=False)
    for col, just in (("#", "left"), ("design", "left"), ("T ↑", "right"), ("B ↓", "right"),
                      ("log_gap (ε=0.1) ↑", "right"), (f"off-targets >50% of T (of {N_BACKGROUND})", "right"),
                      ("50% rule", "center"), ("", "left")):
        t.add_column(col, justify=just, header_style="agcre.label")
    for i, r in enumerate(order):
        base = "agcre.txt" if r["passes"] else "agcre.faint"
        note = "← injected arm" if r["name"] == injected else ("" if r["passes"] else "excluded")
        t.add_row(Text(f"{i + 1}", style=base), Text(short(r["name"]), style=base),
                  Text(f"{r['T']:.2f}", style="agcre.ok"), Text(f"{r['B']:.2f}", style="agcre.bad"),
                  Text(f"{r['lg']:.2f}", style="agcre.accent2"),
                  Text(f"{r['n_off']}", style="agcre.ok" if r["n_off"] == 0 else "agcre.warn"),
                  Text("✓" if r["passes"] else "✗", style="agcre.ok" if r["passes"] else "agcre.bad"),
                  Text(note, style="agcre.accent" if note.startswith("←") else "agcre.faint"))
    cap = Text(f"\n{len(order)} distinct designs (seed 777 is byte-identical to seed 42 and shown once). "
               "Scores re-measured on the built plasmid: 6 bp minP→ATG leader.", style="agcre.dim")
    return D.panel(Group(t, cap),
                   "Built-plasmid rescore  ·  DanioDecima Zebrahub rep0 · pIGLET14a · notochord@16hpf vs "
                   f"{N_BACKGROUND} background tasks", accent=True)


def picks_body(rows, ncards, show_note):
    cards = []
    for k, (name, how) in enumerate(AGENT_TOP3[:ncards]):
        r = rows[name]
        b = Text()
        b.append(f"{short(name)} · {how}\n", style="agcre.accent2")
        b.append("T ", style="agcre.dim"); b.append(f"{r['T']:.2f}", style="agcre.ok")
        b.append("   B ", style="agcre.dim"); b.append(f"{r['B']:.2f}", style="agcre.bad")
        b.append("   log_gap (ε=0.1) ", style="agcre.dim"); b.append(f"{r['lg']:.2f}\n", style="agcre.accent2")
        b.append(f"off-targets above 50% of target: {r['n_off']} of {N_BACKGROUND}", style="agcre.dim")
        cards.append(D.panel(b, f"#{k + 1} ·  agent's rank", ok=True))
    if show_note:
        best = max(rows.values(), key=lambda r: r["lg"])
        cards.append(Text(f"\nOn the built-plasmid rescore, {short(best['name'])} has the highest T and "
                          "log_gap of the five. Scores: DanioDecima Zebrahub rep0, pIGLET14a.",
                          style="agcre.dim"))
    return Group(*cards)


def main():
    global SESS, ISM_CSV, CORRECTED, OUT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session", default=SESS)
    ap.add_argument("--ism", default=ISM_CSV, help="ISM trajectory CSV for the injected design")
    ap.add_argument("--corrected", default=CORRECTED)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--name", default="notochord_movie")
    ap.add_argument("--render", action="store_true", help="also write .mp4 and .gif")
    ap.add_argument("--stills", action="store_true", help="also write high-resolution PNG stills")
    ap.add_argument("--still-font", type=int, default=48, help="font size for stills (16 = 1400 px wide)")
    args = ap.parse_args()
    SESS, ISM_CSV, CORRECTED, OUT = args.session, args.ism, args.corrected, args.out

    recs = M._read_jsonl(os.path.join(SESS, "observation_log.jsonl"))
    meta = json.load(open(os.path.join(SESS, "metadata.json")))
    goal = " ".join(meta["goal"].split("\n\n")[0].split())
    model = meta.get("model", "claude-opus-4-7")
    reason = M.role_reasoning(recs, "biologist", 5)
    ml_reason = (M.role_reasoning(recs, "ai-ml-scientist", 1) or [""])[0]
    tools = biologist_tool_rows(recs)
    rows = load_corrected()

    # ---- pilot read-out: print what the movie will show, so a reader can check it row by row ----
    print("[pilot] biologist tools:", [(t["name"], t["outcome"]) for t in tools])
    print("[pilot] corrected rows:")
    for r in sorted(rows.values(), key=lambda r: -r["lg"]):
        print(f"   {r['name']:26s} T={r['T']:.3f} B={r['B']:.3f} lg={r['lg']:.3f} off>50%={r['n_off']} pass={r['passes']}")
    assert reason and ml_reason and tools, "a session log came back empty"

    frames, marks = [], {}

    def add(st, dur, mark=None):
        frames.append((M.U._ansi_frame(st, W, H), dur))
        if mark:
            marks[mark] = frames[-1][0]

    # ---- Phase 1: prompt + biologist discovery ----
    add(D.RunState(goal=goal, status="starting · notochord @ 16hpf", model=model, tasks=M._tasks(0, run=0)), 2.2)
    for i in range(len(tools)):
        shown = ([tool_dict(t, "done") for t in tools[:i]] + [tool_dict(tools[i], "running")])[-TOOL_ROWS:]
        k = min(len(reason), 1 + i * len(reason) // max(1, len(tools)))
        # the poster still is the frame where the panel holds its 7 rows from the first call on
        add(D.RunState(goal=goal, status=f"biologist discovery · {tools[i]['name']}",
                       reasoning="  ".join(reason[:k]), tools=shown, tasks=M._tasks(0, run=0),
                       turns=i + 1, model=model), 1.0, "p1_discovery" if i == TOOL_ROWS - 1 else None)
    all_tools = [tool_dict(t, "done") for t in tools]
    ok_tools = [tool_dict(t, "done") for t in tools if t["outcome"] == "ok"]
    add(D.RunState(goal=goal, status="biologist discovery · complete", reasoning="  ".join(reason),
                   tools=all_tools[-TOOL_ROWS:], tasks=M._tasks(0, run=0), turns=len(tools), model=model), 1.5)

    # ---- Phase 2: ISM trajectory of the injected design, as the optimizer scored it ----
    rounds = []
    with open(ISM_CSV) as f:
        for r in csv.DictReader(f):
            rounds.append(dict(rn=int(r["round"]), pos=int(r["position"]), base=r["base"],
                               spec=float(r["specificity"]), T=float(r["target_mean"]),
                               B=float(r["background_mean"]), seq=r["sequence"]))
    spec_hist, mutlog, mutated, prev = [], [], set(), None
    idxs = sorted(set(list(range(0, len(rounds), max(1, len(rounds) // 27))) + [len(rounds) - 1]))
    want = {len(rounds) // 4: "p2_ism_r025", len(rounds) // 2: "p2_ism_r050", len(rounds) - 1: "p2_ism_r100"}
    for k, r in enumerate(rounds):
        spec_hist.append(r["spec"]); mutated.add(r["pos"])
        old = prev[r["pos"]] if prev else "N"
        mutlog.append(dict(round=r["rn"], pos=r["pos"], old=old, new=r["base"],
                           delta=(r["spec"] - rounds[k - 1]["spec"]) if k else r["spec"]))
        prev = r["seq"]
        if k not in idxs and k not in want:
            continue
        run = ok_tools + [dict(name="decima_optimize", risk="high", state="running",
                                 detail=f"round {r['rn']}/{len(rounds)} · pos {r['pos']} → {r['base']} · objective log_gap",
                                 duration="…")]
        add(D.RunState(
            goal=goal, model=model, reasoning=ml_reason, tools=run, tasks=M._tasks(1, run=1),
            status=f"ISM · random seed 42 · round {r['rn']}/{len(rounds)} · scores as optimized (30 bp leader)",
            slurm=dict(job_id=JOB_ID, partition="gpu:1 · DanioDecima", status="running", elapsed=f"{r['rn']}m"),
            target=r["T"], background=r["B"], gap=r["spec"], gap_history=list(spec_hist),
            sequence=r["seq"], mutated_positions=set(mutated), current_pos=r["pos"],
            mutation_log=list(mutlog), turns=len(tools) + r["rn"]), 0.8, want.get(k))

    # ---- Phase 3: built-plasmid rescore table ----
    foot3 = Text(f"● live · {len(rows)} designs re-scored on the built plasmid", style="agcre.foot.live")
    frames.append((M._screen_ansi(goal, "Re-score on the built plasmid · 50% off-target audit",
                                  candidates_body(rows, "ISM_random_seed_42"), foot3), 6.0))
    marks["p3_candidates"] = frames[-1][0]

    # ---- Phase 4: the agent's top-3, built-plasmid numbers ----
    for n in range(1, len(AGENT_TOP3) + 1):
        foot = Text(); foot.append("● done", style="agcre.foot.done")
        foot.append("  notochord@16hpf · 4-step pipeline · master report", style="agcre.dim")
        last = n == len(AGENT_TOP3)
        frames.append((M._screen_ansi(goal, "agent's ranked top-3 · scores re-measured on the built plasmid",
                                      picks_body(rows, n, last), foot, done=True), 6.0 if last else 2.0))
    marks["p4_top3"] = frames[-1][0]

    os.makedirs(OUT, exist_ok=True)
    cast = os.path.join(OUT, f"{args.name}.cast")
    clear = "\x1b[2J\x1b[3J\x1b[H"
    with open(cast, "w") as f:
        f.write(json.dumps({"version": 2, "width": W, "height": H, "timestamp": int(time.time()),
                            "env": {"TERM": "xterm-256color", "SHELL": "/bin/bash"}}) + "\n")
        t = 0.0
        for ansi, dur in frames:
            f.write(json.dumps([round(t, 3), "o", clear + ansi]) + "\n")
            t += dur
        f.write(json.dumps([round(t, 3), "o", " "]) + "\n")
    print(f"[ok] {len(frames)} frames, {t:.1f}s -> {cast}")

    if args.render:
        for tool, ext in (("cast_to_mp4.py", "mp4"), ("cast_to_gif.py", "gif")):
            subprocess.run([sys.executable, os.path.join(HERE, tool), cast,
                            os.path.join(OUT, f"{args.name}.{ext}")], check=False)
    if args.stills:
        import cast_to_gif as C
        C.set_size(args.still_font)
        for label, ansi in marks.items():
            img = C.render(ansi, W, H)
            p = os.path.join(OUT, f"nc_{label}.png")
            img.save(p)
            print(f"[ok] still {p}  {img.size[0]}x{img.size[1]}")


if __name__ == "__main__":
    main()
