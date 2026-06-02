"""Parser-only tests for the standalone CREsted CLI (no Keras / no env)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

_CLI = Path(__file__).resolve().parents[3] / "scripts" / "crested" / "crested_cli.py"


def _load_cli():
    spec = importlib.util.spec_from_file_location("crested_cli", _CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_parser_predict_subcommand():
    cli = _load_cli()
    parser = cli.build_parser()
    ns = parser.parse_args(["predict", "--sequence", "ACGT", "--celltypes", "a", "b"])
    assert ns.command == "predict"
    assert ns.sequence == "ACGT"
    assert ns.celltypes == ["a", "b"]


def test_parser_design_subcommand():
    cli = _load_cli()
    parser = cli.build_parser()
    ns = parser.parse_args(["design", "--target-celltype", "neuron_24hpf", "--n-sequences", "3"])
    assert ns.command == "design"
    assert ns.target_celltype == "neuron_24hpf"
    assert ns.n_sequences == 3


def test_parser_design_objective_and_offtargets():
    cli = _load_cli()
    ns = cli.build_parser().parse_args(
        ["design", "--target-celltype", "hpf14:Midbrain", "--objective", "log_gap",
         "--off-target-celltypes", "hpf4:YSL", "hpf4:EVL"]
    )
    assert ns.objective == "log_gap"
    assert ns.off_target_celltypes == ["hpf4:YSL", "hpf4:EVL"]
