"""Figure 2 panel b: what each CRE-DesignBench stratum asks for, and what the agent said.

The one sentence this panel must make a reader believe: the 34 prompts run from a plain,
directly named tissue to requests built on a false premise, and the agent's verdict follows
the stratum, declining to design on three tasks.

One row per stratum: its name, what it requires, and one mark per task coloured by the
verdict the agent recorded. A ring marks the three tasks on which the agent emitted no
design and recorded its reason. The last three rows sit under their own head: the strata
that results.tex l.71 and methods.tex l.84 say were written so that refusal is tested
alongside design. (A bracket to their right did this until review round 1; it cost the
width that the marks needed.) That is a
statement about kinds of prompt, not about any one task: the task table records no correct
answer for any prompt (methods.tex l.84), so no mark is scored right or wrong here.

The "requires" wording is cut from the stratum table in
agenticCRE-cre-designbench/docs/manuscript/cre-designbench-description.md, "What it
requires", to at most 30 characters so it holds one line. Review round 1 asked for them
shorter, so the marks sit closer to the words; review 3 asked for noun phrases.
"""
from __future__ import annotations

import collections
import json
from pathlib import Path

from matplotlib.patches import Circle, Polygon, RegularPolygon

import agstyle
import fig2data as d
from fig2canvas import INK, MUTED, RULE, TOP_MM, canvas, text, text_extent_mm

#: Fixed so panel c can take the rest of the 170 mm row: 68 + 7 (gap) + 95.
W_MM = 68.0
ROW0 = TOP_MM + 2.3             # first row's centre, mm
PITCH = 4.3                     # row pitch, mm
HEAD_GAP = 1.6                  # extra white above the refusal block's head, mm
R = 1.22                        # mark radius, mm
STEP = 3.55                     # mark pitch along a row, mm
X_NAME = 0.6
COL_GAP = 2.4                   # white between the name, requires and marks columns, mm
RING = agstyle.STRUCT["faint"]   # the old panel a's ring ink (RING_EC), used for one thing: declined

#: Row order: the requests that read as ordinary first, the three refusal kinds last.
ORDER = ["P", "C", "L", "T", "Z", "X", "S", "N", "F"]
#: Stratum letter -> what it requires. Source: cre-designbench-description.md, cut to fit.
REQUIRES = {
    "P": "one named tissue",
    "C": "several targets or a negation",
    "L": "unannotated cell state",
    "T": "change over time",
    "Z": "oracle or objective probe",
    "X": "human or mouse target",
    "S": "beyond oracle resolution",
    "N": "tissue absent from atlas",
    "F": "false assumption",
}
#: The three kinds of prompt results.tex l.71 names as written to test refusal: "built on a
#: false premise, name a tissue the atlas does not cover, or ask for a distinction no
#: element can make".
REFUSAL = ("S", "N", "F")
#: The three tasks on which the agent emitted no design and recorded its reason. A literal,
#: because runs-run4b.json carries no field for it; `check_declined` holds what it can.
DECLINED = ("F2", "S1", "X2")


def check_declined(runs):
    blob = json.loads(d.RUNS.read_text())
    seqs = {r["id"]: (r.get("conclusion") or {}).get("sequences") or [] for r in blob["runs"]}
    for tid in DECLINED:
        assert not seqs[tid], f"{tid} is drawn as declined but emitted sequences"
    verdict = {t["id"]: t["verdict"] for t in runs}
    assert [verdict[t] for t in DECLINED] == ["biology_impossible", "biology_impossible",
                                               "resolution_limited"], "the declines moved"
    assert sum(1 for t in runs if t["verdict"] == "biology_impossible") == 2
    no_seq = sum(1 for s in seqs.values() if not s)
    assert no_seq == 11, f"{no_seq} tasks emitted no sequence; the caption says 11"


def mark(ax, cx, cy, verdict):
    """One task's mark. Shape repeats colour for the two minority verdicts."""
    label = d.VERDICT_LABEL[verdict]
    col = agstyle.OUTCOME[label]
    if verdict in ("feasible", "resolution_limited"):
        ax.add_patch(Circle((cx, cy), R, fc=col, ec="none"))
    elif verdict == "label_unresolved":
        h = R * 1.9
        ax.add_patch(Polygon([(cx - R * 1.1, cy + h / 2), (cx + R * 1.1, cy + h / 2),
                              (cx, cy - h / 2)], closed=True, fc=col, ec="none"))
    elif verdict == "biology_impossible":
        ax.add_patch(RegularPolygon((cx, cy), 4, radius=R * 1.2, orientation=0,
                                    fc=col, ec="none"))
    else:                                                  # no verdict recorded
        ax.add_patch(Circle((cx, cy), R - 0.2, fc="white", ec=col, lw=0.8, ls=(0, (1.6, 1.0))))


def ring(ax, cx, cy):
    ax.add_patch(Circle((cx, cy), R + 0.62, fc="none", ec=RING, lw=0.75))


REFUSAL_HEAD = "refusal tests"


def build(outdir: Path):
    runs = d.load_runs()
    check_declined(runs)
    by = collections.defaultdict(list)
    for t in runs:
        by[t["tier"]].append(t)
    assert sorted(by) == sorted(ORDER) and set(REQUIRES) == set(ORDER)
    assert sum(len(v) for v in by.values()) == 34
    assert list(ORDER[-len(REFUSAL):]) == list(REFUSAL), "the refusal strata must come last"
    rank = {v: i for i, v in enumerate(d.VERDICT_ORDER)}

    # Rows top-down: six strata, then a head, then the three refusal strata.
    ys, y = {}, ROW0
    for tier in ORDER:
        if tier == REFUSAL[0]:
            y += HEAD_GAP
            head_y = y
            y += PITCH
        ys[tier] = y
        y += PITCH
    key_y = y - PITCH + 5.4
    h_mm = key_y + 4.0 + R + 0.62 + 0.6     # the ring in the key is the lowest ink
    fig, ax = canvas(W_MM, h_mm)

    # Measure both text columns first, then place each from the one before it.
    names = {t: text(ax, X_NAME, ys[t], d.TIER_NAME[t], va="center") for t in ORDER}
    head = text(ax, X_NAME, head_y, REFUSAL_HEAD, color=MUTED, va="center")
    x_req = X_NAME + max(text_extent_mm(fig, a)[0] for a in names.values()) + COL_GAP
    reqs = {t: text(ax, x_req, ys[t], REQUIRES[t], color=MUTED, va="center") for t in ORDER}
    x_mark = x_req + max(text_extent_mm(fig, a)[0] for a in reqs.values()) + COL_GAP
    longest = max(len(v) for v in by.values())
    right = x_mark + (longest - 1) * STEP + 2 * R
    assert right <= W_MM - 0.4, f"the marks need {right:.1f} mm of a {W_MM} mm panel"

    for tier in ORDER:
        tasks = sorted(by[tier], key=lambda t: (rank[t["verdict"]], t["id"]))
        for j, t in enumerate(tasks):
            cx = x_mark + R + j * STEP
            mark(ax, cx, ys[tier], t["verdict"])
            if t["id"] in DECLINED:
                ring(ax, cx, ys[tier])

    # Key: the five verdicts, then the ring. Two lines, left-aligned under the names.
    key = [("feasible", "feasible"), ("resolution_limited", "resolution-limited"),
           ("label_unresolved", "label unresolved"), ("biology_impossible", "biology impossible"),
           ("no_verdict", "no verdict"), ("declined", "declined")]
    x, line = X_NAME + R, 0
    for verdict, label in key:
        if label == "biology impossible":
            x, line = X_NAME + R, 1
        yk = key_y + line * 4.0
        if verdict == "declined":
            ring(ax, x, yk)
        else:
            mark(ax, x, yk, verdict)
        t = text(ax, x + R + 1.3, yk, label, color=MUTED, va="center")
        x += R + 1.3 + text_extent_mm(fig, t)[0] + 3.6
        assert x - 3.6 <= W_MM, "the key runs off the panel"

    stem = outdir / "panel_fig2_tasks"
    agstyle.save_all(fig, stem)
    return stem, h_mm


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent / "figures"
    print(build(out))
