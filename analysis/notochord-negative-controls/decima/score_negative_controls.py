#!/usr/bin/env python
"""DanioDecima forward pass for the wet-lab collaborator's scrambled notochord negative controls.

WHAT THIS ANSWERS. The wet-lab collaborator shuffled a validated 200 bp synthetic notochord
enhancer into five candidate negative controls and wants to know, before
ordering, whether DanioDecima still predicts notochord activity from them. The
number that matters is not a scramble's score on its own; it is the scramble's
score beside the parent's, on the same scaffold and the same checkpoint.

THE RECONCILIATION THAT VALIDATES THIS SCRIPT. The parent sequence is
ISM_random_seed_42, whose committed numbers from SLURM job 37567063 are
T=1.1187, B=0.1994, log_gap(eps=0)=1.7247 on the Zebrahub checkpoint at
pIGLET14a. This script rescores it. If the parent does not come back within
tolerance of those numbers, the harness is wrong and NO number it prints about
a scramble can be trusted. That check runs first and its verdict is printed
before any scramble result.

CHECKPOINTS, AND WHY BOTH.
  zebrahub   n_tasks=304. The checkpoint the parent's committed numbers came
             from, so it is the only one that can put parent and scramble on
             one scale. This is the headline.
  daniocell  n_tasks=1047, dense stage bins. A cross-read for whether the
             conclusion survives a second, independently fine-tuned model.
             Never a tiebreak; the two disagree on label spellings and share no
             stage vocabulary.
Both are the PRETRAINED arm, which n_tasks alone does NOT establish: all eight
DanioCell siblings report 1047. init_mode and pretrained_source discriminate,
and this script asserts on them.

SCAFFOLD. The real wet-lab reporter, built by agenticcre.construct
.build_scaffold(): element + mouse beta-globin minimal promoter ending at the
pIGLET14a TSS (chr14:32,826,253), with leader + mNeonGreen + SV40 polyA as the
transcript body. Absolute T on this scaffold runs about 0.8-1.1. The legacy
chr4/EBFP scaffold runs roughly 10x higher and its numbers can never share a
table with these.

ABSENT IS NOT ZERO. A (cell type, stage) pair with no head gets an empty
numeric cell and a status, never 0.0.
"""
from __future__ import annotations

import json
import os
import sys
import hashlib

import numpy as np
import pandas as pd

CHECKPOINTS = {
    "zebrahub": "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/"
                "decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0",
    "daniocell": "/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/"
                 "daniocell_experiments_20260406_114453/pretrained_decima-human_rep0_lr3e-05_seed42/version_0",
}
DECIMA_SRC = "/hpc/projects/data.science/yangjoon.kim/step/daniodecima-main/src/decima"
TSS = ("14", 32826253)          # pIGLET14a
TARGET = "notochord"

# Committed numbers for the parent, job 37567063, Zebrahub + pIGLET14a.
COMMITTED = {"T": 1.1187, "B": 0.1994, "log_gap": 1.7247}
TOL = 0.05                       # absolute, on T and log_gap

FASTA = os.environ["SCAN_FASTA"]
OUT_JSON = os.environ["OUT_JSON"]
OUT_CSV = os.environ["OUT_CSV"]


def read_fasta(path):
    seqs, roles, name = {}, {}, None
    for line in open(path):
        line = line.strip()
        if line.startswith(">"):
            parts = line[1:].split()
            name = parts[0]
            seqs[name] = ""
            roles[name] = next((p.split("=", 1)[1] for p in parts[1:]
                                if p.startswith("role=")), "unknown")
        elif line:
            seqs[name] += line.upper()
    return seqs, roles


def assert_pretrained_arm(ckpt_dir, label):
    """init_mode / pretrained_source discriminate the arm; n_tasks does not.

    Read by line scan, NOT yaml.safe_load. The Zebrahub hparams.yaml carries a
    serialised pytorch_lightning TensorBoardLogger further down the file, which
    safe_load refuses with a ConstructorError, and unsafe_load would execute.
    Only the model_params block is needed and it is flat scalars, so scanning
    that block is both sufficient and safe.
    """
    path = os.path.join(ckpt_dir, "hparams.yaml")
    want = ("init_mode", "pretrained_source", "n_tasks", "replicate", "seed")
    found, in_block = {}, False
    with open(path) as fh:
        for raw in fh:
            line = raw.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line[0].isspace():                 # a new top-level key
                in_block = line.startswith("model_params:")
                continue
            if not in_block:
                continue
            stripped = line.strip()
            if ":" not in stripped:
                continue
            key, _, val = stripped.partition(":")
            key, val = key.strip(), val.strip()
            if key in want and val:
                found[key] = val

    if found.get("init_mode") != "pretrained":
        raise SystemExit(f"{label}: init_mode={found.get('init_mode')!r} in {path}, "
                         f"refusing to score against a non-pretrained arm")
    if "pretrained_source" not in found:
        raise SystemExit(f"{label}: no pretrained_source in {path}, refusing "
                         f"(the random-init siblings omit it entirely)")
    try:
        found["n_tasks"] = int(found["n_tasks"])
    except (KeyError, ValueError):
        pass
    return found


def pick_columns(df):
    """Cell-type and stage columns differ between the two checkpoints."""
    ct = next((c for c in ["identity.super", "zebrafish_anatomy_ontology_class_fine",
                           "celltype", "cell_type"] if c in df.columns), None)
    st = next((c for c in ["stage.group", "timepoint", "stage"] if c in df.columns), None)
    if ct is None or st is None:
        raise SystemExit(f"cannot find celltype/stage columns in {list(df.columns)}")
    return ct, st


def stage_key(s):
    try:
        return float(str(s).replace("hpf", "").replace("dpf", "").strip().split("-")[0])
    except Exception:
        return 1e9


def score_checkpoint(label, ckpt_dir, seqs, roles):
    import torch
    from grelu.sequence.format import strings_to_one_hot
    from agenticcre.construct import build_scaffold
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    arm = assert_pretrained_arm(ckpt_dir, label)
    print(f"\n[{label}] arm verified: {arm}", flush=True)

    scaffold = build_scaffold()
    minp, cargo = scaffold.minimal_promoter_seq, scaffold.transcript_body

    tools = ZebrafishDecimaTools(checkpoint_dir=ckpt_dir, genome="GRCz11",
                                 tss_location=TSS, device="cuda")
    tools._load_model()
    full = tools._get_full_sequence()
    W, off = tools.window_size, tools.tss_offset
    df = tools.task_df.copy()
    ctcol, stcol = pick_columns(df)
    if not (df[ctcol] == TARGET).any():
        raise SystemExit(f"[{label}] '{TARGET}' absent from {ctcol}; "
                         f"sample={sorted(df[ctcol].astype(str).unique())[:25]}")
    print(f"[{label}] tasks={len(df)} ct_col={ctcol} stage_col={stcol} "
          f"celltypes={df[ctcol].nunique()} stages={df[stcol].nunique()} "
          f"minP={len(minp)} cargo={len(cargo)}", flush=True)

    def predict(element):
        upstream = element + minp
        combined = upstream + cargo
        loc = off - len(upstream)
        assert loc >= 0 and loc + len(combined) <= W, "scaffold does not fit the window"
        inserted = full[:loc] + combined + full[loc + len(combined):]
        mask = np.zeros(W)
        mask[loc:loc + len(combined)] = 1
        oh = strings_to_one_hot(inserted, add_batch_axis=False).float()
        t = torch.cat((oh, torch.tensor(mask.reshape(1, -1)).float()), dim=0).to(tools.device)
        with torch.no_grad():
            return tools.model.forward(t).detach().cpu().numpy().squeeze()

    noto_stages = sorted(df.loc[df[ctcol] == TARGET, stcol].unique(), key=stage_key)
    print(f"[{label}] notochord stages: {noto_stages}", flush=True)

    rows = []
    for sid, seq in seqs.items():
        preds = np.asarray(predict(seq))
        for st in noto_stages:
            tmask = ((df[ctcol] == TARGET) & (df[stcol] == st)).to_numpy()
            bmask = ((df[ctcol] != TARGET) & (df[stcol] == st)).to_numpy()
            n_t, n_b = int(tmask.sum()), int(bmask.sum())
            row = dict(checkpoint=label, sequence=sid, role=roles[sid],
                       sequence_md5=hashlib.md5(seq.encode()).hexdigest(),
                       stage=str(st), n_target_heads=n_t)
            if n_t == 0 or n_b == 0:
                rows.append({**row, "status": "absent_no_head", "n_background_celltypes": n_b,
                             "target_mean": "", "background_mean": "", "log_gap": "",
                             "n_above_50pct": "", "passes_50pct": "",
                             "worst_offtarget": "", "worst_ratio": ""})
                continue
            tmean = float(preds[tmask].mean())
            bg = (pd.DataFrame({"ct": df.loc[bmask, ctcol].to_numpy(), "a": preds[bmask]})
                  .groupby("ct")["a"].mean())
            bmean = float(bg.mean())
            n50 = int((bg > 0.5 * tmean).sum())
            rows.append({**row, "status": "scored", "n_background_celltypes": int(bg.shape[0]),
                         "target_mean": round(tmean, 5), "background_mean": round(bmean, 5),
                         "log_gap": round(float(np.log(tmean) - np.log(bmean)), 5),
                         "n_above_50pct": n50, "passes_50pct": bool(n50 == 0),
                         "worst_offtarget": str(bg.idxmax()),
                         "worst_ratio": round(float(bg.max()) / tmean, 4)})
        print(f"[{label}] scored {sid}", flush=True)
    return rows, arm, {"ct_col": ctcol, "stage_col": stcol, "n_tasks": int(len(df))}


def main():
    sys.path.insert(0, DECIMA_SRC)
    seqs, roles = read_fasta(FASTA)
    print(f"loaded {len(seqs)} sequences from {FASTA}")
    for s, q in seqs.items():
        if len(q) != 200:
            raise SystemExit(f"{s}: length {len(q)}, expected 200")

    all_rows, meta = [], {}
    for label, ckpt in CHECKPOINTS.items():
        rows, arm, info = score_checkpoint(label, ckpt, seqs, roles)
        all_rows += rows
        meta[label] = {"checkpoint_dir": ckpt, **arm, **info}

    out = pd.DataFrame(all_rows)
    out.to_csv(OUT_CSV, index=False)

    # ---- reconciliation against the parent's committed numbers -------------
    parent = [r for r in all_rows
              if r["checkpoint"] == "zebrahub"
              and r["role"] == "parent_positive_lab_validated"
              and r["status"] == "scored"]
    verdict = {"checked": False}
    if parent:
        best = max(parent, key=lambda r: r["target_mean"])
        dT = abs(best["target_mean"] - COMMITTED["T"])
        dG = abs(best["log_gap"] - COMMITTED["log_gap"])
        verdict = {"checked": True, "stage": best["stage"],
                   "rescored_T": best["target_mean"], "committed_T": COMMITTED["T"], "abs_diff_T": round(dT, 5),
                   "rescored_log_gap": best["log_gap"], "committed_log_gap": COMMITTED["log_gap"],
                   "abs_diff_log_gap": round(dG, 5), "tolerance": TOL,
                   "reproduces": bool(dT <= TOL and dG <= TOL)}
    print("\n=== RECONCILIATION: parent vs committed job 37567063 ===")
    print(json.dumps(verdict, indent=2))
    if verdict.get("checked") and not verdict["reproduces"]:
        print("\n*** PARENT DID NOT REPRODUCE ITS COMMITTED NUMBERS. ***")
        print("*** Treat every scramble number below as UNVALIDATED. ***")

    json.dump({"target": TARGET, "insertion_site": "pIGLET14a",
               "scaffold": "beta_globin_minP + leader + mNeonGreen + SV40 polyA",
               "checkpoints": meta, "reconciliation": verdict,
               "rows": all_rows}, open(OUT_JSON, "w"), indent=2)

    print("\n=== NOTOCHORD ACTIVITY, zebrahub (headline scale) ===")
    zh = out[(out.checkpoint == "zebrahub") & (out.status == "scored")]
    for sid in seqs:
        sub = zh[zh.sequence == sid]
        if sub.empty:
            continue
        b = sub.loc[sub.target_mean.astype(float).idxmax()]
        print(f"  {sid:30s} {b['role'][:28]:28s} best_stage={b['stage']:>8s} "
              f"T={float(b['target_mean']):.4f} log_gap={float(b['log_gap']):.4f} "
              f"off>50%={b['n_above_50pct']}/{b['n_background_celltypes']}")
    print(f"\nWROTE {OUT_JSON}\nWROTE {OUT_CSV}")


if __name__ == "__main__":
    main()
