"""Run a DanioCell forward pass for the five distinct July 3 notochord designs.

Source scripts/activate_grelu.sh and run this file in a GPU allocation. The
original July DanioCell script supplies its frozen reporter literals. The
canonical registry now describes the later, experimentally verified spacer.
"""

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import torch

HERE = Path(__file__).resolve().parent
ROOT = Path("/hpc/scratch/group.data.science/yang-joon.kim")
PROJECTS = Path("/hpc/projects/data.science/yangjoon.kim")
SESSION = (
    ROOT / "agenticCRE/results/notochord_16hpf/piglet14a_minP_mNG_job_34667012"
    / "session_20260703_105455_2e82a7ed"
)
JULY_SCRIPT = ROOT / "agenticCRE/campaigns_scaffold/temporal/noto_temporal_daniocell.py"
CHECKPOINT = (
    ROOT / "daniodecima-daniocell/experiments/daniocell_experiments_20260406_114453"
    / "pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
)
sys.path.insert(0, str(PROJECTS / "step/daniodecima-main/src/decima"))
sys.path.insert(0, str(PROJECTS / "github_repos/agenticCRE-ISM-design-daniocell/src"))

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
from grelu.sequence.format import strings_to_one_hot


def read_scaffold_and_controls():
    names = {"MINP", "CARGO", "SEQS"}
    archive = ast.parse(JULY_SCRIPT.read_text())
    values = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in archive.body
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id in names
    }
    assert values.keys() == names
    assert len(values["MINP"]) == 129 and len(values["CARGO"]) == 876
    return values


def load_designs():
    report = json.loads((SESSION / "ml_prediction_report.json").read_text())
    inserts, by_sequence = {}, {}
    for item in report["ism_designs"]:
        seq, sid = item["sequence"], item["id"]
        assert len(seq) == 200 and set(seq) <= set("ACGT")
        by_sequence.setdefault(seq, []).append(sid)
        inserts[sid] = seq
    assert len(inserts) == 6 and len(by_sequence) == 5
    assert inserts["ISM_random_seed_42"] == inserts["ISM_random_seed_777"]
    return {ids[0]: seq for seq, ids in by_sequence.items()}, list(by_sequence.values())


def forward(tools, sequence, minp, cargo):
    upstream = sequence + minp
    combined = upstream + cargo
    start = tools.tss_offset - len(upstream)
    genome = tools._get_full_sequence()
    spliced = genome[:start] + combined + genome[start + len(combined):]
    mask = torch.zeros(1, tools.window_size)
    mask[:, start:start + len(combined)] = 1
    one_hot = strings_to_one_hot(spliced, add_batch_axis=False).float()
    inputs = torch.cat((one_hot, mask), dim=0).to(tools.device)
    with torch.no_grad():
        return tools.model.forward(inputs).detach().cpu().numpy().squeeze()


def audit_controls(frame, controls, designs):
    archived = pd.read_csv(HERE.parent / "scaffold-campaigns/sequences/noto_temporal_daniocell.csv")
    assert len(controls) == 3 and len(archived) == 30
    metrics = []
    for archived_id, seq in controls.items():
        sid = archived_id.removeprefix("NOTO_v2_")
        assert designs[sid] == seq
        rows = frame.loc[frame.sequence_id == sid]
        for row in archived.loc[archived.sequence == archived_id].itertuples():
            cells = rows.loc[rows.stage == row.stage].groupby("celltype").predicted_activity.mean()
            off = cells.drop("notochord")
            assert len(off) == row.n_celltypes_bg
            for stat, expected, got in (
                ("target", row.target_mean, cells["notochord"]),
                ("background", row.bg_mean, off.mean()),
            ):
                metrics.append((archived_id, row.stage, stat, abs(float(got) - expected), expected))
    # Original values are rounded to 4 decimals. 0.2% relative permits small
    # differences from GPU-specific convolution kernels used to score long loci.
    assert len(metrics) == 60
    assert all(delta <= 0.00005 + 0.002 * expected for _, _, _, delta, expected in metrics), metrics
    return {
        "source_job": 34784867, "n_values": len(metrics),
        "tolerance": "0.00005 absolute (four-decimal archive) + 0.002 relative",
        "worst_absolute_delta": max(m[3] for m in metrics),
        "worst_fraction_of_tolerance": max(m[3] / (0.00005 + 0.002 * m[4]) for m in metrics),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "data")
    args = parser.parse_args()
    assert torch.cuda.is_available(), "Run in a GPU allocation."
    context = read_scaffold_and_controls()
    designs, aliases = load_designs()
    tools = ZebrafishDecimaTools(
        checkpoint_dir=str(CHECKPOINT), genome="GRCz11",
        tss_location=("14", 32826253), device="cuda",
    )
    tools._load_model()
    assert (tools.chrom, tools.tss_start, tools.tss_offset, tools.window_size) == ("14", 32826253, 163840, 524288)
    labels = tools.task_df[["identity.super", "stage.group"]].reset_index(drop=True)
    labels = labels.rename(columns={"identity.super": "celltype", "stage.group": "stage"})
    assert labels.notna().all().all() and len(labels) == 1047
    assert labels.celltype.nunique() == 152 and labels.stage.nunique() == 14
    assert len(labels.drop_duplicates()) == 1042
    scores = []
    for sid, seq in designs.items():
        values = forward(tools, seq, context["MINP"], context["CARGO"])
        assert values.shape == (len(labels),) and np.isfinite(values).all()
        detail = labels.assign(sequence_id=sid, head_index=labels.index, predicted_activity=values)
        scores.append(detail[["sequence_id", "head_index", "celltype", "stage", "predicted_activity"]])
    frame = pd.concat(scores, ignore_index=True)
    audit = audit_controls(frame, context["SEQS"], designs)
    args.output.mkdir(exist_ok=True, parents=True)
    frame.to_csv(args.output / "daniocell_predictions.csv", index=False, float_format="%.9g")
    provenance = dict(
        design_job=34667012, independent_template_job=34784867,
        replay_job=os.environ.get("SLURM_JOB_ID"), gpu=torch.cuda.get_device_name(),
        checkpoint=tools._find_checkpoint_file(), original_session=str(SESSION),
        original_scoring_script=str(JULY_SCRIPT), original_script_sha256=hashlib.sha256(JULY_SCRIPT.read_bytes()).hexdigest(),
        original_scaffold="GRCz11 pIGLET14a chr14:32826253; enhancer + 129-bp minimal promoter upstream, 30-bp leader + 711-bp mNeonGreen + 135-bp SV40 poly(A) from TSS",
        minp_sha256=hashlib.sha256(context["MINP"].encode()).hexdigest(),
        cargo_sha256=hashlib.sha256(context["CARGO"].encode()).hexdigest(),
        role="independent DanioCell follow-up; original design oracle was Zebrahub",
        n_heads=len(labels), n_pairs=len(labels.drop_duplicates()), n_stages=labels.stage.nunique(),
        n_celltypes=labels.celltype.nunique(), sequence_aliases=aliases,
        inserts_sha256={sid: hashlib.sha256(seq.encode()).hexdigest() for sid, seq in designs.items()},
        control_check=audit,
    )
    (args.output / "daniocell_provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(json.dumps(provenance, indent=2))


if __name__ == "__main__":
    main()
