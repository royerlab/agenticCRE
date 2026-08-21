#!/usr/bin/env python3
"""Prove ``--scaffold legacy`` reproduces the pre-change behaviour exactly.

The three optimizers that existed before this change (FastSeqProp-STE,
FastSeqProp-Gumbel, Ledidi) are stochastic, so re-running one and comparing the
score would not settle anything. What CAN be settled exactly is the input: the
start sequence, the cargo, the locus, the scaffold, every hyperparameter handed
to the optimizer, and -- since the scaffold-aware fix -- the model input tensor
each gradient path builds.

Three checks, each against code loaded out of git rather than reimplemented:

1. **Driver configuration.** ``git show <rev>:...run_optimizer.py`` and the
   working-tree version are driven through ``main()`` against a stubbed oracle,
   and the recorded configuration fingerprints are compared.
2. **The FastSeqProp input tensor.** The old and new ``_build_gradient_input``
   are called on identical state with an empty minimal promoter, and the
   resulting ``(1, 5, W)`` tensors must be equal element for element.
3. **The Ledidi construct.** The old and new ``ledidi_edit`` are driven with a
   stubbed Ledidi optimizer that records the tensor it is handed, and the
   construct, the position lock, and the decoded element must all match.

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
import types
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

BENCH_REL = "analysis/mhb-optimizer-benchmark/run_optimizer.py"
ZDT_REL = "src/agenticcre/tools/zebrafish_decima_tools.py"
LEDIDI_REL = "src/agenticcre/sdk/tools/ledidi_tools.py"
OLD_METHODS = ["fastseqprop_ste", "fastseqprop_gumbel", "ledidi"]

# Keys the new driver adds to the ledidi_edit call. Each is listed with the value
# it MUST carry on --scaffold legacy; the check is that the new key is inert
# there, not that it is absent. Anything else that differs is a real difference.
INERT_NEW_KWARGS = {"minimal_promoter_seq": ""}


class RecordingTools:
    """Stand-in for ZebrafishDecimaTools. Records what the driver asks of it."""

    log: dict = {}
    last: "RecordingTools" = None
    # The real class, stashed by _install_stubs. The placement helpers below
    # delegate to it, so the driver's construct-identity gate exercises the real
    # implementation rather than a stub that would agree with anything.
    real_cls = None

    def __init__(self, **kwargs):
        # Record the DRIVER's own construction only. ledidi_edit resolves a
        # second instance through get_tools_instance(), which the new driver
        # pre-resolves so it can meter it; that construction is library-internal,
        # is identical on both revisions, and would otherwise overwrite the entry
        # this fingerprint is about. The locus handed to ledidi_edit is compared
        # separately, in log["optimizer"].
        RecordingTools.log.setdefault("init", {
            k: (list(v) if isinstance(v, tuple) else v) for k, v in kwargs.items()
        })
        RecordingTools.last = self
        self.minimal_promoter_seq = ""
        self.chrom, self.tss_start = kwargs.get("tss_location", ("4", 29480218))
        self.tss_offset = kwargs.get("tss_offset", 163840)
        self.window_size = kwargs.get("window_size", 524288)
        self._oracle_calls = 0
        import torch as _torch
        self.device = _torch.device("cpu")
        self._background = "ACGT" * (self.window_size // 4)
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

    def _get_full_sequence(self):
        return self._background

    # Delegate the placement helpers to the REAL class, so the new driver's
    # construct-identity gate is a genuine check here too.
    def _precompute_background(self, *a, **kw):
        return RecordingTools.real_cls._precompute_background(self, *a, **kw)

    def _build_gradient_input(self, *a, **kw):
        return RecordingTools.real_cls._build_gradient_input(self, *a, **kw)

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
    import hashlib

    from agenticcre.tools.zebrafish_decima_tools import (
        assemble_scaffolded_window, scaffold_layout,
    )

    entry = dict(kwargs)
    entry["_optimizer"] = "ledidi_edit"
    entry.pop("output_csv", None)
    RecordingTools.log["optimizer"] = entry

    # Report the placement the real ledidi_edit would report, so the driver's
    # construct-identity gate is exercised instead of skipped.
    tools = RecordingTools.last
    sequence = kwargs["sequence"]
    mp_seq = kwargs.get("minimal_promoter_seq") or ""
    cargo = kwargs.get("cargo_seq", "")
    element_start, _, _ = scaffold_layout(
        len(sequence), mp_seq, cargo, tools.tss_offset, tools.window_size)
    inserted, _ = assemble_scaffolded_window(
        tools._get_full_sequence(), sequence, mp_seq, cargo,
        tools.tss_offset, tools.window_size)
    placement = {
        "element_start": element_start,
        "element_bp": len(sequence),
        "minimal_promoter_bp": len(mp_seq),
        "cargo_bp": len(cargo),
        "tss_offset": tools.tss_offset,
        "window_size": tools.window_size,
        "locus": f"chr{tools.chrom}:{tools.tss_start}",
        "promoter_anchored": bool(mp_seq),
        "start_construct_sha256": hashlib.sha256(inserted.encode()).hexdigest(),
    }
    return {"edited_sequence": "A" * 200, "num_edits": 7, "final_score": 0.0,
            "iterations": 38, "placement": placement}


def _install_stubs():
    """Swap in the recording stubs. Returns a callable that puts them back.

    ALWAYS call the returned restorer in a finally block. These are module-level
    rebindings, so leaving them installed poisons every later import in the same
    interpreter (it broke tests/unit/test_fastseqprop.py once already).
    """
    import agenticcre.tools.zebrafish_decima_tools as z
    import agenticcre.sdk.tools.ledidi_tools as led
    import agenticcre.sdk.tools.decima_tools as dt
    original = (z.ZebrafishDecimaTools, led.ledidi_edit, dt.get_tools_instance)
    RecordingTools.real_cls = z.ZebrafishDecimaTools
    z.ZebrafishDecimaTools = RecordingTools
    led.ledidi_edit = _fake_ledidi_edit

    # run_ledidi pre-resolves the instance ledidi_edit will use, so the oracle-call
    # counter meters the same object. The real get_tools_instance calls paths.require()
    # for the Decima checkpoint and RAISES where none is configured, which is every CI
    # runner -- so without this stub the Ledidi arm cannot be exercised there at all.
    # Stubbing it is safe for what this test protects: the returned instance is only
    # metered, the driver's own construction already owns log["init"] via setdefault,
    # and the locus handed to ledidi_edit is recorded separately in log["optimizer"].
    dt.get_tools_instance = lambda *_a, **kw: RecordingTools(**kw)

    def restore():
        z.ZebrafishDecimaTools, led.ledidi_edit, dt.get_tools_instance = original

    return restore


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _checkout(rev: str, rel: str, dest: Path) -> Path:
    """Write ``<rev>:<rel>`` to ``dest`` and return the path."""
    src = subprocess.run(
        ["git", "-C", str(REPO), "show", f"{rev}:{rel}"],
        capture_output=True, text=True, check=True,
    ).stdout
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(src)
    return dest


def fingerprint(mod, argv, outdir: Path) -> dict:
    RecordingTools.log = {}
    mod.main(argv + ["--outdir", str(outdir)])
    return json.loads(json.dumps(RecordingTools.log, default=str, sort_keys=True))


def _reconcile_inert_kwargs(old_fp: dict, new_fp: dict) -> dict:
    """Drop the known-inert new kwargs from the new fingerprint, if inert.

    A new kwarg whose legacy value is what the old code already had is not a
    behaviour change. One whose value is anything else is, and stays in the diff.
    """
    new_fp = json.loads(json.dumps(new_fp))
    old_opt = old_fp.get("optimizer", {})
    new_opt = new_fp.get("optimizer", {})
    for key, legacy_value in INERT_NEW_KWARGS.items():
        if key in new_opt and key not in old_opt:
            if new_opt[key] == legacy_value:
                new_opt.pop(key)
                print(f"   (new kwarg {key}={legacy_value!r} is the legacy value; inert)")
    return new_fp


# ---------------------------------------------------------------------------
# 2. FastSeqProp: the model input tensor itself
# ---------------------------------------------------------------------------

W_SMALL = 4096
OFF_SMALL = 2048


def _mock_gradient_tools(cls, torch, element_len, background):
    """A minimal instance of ``cls`` good enough for ``_build_gradient_input``."""
    tools = cls.__new__(cls)
    tools.window_size = W_SMALL
    tools.tss_offset = OFF_SMALL
    tools.device = torch.device("cpu")
    tools.minimal_promoter_seq = ""
    tools.full_sequence = background
    tools._get_full_sequence = lambda: background
    return tools


def verify_gradient_input(rev: str, tmp: Path) -> bool:
    """Old vs new ``_build_gradient_input``, tensor equality, no minimal promoter.

    The old implementation placed element+cargo at ``tss_offset`` unconditionally.
    With an empty minimal promoter the new promoter-aware implementation must
    resolve to exactly that, or every published ``--scaffold legacy`` number
    becomes incomparable.
    """
    import torch

    old_path = _checkout(rev, ZDT_REL, tmp / "old_src" / "zebrafish_decima_tools.py")
    old_mod = _load_module(old_path, "si3_old_zdt")
    from agenticcre.tools import zebrafish_decima_tools as new_mod

    from grelu.sequence.format import strings_to_one_hot

    rng = np.random.RandomState(4242)
    background = "".join(rng.choice(list("ACGT"), W_SMALL))

    ok = True
    for element_len, cargo_len in ((200, 0), (200, 717), (48, 64)):
        element = "".join(rng.choice(list("ACGT"), element_len))
        cargo = "".join(rng.choice(list("ACGT"), cargo_len))
        onehot = strings_to_one_hot(element, add_batch_axis=False).float().unsqueeze(0)

        old_tools = _mock_gradient_tools(
            old_mod.ZebrafishDecimaTools, torch, element_len, background)
        new_tools = _mock_gradient_tools(
            new_mod.ZebrafishDecimaTools, torch, element_len, background)

        old_input = old_tools._build_gradient_input(onehot, cargo)
        new_input = new_tools._build_gradient_input(onehot, cargo)

        same = (old_input.shape == new_input.shape) and torch.equal(old_input, new_input)
        ok &= same
        label = f"element={element_len} cargo={cargo_len}"
        print(f"  _build_gradient_input  {label:26s} "
              f"{'IDENTICAL' if same else 'DIFFERS'}")
        if not same:
            print(f"     shapes old={tuple(old_input.shape)} new={tuple(new_input.shape)}")
            if old_input.shape == new_input.shape:
                diff = (old_input != new_input).nonzero()
                print(f"     {diff.shape[0]} differing entries, first at {diff[0].tolist()}")
    return bool(ok)


# ---------------------------------------------------------------------------
# 3. Ledidi: the construct, the lock, and the extraction
# ---------------------------------------------------------------------------

class _LedidiRecorder:
    """Stub for the ``ledidi`` package. Records what it is handed, edits nothing."""

    def __init__(self):
        self.seen = {}

    def ledidi(self, model, X, y_bar, **kwargs):
        self.seen["X_full"] = X.detach().clone()
        self.seen["initial_weights"] = kwargs.get("initial_weights").detach().clone()
        self.seen["kwargs"] = {
            k: v for k, v in kwargs.items()
            if k not in ("initial_weights", "device", "verbose")
        }
        # Flip one base inside whatever region the caller declared editable, so
        # the extraction offset is exercised rather than trivially satisfied.
        edited = X.detach().clone()
        free = (kwargs["initial_weights"][0].abs().sum(dim=0) == 0).nonzero().flatten()
        pos = int(free[0])
        col = edited[0, :, pos]
        cur = int(col.argmax())
        col.zero_()
        col[(cur + 1) % 4] = 1.0
        self.seen["flipped_position"] = pos
        return edited


def _fake_ledidi_tools(torch, background, window, tss_offset, n_tasks=6):
    """Fake ZebrafishDecimaTools for ledidi_edit. No checkpoint, no GPU."""

    class _Model(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.unused = torch.nn.Parameter(torch.zeros(1))

        def forward(self, x):
            return x[:, :4, :].mean(dim=2).sum(dim=1, keepdim=True).expand(-1, n_tasks)

    class _Tools:
        def __init__(self):
            self.tss_offset = tss_offset
            self.window_size = window
            self.chrom, self.tss_start = ("4", 29480218)
            self.minimal_promoter_seq = ""
            self.model = _Model()
            self.task_df = pd.DataFrame({
                "cell_type": ["mhb", "mhb"] + [f"bg{i}" for i in range(n_tasks - 2)],
                "timepoint": ["16hpf"] * n_tasks,
            })

        def _load_model(self):
            pass

        def _get_full_sequence(self):
            return background

        def filter_celltypes(self, target_celltype, timepoint="16hpf"):
            m = self.task_df["cell_type"] == "mhb"
            return self.task_df[m], self.task_df[~m]

        def predict_activity(self, element_sequence, cargo_seq="", **kw):
            return np.linspace(1.0, 0.2, n_tasks)

    return _Tools()


def _run_ledidi_edit(mod, torch, background, element, cargo, window, tss_offset):
    """Drive ``mod.ledidi_edit`` with stubs and return (result, recorder)."""
    recorder = _LedidiRecorder()
    fake_pkg = types.ModuleType("ledidi")
    fake_pkg.ledidi = recorder.ledidi
    fake_pkg.Ledidi = object
    sys.modules["ledidi"] = fake_pkg

    from agenticcre.sdk.tools import decima_tools as _dt
    tools = _fake_ledidi_tools(torch, background, window, tss_offset)
    orig_get = _dt.get_tools_instance
    _dt.get_tools_instance = lambda **kw: tools
    mod._ledidi_available = True
    try:
        result = mod.ledidi_edit(
            sequence=element,
            target_celltype="mhb",
            timepoint="16hpf",
            cargo_seq=cargo,
            max_iter=1,
            batch_size=1,
            objective_mode="log_gap",
            ratio_epsilon=0.1,
            verbose=False,
        )
    finally:
        _dt.get_tools_instance = orig_get
        sys.modules.pop("ledidi", None)
    return result, recorder


def verify_ledidi_construct(rev: str, tmp: Path) -> bool:
    """Old vs new ``ledidi_edit`` on an empty minimal promoter.

    Compares the construct handed to Ledidi, the position lock, the mask the
    wrapper registers, and the sequence read back out. The recorder flips a base
    inside the declared editable window, so an extraction offset that moved would
    show up as a different ``edited_sequence`` rather than passing quietly.
    """
    import torch

    old_path = _checkout(rev, LEDIDI_REL, tmp / "old_src" / "old_ledidi_tools.py")
    old_mod = _load_module(old_path, "si3_old_ledidi")
    from agenticcre.sdk.tools import ledidi_tools as new_mod

    rng = np.random.RandomState(99)
    background = "".join(rng.choice(list("ACGT"), W_SMALL))
    element = "".join(rng.choice(list("ACGT"), 200))
    cargo = "".join(rng.choice(list("ACGT"), 717))

    old_res, old_rec = _run_ledidi_edit(
        old_mod, torch, background, element, cargo, W_SMALL, OFF_SMALL)
    new_res, new_rec = _run_ledidi_edit(
        new_mod, torch, background, element, cargo, W_SMALL, OFF_SMALL)

    for res, name in ((old_res, "old"), (new_res, "new")):
        if "error" in res:
            print(f"  ledidi_edit ({name}) errored: {res['error']}")
            return False

    checks = {
        "construct handed to ledidi":
            torch.equal(old_rec.seen["X_full"], new_rec.seen["X_full"]),
        "position lock":
            torch.equal(old_rec.seen["initial_weights"], new_rec.seen["initial_weights"]),
        "ledidi kwargs":
            old_rec.seen["kwargs"] == new_rec.seen["kwargs"],
        "flipped position":
            old_rec.seen["flipped_position"] == new_rec.seen["flipped_position"],
        "edited sequence":
            old_res["edited_sequence"] == new_res["edited_sequence"],
        "edit count":
            old_res["num_edits"] == new_res["num_edits"],
    }
    # The mask the wrapper registers, compared directly.
    old_mask = old_mod._build_model_mask(W_SMALL, OFF_SMALL, 200, 717)
    new_mask = new_mod._build_model_mask(W_SMALL, OFF_SMALL, 200, 717)
    checks["wrapper mask"] = torch.equal(old_mask, new_mask)

    ok = True
    for label, same in checks.items():
        ok &= bool(same)
        print(f"  ledidi_edit  {label:28s} {'IDENTICAL' if same else 'DIFFERS'}")
    if not checks["edited sequence"]:
        print(f"     old={old_res['edited_sequence'][:40]}...")
        print(f"     new={new_res['edited_sequence'][:40]}...")
    return bool(ok)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    # NOT "HEAD": once the fix is committed, HEAD IS the fix and the harness
    # compares each file with itself, passing while proving nothing.
    ap.add_argument("--rev", default="a70f13b",
                    help="git revision to compare against (pre-scaffold-fix)")
    args = ap.parse_args(argv)

    tmp = Path(tempfile.mkdtemp(prefix="si3_legacy_"))
    old_dir = tmp / "old" / "analysis" / "mhb-optimizer-benchmark"
    old_dir.mkdir(parents=True)
    old_path = _checkout(args.rev, BENCH_REL, old_dir / "run_optimizer.py")

    # --- 1. driver configuration -------------------------------------------
    print("1. driver configuration (run_optimizer.py main())")
    restore = _install_stubs()
    old_mod = _load_module(old_path, "si3_old_run_optimizer")
    new_mod = _load_module(HERE / "run_optimizer.py", "si3_new_run_optimizer")

    config_ok = True
    try:
        for method in OLD_METHODS:
            old_fp = fingerprint(old_mod, ["--method", method], tmp / f"old_{method}")
            # No --scaffold and no --start-fasta: defaults must be the old behaviour.
            new_fp = fingerprint(new_mod, ["--method", method], tmp / f"new_{method}")
            new_fp = _reconcile_inert_kwargs(old_fp, new_fp)
            same = old_fp == new_fp
            config_ok &= same
            print(f"  {method:22s} {'IDENTICAL' if same else 'DIFFERS'}")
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

    # --- 2. FastSeqProp model input ----------------------------------------
    print("\n2. FastSeqProp model input tensor (_build_gradient_input)")
    grad_ok = verify_gradient_input(args.rev, tmp)

    # --- 3. Ledidi construct ------------------------------------------------
    print("\n3. Ledidi construct, lock and extraction (ledidi_edit)")
    ledidi_ok = verify_ledidi_construct(args.rev, tmp)

    ok = config_ok and grad_ok and ledidi_ok
    print("\n  driver configuration :", "PASS" if config_ok else "FAIL")
    print("  gradient input       :", "PASS" if grad_ok else "FAIL")
    print("  ledidi construct     :", "PASS" if ledidi_ok else "FAIL")
    print("\nLEGACY EQUIVALENCE:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
