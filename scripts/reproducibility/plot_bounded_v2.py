"""Static v2 figure: extracted answers, strict format, checks, and pair coverage.

Consumes the separately frozen v2 summary without rescoring answers. Every
scheduled attempt and pair remains in the displayed denominators. Agreement
compares complete structured decision signatures, including valid abstention,
and neither requires correctness nor measures causal decision trees.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


POLICY = "bounded-v2-single-json-object-or-fence-v1"
MEASURES = (
    ("model_normal_completion", "Normal completion"),
    ("answer_status", "Valid extracted answer"),
    ("strict_raw_json_compliance", "Strict raw JSON format"),
    ("decision_correct", "Decision correct"),
    ("scores_correct", "Score-field contract*"),
    ("evidence_complete", "Evidence complete"),
    ("structured_deliverable_supported", "Joint structured support"),
)
TASK_NAMES = {"R1": "Specificity", "R2": "Target activity", "R3": "Future-fate assessment"}


def check_value(row, field):
    """Missing/incompatible records are unavailable, never negative observations."""
    if row["record_status"] != "accepted":
        return None
    value = row[field]
    if field == "answer_status":
        return True if value == "valid" else False if value == "invalid" else None
    if value is not True and value is not False and value is not None:
        raise ValueError("Check value must be boolean or unavailable")
    return value


def figure_data(summary):
    if summary.get("answer_extraction_policy") != POLICY:
        raise ValueError("Figure requires the separate v2 extraction policy")
    rows, tasks = summary["attempt_rows"], summary["tasks"]
    if (len(rows) != summary["scheduled_attempts"]
            or len({r["attempt_id"] for r in rows}) != len(rows)
            or set(r["task_id"] for r in rows) != set(tasks)):
        raise ValueError("Figure requires one row per scheduled attempt")
    result = {"study_id": summary["study_id"], "scheduled_attempts": len(rows), "tasks": {}, "attempts": []}
    for task_id, aggregate in tasks.items():
        group = [row for row in rows if row["task_id"] == task_id]
        n = aggregate["scheduled_attempts"]
        if type(n) is not int or n <= 0 or len(group) != n:
            raise ValueError("Per-task scheduled denominator mismatch")
        agreement = aggregate["agreement"]
        total = n * (n - 1) // 2
        matching, comparable = agreement["matching_pairs"], agreement["comparable_pairs"]
        unavailable = agreement["not_comparable_pairs"]
        if (any(type(v) is not int for v in (matching, comparable, unavailable, agreement["all_pairs"]))
                or not 0 <= matching <= comparable <= total
                or agreement["all_pairs"] != total or comparable + unavailable != total):
            raise ValueError("Pair counts do not preserve the scheduled denominator")
        result["tasks"][task_id] = {
            "scheduled_attempts": n,
            "counts": {field: sum(check_value(r, field) is True for r in group) for field, _ in MEASURES},
            "agreement": {"all_pairs": total, "matching_pairs": matching,
                          "differing_pairs": comparable - matching, "not_comparable_pairs": unavailable,
                          "comparable_pairs": comparable,
                          "matching_over_comparable": matching / comparable if comparable else None},
        }
        for index, row in enumerate(group, 1):
            result["attempts"].append({"task_id": task_id, "attempt_id": row["attempt_id"],
                                       "replicate_label": row.get("replicate_id") or f"planned {index:02d}",
                                       "checks": {field: check_value(row, field) for field, _ in MEASURES}})
    return result


def plot(summary_path, output_prefix, *, synthetic=False):
    raw = Path(summary_path).read_bytes()
    summary = json.loads(raw)
    data = figure_data(summary)
    prefix = Path(output_prefix)
    outputs = [prefix.with_suffix(extension) for extension in (".png", ".pdf", ".svg", ".data.json")]
    if any(path.exists() for path in outputs):
        raise ValueError("Figure output already exists")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none", "pdf.fonttype": 42})
    fig = plt.figure(figsize=(14, 10))
    layout = fig.add_gridspec(2, 2, height_ratios=(1.45, 1), width_ratios=(1, 1.25), hspace=.55, wspace=.45)
    checks, agreement, attempts = fig.add_subplot(layout[0, 0]), fig.add_subplot(layout[1, 0]), fig.add_subplot(layout[:, 1])
    tasks = list(data["tasks"])
    counts = [[data["tasks"][task]["counts"][field] for task in tasks] for field, _ in MEASURES]
    fractions = [[count / data["tasks"][task]["scheduled_attempts"] for task, count in zip(tasks, group)] for group in counts]
    checks.imshow(fractions, cmap="Blues", vmin=0, vmax=1, aspect="auto")
    for y, group in enumerate(counts):
        for x, count in enumerate(group):
            n = data["tasks"][tasks[x]]["scheduled_attempts"]
            checks.text(x, y, f"{count}/{n}", ha="center", va="center", color="white" if count / n > .6 else "#182633", fontsize=12)
    checks.set_xticks(range(len(tasks)), [task + "\n" + TASK_NAMES.get(task, task) for task in tasks], fontsize=9)
    checks.set_yticks(range(len(MEASURES)), [label for _, label in MEASURES])
    checks.set_title("A   Checks / all scheduled attempts", loc="left", pad=16, weight="bold")
    checks.tick_params(length=0)
    checks.spines[:].set_visible(False)

    pair_colors = ("#287D69", "#CD8064", "#DEE2E6")
    pair_fields = ("matching_pairs", "differing_pairs", "not_comparable_pairs")
    for i, task in enumerate(tasks):
        pairs = data["tasks"][task]["agreement"]
        total, start = pairs["all_pairs"], 0
        if not total:
            agreement.text(0, i, "No scheduled pairs", va="center")
        for field, color in zip(pair_fields, pair_colors):
            count = pairs[field]
            fraction = count / total if total else 0
            agreement.barh(i, fraction, left=start, height=.5, color=color)
            if fraction >= .12:
                agreement.text(start + fraction / 2, i, str(count), ha="center", va="center", color="white" if field == "matching_pairs" else "#182633", fontsize=10)
            start += fraction
        comparable = pairs["comparable_pairs"]
        text = (f"{pairs['matching_pairs']}/{comparable} comparable" if comparable else "No comparable pairs")
        agreement.text(0, i + .39, f"{pairs['matching_pairs']}/{total} scheduled pairs match; " + text, va="center", fontsize=8.5)
    agreement.set_yticks(range(len(tasks)), tasks)
    agreement.set_ylim(len(tasks) - .15, -.6)
    agreement.set_xlim(0, 1)
    agreement.set_xticks([0, .5, 1], ["0%", "50%", "100%"])
    agreement.set_title("B   Structured decision-pair agreement", loc="left", pad=15, weight="bold")
    agreement.spines[["top", "right", "left"]].set_visible(False)
    agreement.tick_params(axis="y", length=0)
    agreement.legend(handles=[Patch(color=color, label=label) for color, label in zip(pair_colors, ("Matching", "Differing", "Not comparable"))], loc="upper left", bbox_to_anchor=(-.02, -.16), frameon=False, ncol=3, fontsize=8)

    values = [[0 if row["checks"][field] is None else 2 if row["checks"][field] else 1 for field, _ in MEASURES] for row in data["attempts"]]
    attempts.imshow(values, cmap=ListedColormap(["#DEE2E6", "#CD8064", "#56A58B"]), vmin=0, vmax=2, interpolation="none", aspect="auto")
    attempts.set_xticks(range(len(MEASURES)), ["Normal\ncompletion", "Valid\nanswer", "Strict\nformat", "Decision\ncorrect", "Score\ncontract*", "Evidence\ncomplete", "Joint\nsupport"], fontsize=8)
    attempts.xaxis.tick_top()
    attempts.set_yticks(range(len(values)), [r["task_id"] + " · " + r["replicate_label"] for r in data["attempts"]], fontsize=8)
    for i in range(1, len(values)):
        if data["attempts"][i]["task_id"] != data["attempts"][i-1]["task_id"]:
            attempts.axhline(i - .5, color="white", linewidth=3)
    attempts.set_title("C   Every scheduled attempt", loc="left", pad=42, weight="bold")
    attempts.spines[:].set_visible(False)
    attempts.tick_params(length=0)
    attempts.legend(handles=[Patch(color=color, label=label) for color, label in (("#56A58B", "Met"), ("#CD8064", "Not met"), ("#DEE2E6", "Unavailable"))], loc="upper center", bbox_to_anchor=(.5, -.035), ncol=3, fontsize=9, frameon=False)
    title = f"Bounded replay v2: {data['scheduled_attempts']} scheduled sessions"
    if synthetic:
        title = "SYNTHETIC CONTROLS ONLY — " + title
    fig.suptitle(title, fontsize=16, x=.54, y=.98)
    fig.text(.055, .025,
             "Valid answers may be raw JSON or one accepted fenced JSON object; strict raw-format compliance is separate.\n"
             "Decision agreement includes valid abstention and incorrect decisions; missing/invalid answers never match.\n"
             "*R1/R2 check all reported scores; R3 permits empty scores, so passing its score contract need not involve numerical work.\n"
             "One shared candidate panel; fixed/derived replay observations; descriptive repeatability only. Prose, biology and causal decision trees are not assessed.",
             fontsize=9, va="bottom", linespacing=1.4)
    fig.subplots_adjust(left=.20, right=.97, bottom=.19, top=.86)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    for path in outputs[:3]:
        fig.savefig(path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    data.update(summary_path=str(Path(summary_path).resolve()), summary_sha256=hashlib.sha256(raw).hexdigest(),
                plot_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), synthetic_control=synthetic,
                agreement_scope="Exact structured decision signatures; no causal tree or biological validity claim")
    with outputs[-1].open("x") as handle:
        json.dump(data, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    return [str(path) for path in outputs]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--output-prefix", type=Path, required=True)
    parser.add_argument("--synthetic-control", action="store_true")
    args = parser.parse_args()
    print(json.dumps(plot(args.summary, args.output_prefix, synthetic=args.synthetic_control)))
