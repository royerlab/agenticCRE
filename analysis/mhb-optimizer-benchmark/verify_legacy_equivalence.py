#!/usr/bin/env python3
"""Prove ``--scaffold legacy`` reproduces the pre-change run_optimizer.py exactly.

The three optimizers that existed before this change (FastSeqProp-STE,
FastSeqProp-Gumbel, Ledidi) are stochastic, so re-running one and comparing the
score would not settle anything. What CAN be settled exactly is the input: the
start sequence, the cargo, the locus, the scaffold, and every hyperparameter
handed to the optimizer.

This script imports ``git show HEAD:...:run_optimizer.py`` and the working-tree
version side by side, stubs the oracle so nothing touches a GPU, drives both
through ``main()``, and compares the recorded configuration fingerprints.

    python verify_legacy_equivalence.py [--rev HEAD]

Exit 0 means every legacy fingerprint matched.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

BENCH_REL = "analysis/mhb-optimizer-benchmark/run_optimizer.py"
OLD_METHODS = ["fastseqprop_ste", "fastseqprop_gumbel", "ledidi"]


class RecordingTools:
    """Stand-in for ZebrafishDecimaTools. Records what the driver asks of it."""

    log: dict = {}

    def __init__(self, **kwargs):
        RecordingTools.log["init"] = {
            k: (list(v) if isinstance(v, tuple) else v) for k, v in kwargs.items()
        }
        self.minimal_promoter_seq = ""
        self.chrom, self.tss_start = kwargs.get("tss_location", ("4", 29480218))
        self.tss_offset = kwargs.get("tss_offset", 163840)
        self.window_size = kwargs.get("window_size", 524288)
        self._oracle_calls = 0
        self.task_df = pd.DataFrame({
            "zebrafish_anatomy_ontology_class_fine":
                ["midbrain hindbrain boundary"] + [f"bg{i}" for i in range(24)],
            "timepoint": ["16hpf"] * 25,
        })

        class _M:
            def forward(self, x):
                return x
        self.model = _M()

    # --- accounting API the new driver uses ---
    @property
    def oracle_calls(self):
        return self._oracle_calls

    def reset_oracle_calls(self):
        self._oracle_calls = 0

    def _load_model(self):
        pass

    def filter_celltypes(self, target_celltype, timepoint="16hpf"):
        m = self.task_df["zebrafish_anatomy_ontology_class_fine"] == target_celltype
        return self.task_df[m], self.task_df[~m]

    def predict_activity(self, element_sequence, cargo_seq="", **kw):
        self._oracle_calls += 1
        return np.linspace(1.0, 0.2, len(self.task_df))

    def predict_activity_batch(self, element_sequences, cargo_seq="", **kw):
        self._oracle_calls += len(element_sequences)
        return np.tile(np.linspace(1.0, 0.2, len(self.task_df)),
                       (len(element_sequences), 1))

    def _compute_objective(self, preds, t_idx, b_idx, objective_mode="log_gap",
                           ratio_epsilon=0.1):
        t = float(np.asarray(preds)[t_idx].mean())
        b = float(np.asarray(preds)[b_idx].mean())
        return float(np.log(t + ratio_epsilon) - np.log(b + ratio_epsilon)), t, b

    # --- optimizer entry points: record and return a minimal result ---
    def _record(self, name, kwargs):
        entry = dict(kwargs)
        entry["_optimizer"] = name
        entry["_minimal_promoter_seq"] = self.minimal_promoter_seq
        entry["_tss_location"] = [self.chrom, self.tss_start]
        entry.pop("output_csv", None)          # path differs by design (outdir)
        RecordingTools.log["optimizer"] = entry

    def optimize_sequence_gradient(self, **kwargs):
        self._record("optimize_sequence_gradient", kwargs)
        return {"best_sequence": "A" * 200, "best_score": 0.0, "target_mean": 1.0,
                "background_mean": 0.5, "num_iterations": 51, "best_step": 40,
                "wall_time": 1.0}

    def optimize_sequence(self, **kwargs):
        self._record("optimize_sequence", kwargs)
        return {"best_sequence": "A" * 200, "best_score": 0.0, "history": None,
                "num_iterations": 1, "target_mean": 1.0, "background_mean": 0.5}


def _fake_ledidi_edit(**kwargs):
    entry = dict(kwargs)
    entry["_optimizer"] = "ledidi_edit"
    entry.pop("output_csv", None)
    RecordingTools.log["optimizer"] = entry
    return {"edited_sequence": "A" * 200, "num_edits": 7, "final_score": 0.0,
            "iterations": 38}


def _install_stubs():
    """Swap in the recording stubs. Returns a callable that puts them back.

    ALWAYS call the returned restorer in a finally block. These are module-level
    rebindings, so leaving them installed poisons every later import in the same
    interpreter (it broke tests/unit/test_fastseqprop.py once already).
    """
    import agenticcre.tools.zebrafish_decima_tools as z
    import agenticcre.sdk.tools.ledidi_tools as led
    original = (z.ZebrafishDecimaTools, led.ledidi_edit)
    z.ZebrafishDecimaTools = RecordingTools
    led.ledidi_edit = _fake_ledidi_edit

    def restore():
        z.ZebrafishDecimaTools, led.ledidi_edit = original

    return restore


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def fingerprint(mod, argv, outdir: Path) -> dict:
    RecordingTools.log = {}
    mod.main(argv + ["--outdir", str(outdir)])
    return json.loads(json.dumps(RecordingTools.log, default=str, sort_keys=True))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rev", default="HEAD", help="git revision to compare against")
    args = ap.parse_args(argv)

    tmp = Path(tempfile.mkdtemp(prefix="si3_legacy_"))
    old_dir = tmp / "old" / "analysis" / "mhb-optimizer-benchmark"
    old_dir.mkdir(parents=True)
    old_src = subprocess.run(
        ["git", "-C", str(REPO), "show", f"{args.rev}:{BENCH_REL}"],
        capture_output=True, text=True, check=True,
    ).stdout
    old_path = old_dir / "run_optimizer.py"
    old_path.write_text(old_src)

    restore = _install_stubs()
    old_mod = _load_module(old_path, "si3_old_run_optimizer")
    new_mod = _load_module(HERE / "run_optimizer.py", "si3_new_run_optimizer")

    ok = True
    try:
      for method in OLD_METHODS:
          old_fp = fingerprint(old_mod, ["--method", method], tmp / f"old_{method}")
          # No --scaffold and no --start-fasta: defaults must be the old behaviour.
          new_fp = fingerprint(new_mod, ["--method", method], tmp / f"new_{method}")
          same = old_fp == new_fp
          ok &= same
          print(f"{method:22s} {'IDENTICAL' if same else 'DIFFERS'}")
          if not same:
              for key in sorted(set(old_fp) | set(new_fp)):
                  o, n = old_fp.get(key), new_fp.get(key)
                  if o != n:
                      if isinstance(o, dict) and isinstance(n, dict):
                          for k in sorted(set(o) | set(n)):
                              if o.get(k) != n.get(k):
                                  print(f"   {key}.{k}: old={o.get(k)!r} new={n.get(k)!r}")
                      else:
                          print(f"   {key}: old={o!r} new={n!r}")
    finally:
        restore()

    print("\nLEGACY EQUIVALENCE:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
