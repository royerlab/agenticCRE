#!/usr/bin/env python
"""Temporal cell-type-specificity check for the top-3 notochord enhancers.

The 3 enhancers were OPTIMIZED at 16 hpf on the Zebrahub DanioDecima checkpoint.
Here we run a forward pass through the DanioCell-fine-tuned DanioDecima checkpoint
(dense temporal coverage, stage.group bins 3-120 hpf) to see whether notochord
specificity holds at later stages. Requested stages: 16 hpf (bin 14-21),
24 hpf (bin 24-34), 48 hpf (bin 48-58); we report ALL stages for context.

One forward pass per sequence yields all 1,047 tracks (every celltype x stage),
so the full temporal profile comes from 3 forward passes. Placement is the REAL
reporter scaffold (enhancer + beta-globin minP ending at TSS; leader+mNeonGreen+
polyA cargo at TSS), matching how the sequences were designed.
"""
import os, sys, json
import numpy as np
import pandas as pd

DANIOCELL_CK = "/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/daniocell_experiments_20260406_114453/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
DECIMA_SRC = "/hpc/projects/data.science/yangjoon.kim/step/daniodecima-main/src/decima"
DANIOCELL_TOOLS_SRC = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell/src"
OUT = os.environ["OUT_JSON"]
OUT_CSV = os.environ["OUT_CSV"]

TSS = ("14", 32826253)          # pIGLET14a
TARGET = "notochord"            # identity.super label (exact)
REQUESTED = {"14-21": "16 hpf", "24-34": "24 hpf", "48-58": "48 hpf"}
MINP = "CCAATCTGCTCAGAGAGGACAGAGTGGGCAGGAGCCAGCATTGGGTATATAAAGCTGAGCAGGGTCAGTTGCTTCTTACGTTTGCTTCTGAGTCTGTTGTGTTGACTTGCAACCTCAGAAACAGACATC"
CARGO = "GGAGCGCCAGCTGGAGGTGCAGGTGCAGCAATGGTGAGCAAGGGCGAGGAGGATAACATGGCCTCTCTCCCAGCGACACATGAGTTACACATCTTTGGCTCCATCAACGGTGTGGACTTTGACATGGTGGGTCAGGGCACCGGCAATCCAAATGATGGTTATGAGGAGTTAAACCTGAAGTCCACCAAGGGTGACCTCCAGTTCTCCCCCTGGATTCTGGTCCCTCATATCGGGTATGGCTTCCATCAGTACCTGCCCTACCCTGACGGGATGTCGCCTTTCCAGGCCGCCATGGTAGATGGCTCCGGATACCAAGTCCATCGCACAATGCAGTTTGAAGATGGTGCCTCCCTTACTGTTAACTACCGCTACACCTACGAGGGAAGCCACATCAAAGGAGAGGCCCAGGTGAAGGGGACTGGTTTCCCTGCTGACGGTCCTGTGATGACCAACTCGCTGACCGCTGCGGACTGGTGCAGGTCGAAGAAGACTTACCCCAACGACAAAACCATCATCAGTACCTTTAAGTGGAGTTACACCACTGGAAATGGCAAGCGCTACCGGAGCACTGCGCGGACCACCTACACCTTTGCCAAGCCAATGGCGGCTAACTATCTGAAGAACCAGCCGATGTACGTGTTCCGTAAGACGGAGCTCAAGCACTCCAAGACCGAGCTCAACTTCAAGGAGTGGCAAAAGGCCTTTACCGATGTGATGGGCATGGACGAGCTGTACAAGTAAAACTTGTTTATTGCAGCTTATAATGGTTACAAATAAAGCAATAGCATCACAAATTTCACAAATAAAGCATTTTTTTCACTGCATTCTAGTTGTGGTTTGTCCAAACTCATCAATGTATCTTATCATGTCTGGATC"

SEQS = {
 "NOTO_v2_ISM_random_seed_42": "CTAGGTATGTGTGGTATGTCCACAGCTCTTGCGCAACCTGGGATTTTGCCCAGTGCTGAAGCAGGCTAATCCTCACTTGTGAATGGCATTTCTCCGCTCAGCCAGCCTCGTGCCGCACAATAACTTCATTGAAAGAAAGTTTTATGGGGACTTAGCGCATGATTCATGACCAGTTCCGCGAGCGAGTGCCTGAGGGGTCT",
 "NOTO_v2_ISM_NOTO16_C02_noto_v2": "TAGGGAAGTTTGAGGGATACCTAGAATGCAAGAGAGGTGCTTTTAAGACTATGCACTTTTACTGCGGATTCCAGGAGGAGCTTGCGCAACTTGTGGGCAAGCAGCACTAGTTTTGCCTCAGGACTGTGGTGCCTGAGTGTGAAAAAGGAGCAGCGGGAAAGCTTTCAACAGAGACGCACTGTTAGCGAAGCGTGACCACT",
 "NOTO_v2_ISM_NOTO16_C03_foxa2": "ACAAAGTAAAGACACATAGTTAAGTGCCATCAGCATGGGTCATTTAAACAGCAGGGTTGACAGACACTCAGACATTCCCAAACAAACTTAAGCAAGTTCCTGGCAGCAGGGAAGCACAGCGACGTCGCGCGAGAATCACGTGGTTCCTAAGAAACTTCTTGGGCTGAAAAAGAAAGCACAATACTCTCAGTGCTCGTTTG",
}

sys.path.insert(0, DECIMA_SRC)
sys.path.insert(0, DANIOCELL_TOOLS_SRC)
import torch
from grelu.sequence.format import strings_to_one_hot
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

tools = ZebrafishDecimaTools(checkpoint_dir=DANIOCELL_CK, genome="GRCz11", tss_location=TSS, device="cuda")
tools._load_model()
full = tools._get_full_sequence()
W, off = tools.window_size, tools.tss_offset
df = tools.task_df.copy()
ctcol = "identity.super"; tpcol = "stage.group"
assert ctcol in df and tpcol in df, list(df.columns)
assert (df[ctcol] == TARGET).any(), f"'{TARGET}' not in identity.super; sample={sorted(df[ctcol].unique())[:20]}"
print(f"[setup] tasks={len(df)} celltypes={df[ctcol].nunique()} stages={df[tpcol].nunique()} "
      f"tss_off={off} W={W} minP={len(MINP)} cargo={len(CARGO)}")


def scaffold_predict(element):
    upstream = element + MINP
    combined = upstream + CARGO
    loc = off - len(upstream)
    assert loc >= 0 and loc + len(combined) <= W
    inserted = full[:loc] + combined + full[loc + len(combined):]
    mask = np.zeros(W); mask[loc:loc + len(combined)] = 1
    oh = strings_to_one_hot(inserted, add_batch_axis=False).float()
    t = torch.cat((oh, torch.tensor(mask.reshape(1, -1)).float()), dim=0).to(tools.device)
    with torch.no_grad():
        p = tools.model.forward(t).detach().cpu().numpy()
    return p.squeeze()


# stages that actually contain a notochord track, ordered by numeric start
def stage_key(s):
    try: return float(str(s).split("-")[0])
    except Exception: return 1e9
noto_stages = sorted(df.loc[df[ctcol] == TARGET, tpcol].unique(), key=stage_key)

results = {}
for sid, seq in SEQS.items():
    preds = np.asarray(scaffold_predict(seq))
    per_stage = []
    for st in noto_stages:
        tmask = ((df[ctcol] == TARGET) & (df[tpcol] == st)).to_numpy()
        bmask = ((df[ctcol] != TARGET) & (df[tpcol] == st)).to_numpy()
        tmean = float(preds[tmask].mean())
        bg = pd.DataFrame({"ct": df.loc[bmask, ctcol].to_numpy(), "a": preds[bmask]}).groupby("ct")["a"].mean()
        n_bg = int(bg.shape[0])
        n50 = int((bg > 0.5 * tmean).sum()); n25 = int((bg > 0.25 * tmean).sum())
        worst = str(bg.idxmax()); worst_ratio = round(float(bg.max()) / tmean, 3)
        per_stage.append(dict(stage=st, requested=REQUESTED.get(st, ""), target_mean=round(tmean, 4),
                              bg_mean=round(float(bg.mean()), 4), log_gap=round(float(np.log(tmean) - np.log(bg.mean())), 4),
                              n_celltypes_bg=n_bg, n_above_50pct=n50, frac_50pct=round(100 * n50 / n_bg, 1),
                              n_above_25pct=n25, frac_25pct=round(100 * n25 / n_bg, 1),
                              passes_50pct=(n50 == 0), worst_offtarget=worst, worst_ratio=worst_ratio))
    results[sid] = per_stage

json.dump({"target": TARGET, "insertion_site": "pIGLET14a", "checkpoint": "DanioCell-DanioDecima",
           "scaffold": "beta_globin_minP + mNeonGreen + SV40 polyA", "requested_stages": REQUESTED,
           "results": results}, open(OUT, "w"), indent=2)

rows = []
for sid, ps in results.items():
    for r in ps: rows.append({"sequence": sid, **r})
pd.DataFrame(rows).to_csv(OUT_CSV, index=False)

print("\n=== TEMPORAL SPECIFICITY (DanioCell) — requested stages ===")
for sid, ps in results.items():
    print(f"\n{sid}")
    for r in ps:
        tag = f"  <<{r['requested']}>>" if r["requested"] else ""
        if r["requested"] or True:
            print(f"  {r['stage']:>7}: T={r['target_mean']:.3f} log_gap={r['log_gap']:.3f} "
                  f"off-targets>50%={r['n_above_50pct']}/{r['n_celltypes_bg']} ({r['frac_50pct']}%) "
                  f">25%={r['frac_25pct']}% worst={r['worst_offtarget']}({r['worst_ratio']}){tag}")
print(f"\nWROTE {OUT} + {OUT_CSV}")
