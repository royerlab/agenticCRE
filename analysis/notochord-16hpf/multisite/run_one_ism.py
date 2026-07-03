#!/usr/bin/env python
"""One locus-matched notochord ISM optimization (one array task).

Deterministic replacement for the agentic multi-site run that silently no-op'd
(orchestrator fire-and-forgot the ml-scientist; no decima_optimize ever ran).
Each SLURM array task re-optimizes ONE prior winner warm-start at ONE insertion
site via min_gap ISM, in-process (AGENTICCRE_EXECUTION_MODE=direct) on its GPU.

Index → (warm-start, insertion_site):
  0: ihhb    × pIGLET14a
  1: ihhb    × pIGLET24b
  2: col2a1b × pIGLET14a
  3: col2a1b × pIGLET24b
"""
import os
import sys
import json
import math
from pathlib import Path

if "CLAUDECODE" in os.environ:
    del os.environ["CLAUDECODE"]

_REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(_REPO / "src"))  # belt + suspenders with activate_grelu.sh

# 200 bp endogenous warm-starts carried over from the prior MHB-default winners.
WARMSTARTS = {
    "ihhb": (
        "TTTATACCTCAACCCTATAAAACCAACAGCTTGCGTCATCGAATCCCATTCACACTCAAATCC"
        "ATTCAACCCCGAAAGACCTGCACAGAGGACAGCGCGCGCACTAATATGGACCCTAAAACAAGT"
        "CTTTGTGTTAATCAAGCAAAGTACACACTCCCACTCAAAACACAAAGTAAACGTTCACTCTCT"
        "CCTCTCACCTC"
    ),
    "col2a1b": (
        "GCACCGGGGGATCCTGGGAACCCGGGAGATCCTGCTGTACCAACGGGACCCTGAACACACACA"
        "CACACACACACACACACACACACACACACACACACACACACACATGCGATGAGCTGCTGATCT"
        "GCAAATAAAGACACCATTCACAGCGACTGAAGAAATGAAGGATCCTCAAACCCACCGGTGGAC"
        "CAGCACCGCCA"
    ),
}
COMBOS = [(w, s) for w in ("ihhb", "col2a1b") for s in ("pIGLET14a", "pIGLET24b")]

idx = int(os.environ.get("SLURM_ARRAY_TASK_ID", sys.argv[1] if len(sys.argv) > 1 else 0))
warm, site = COMBOS[idx]
seq = WARMSTARTS[warm]
assert len(seq) == 200, f"{warm} warm-start is {len(seq)} bp, expected 200"

out_dir = os.environ.get("AGENTICCRE_MULTISITE_OUT", ".")
os.makedirs(out_dir, exist_ok=True)
tag = f"{warm}_{site}"
csv_path = os.path.join(out_dir, f"ism_{tag}.csv")

print(f"[task {idx}] {tag}: min_gap ISM, 200bp, 100 iter, insertion_site={site}")

from agenticcre.sdk.tools.decima_tools import decima_optimize  # noqa: E402

res = decima_optimize(
    target_celltype="notochord",
    timepoint="16hpf",
    start_sequence=seq,
    insertion_site=site,          # bakes the safe-harbor flank into the Decima context
    objective_mode="min_gap",
    element_length=200,
    max_iterations=100,
    output_csv=csv_path,
    verbose=True,
)

T = float(res["target_mean"])
B = float(res["background_mean"])
eps = 1e-6
summary = {
    "tag": tag,
    "warmstart": warm,
    "insertion_site": site,
    "target_mean": T,
    "background_mean": B,
    "simple_gap": T - B,
    "log_gap": math.log(T + eps) - math.log(B + eps),
    "num_iterations": res["num_iterations"],
    "converged": res["converged"],
    "best_sequence": res["best_sequence"],
    "output_csv": res["output_csv"],
}
with open(os.path.join(out_dir, f"result_{tag}.json"), "w") as f:
    json.dump(summary, f, indent=2)

print(f"[task {idx}] DONE {tag}: T={T:.3f} B={B:.3f} "
      f"simple_gap={summary['simple_gap']:.3f} log_gap={summary['log_gap']:.3f}")
