"""Ledidi sees the same imported reporter in gradient and hard-score calls."""

import hashlib
import math
import sys
from types import SimpleNamespace

import pandas as pd
import pytest

from agenticcre.construct import build_scaffold, load_reporter_cassette
from agenticcre.sdk.tools import decima_tools, ledidi_tools
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools, assemble_scaffolded_window
from tests.grelu_stub import ensure_grelu


@pytest.fixture
def cassette(tmp_path):
    reporter = build_scaffold(fp_name="mCherry", leader="AACCT", include_polya=True)
    # Use a reverse-strand polyA, and clip the cassette out of a larger record.
    rev_polya = reporter.utr.sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]
    sequence = ("AA" + "CCCC" + "TG" + reporter.minimal_promoter_seq
                + reporter.leader + reporter.fp.sequence + "GG" + rev_polya)
    path = tmp_path / "reporter.fa"
    path.write_text(">clipped reporter\nTGA" + sequence + "CAT\n")
    return load_reporter_cassette(path, "6-9", "pIGLET24b",
                                 cassette_interval=f"4-{len(sequence) + 3}")


@pytest.mark.parametrize("objective", [None, "log_gap"], ids=["default_simple", "log_gap"])
def test_differentiable_and_hard_scored_windows_match(cassette, monkeypatch, objective):
    torch = pytest.importorskip("torch")
    ensure_grelu()
    from grelu.sequence.format import strings_to_one_hot

    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(ledidi_tools, "_check_ledidi_available", lambda: True)

    class Oracle(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.seen = []

        def forward(self, x):
            x = x.reshape(-1, 5, 2048)
            self.seen.append(x.detach().clone())
            target = x[:, 0, :].sum(dim=-1) / 10
            return torch.stack((target, torch.ones_like(target)), dim=1)

    class Tools(ZebrafishDecimaTools):
        def __init__(self):
            self.chrom, self.tss_start = cassette.chromosome, cassette.site_position
            self.genome = cassette.assembly
            self.task_df = pd.DataFrame({"cell_type": ["target", "bg"], "timepoint": ["16hpf"] * 2})
            self.model = Oracle()
            self.device = "cpu"
            self.window_size, self.tss_offset, self._oracle_calls = 2048, 512, 0
            self.minimal_promoter_seq = "UNRELATED_INSTANCE_PROMOTER"

        def _load_model(self):
            pass

        def _get_full_sequence(self):
            return "N" * self.window_size

        def filter_celltypes(self, target_celltype, timepoint):
            return self.task_df.iloc[:1], self.task_df.iloc[1:]

    tools = Tools()
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda insertion_site: tools)
    before = cassette.element
    after = "A" + before[1:]

    def edit(model, x, y_bar, **options):
        assert tuple(x.shape) == (1, 4, len(before))
        assert options["initial_weights"] is None
        x = x.clone().requires_grad_(True)
        (-model(x)).sum().backward()
        target = tools.model.seen[-1][0, 0].sum().item() / 10
        expected_gradient = 0.1 / (target + 0.1) if objective == "log_gap" else 0.1
        assert torch.allclose(x.grad[:, 0], torch.full_like(x[:, 0], expected_gradient))
        edited = strings_to_one_hot(after, add_batch_axis=True)
        assert options["input_loss"](edited, x).item() == 2
        model(edited)
        return edited, {"total_loss": [0.0]}

    monkeypatch.setitem(sys.modules, "ledidi", SimpleNamespace(ledidi=edit, Ledidi=object))
    result = ledidi_tools.ledidi_optimize(
        "target", _reporter_cassette=cassette.to_env(), objective_mode=objective, verbose=False
    )
    assert cassette.metadata["polya_strand"] == "-"
    assert (result["best_sequence"], result["objective_mode"]) == (after, objective or "simple")
    assert result["checkpoint_provenance"] == {"source": "unavailable"}
    assert result["num_edits"] == 1
    assert result["reporter_cassette"] == cassette.metadata
    if objective == "log_gap":
        assert result["ratio_epsilon"] == 0.1
        initial_target = tools.model.seen[0][0, 0].sum().item() / 10
        assert result["start_score"] == pytest.approx(math.log(initial_target + 0.1) - math.log(1.1))
        assert result["best_score"] == pytest.approx(
            math.log(result["target_mean"] + 0.1) - math.log(result["background_mean"] + 0.1)
        )
    else:
        assert result["best_score"] == pytest.approx(result["target_mean"] - result["background_mean"])
        assert result["best_score"] - result["start_score"] == pytest.approx(0.1, abs=1e-5)
    expected_cassette = cassette.sequence[:2] + after + cassette.sequence[6:]
    assert result["optimized_cassette_sequence"] == expected_cassette
    assert result["optimized_cassette_sha256"] == hashlib.sha256(expected_cassette.encode()).hexdigest()
    assert len(tools.model.seen) == 4
    for x, element in zip(tools.model.seen, [before, before, after, after]):
        args = cassette.prediction_args(element)
        seq, mask = assemble_scaffolded_window(
            tools._get_full_sequence(), args["element_sequence"], args["minimal_promoter_seq"],
            args["cargo_seq"], tools.tss_offset, tools.window_size,
        )
        assert torch.equal(x[0, :4], strings_to_one_hot(seq))
        assert torch.equal(x[0, 4], torch.as_tensor(mask))


@pytest.mark.parametrize(("args", "match"), [
    ({"start_sequence": "CCCA"}, "start"),
    ({"start_sequence": "C"}, "4 A/C/G/T"),
    ({"element_length": 200}, "element_length"),
    ({"n_restarts": 2}, "one Ledidi start"),
    ({"seed": 12}, "one Ledidi start"),
    ({"objective_mode": "target_only"}, "Choose simple or log_gap"),
    ({"objective_mode": "log_gap", "ratio_epsilon": 0.01}, "ratio_epsilon is fixed"),
    ({"insertion_site": "pIGLET14a"}, "insertion site"),
    ({"cargo_seq": ""}, "promoter, cargo"),
    ({"minimal_promoter_seq": ""}, "promoter, cargo"),
])
def test_overrides_fail_before_model_access(cassette, args, match):
    with pytest.raises(ValueError, match=match):
        ledidi_tools.ledidi_optimize("target", _reporter_cassette=cassette.to_env(), **args)
