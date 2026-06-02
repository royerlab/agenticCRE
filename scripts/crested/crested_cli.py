#!/usr/bin/env python
"""Standalone CREsted (DeepZebraFish) predict + design CLI.

OPTIONAL / PHASE 2 / ISOLATED. Run only inside the `crested` conda env:

    conda activate crested
    export KERAS_BACKEND=torch
    export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
    python scripts/crested/crested_cli.py list --contains neuron
    python scripts/crested/crested_cli.py predict --sequence ACGT... --celltypes neuron_24hpf
    python scripts/crested/crested_cli.py design  --target-celltype neuron_24hpf --n-sequences 3

This demonstrates Phase 1 (predict + in-silico-evolution design) end-to-end
WITHOUT any agent involvement.
"""
from __future__ import annotations

import argparse
import json
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CREsted DeepZebraFish predict/design CLI")
    parser.add_argument("--model-name", default="DeepZebraFish")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="list output classes")
    p_list.add_argument("--contains", default=None)
    p_list.add_argument("--max-rows", type=int, default=200)

    p_pred = sub.add_parser("predict", help="predict accessibility for a sequence")
    p_pred.add_argument("--sequence", required=True)
    p_pred.add_argument("--celltypes", nargs="*", default=None)
    p_pred.add_argument("--batch-size", type=int, default=128)

    p_des = sub.add_parser("design", help="design enhancers via in-silico evolution")
    p_des.add_argument("--target-celltype", required=True)
    p_des.add_argument("--n-sequences", type=int, default=1)
    p_des.add_argument("--n-mutations", type=int, default=10)
    p_des.add_argument("--objective", choices=["target", "simple_gap", "log_gap"], default="target")
    p_des.add_argument("--off-target-celltypes", nargs="*", default=None)

    return parser


def main(argv=None) -> int:
    ns = build_parser().parse_args(argv)
    # Import here so `build_parser` (and the unit test) never touch Keras.
    from agenticcre.sdk.tools import crested_tools

    if ns.command == "list":
        out = crested_tools.crested_list_celltypes(
            contains=ns.contains, model_name=ns.model_name, max_rows=ns.max_rows
        )
    elif ns.command == "predict":
        out = crested_tools.crested_predict(
            ns.sequence, celltypes=ns.celltypes, model_name=ns.model_name,
            batch_size=ns.batch_size,
        )
    elif ns.command == "design":
        out = crested_tools.crested_design(
            ns.target_celltype, n_sequences=ns.n_sequences,
            n_mutations=ns.n_mutations, model_name=ns.model_name,
            objective=ns.objective, off_target_celltypes=ns.off_target_celltypes,
        )
    else:  # pragma: no cover - argparse enforces required subcommand
        return 2

    json.dump(out, sys.stdout, indent=2, default=str)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
