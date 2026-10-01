"""A failed optimization must not change predictions in the cached oracle."""
from unittest.mock import patch

import pandas as pd
import pytest
import torch
from torch import nn

from tests.grelu_stub import ensure_grelu, is_stub
ensure_grelu()

from agenticcre.tools.grelu_tools import GReLUTools


class ToyOracle:
    def __init__(self):
        self.transform = nn.Identity()
        self.data_params = {"tasks": {"name": ["target", "background"]}}

    def add_transform(self, transform):
        self.transform = transform

    def reset_transform(self):
        self.transform = nn.Identity()

    def predict_on_seqs(self, sequences, device="cpu"):
        preds = torch.tensor([[[5.], [1.]]] * len(sequences))
        return self.transform(preds).numpy()


def tools_and_oracle():
    tools = GReLUTools(device="cpu")
    oracle = ToyOracle()
    tools._model = oracle
    tools._tasks_df = pd.DataFrame(oracle.data_params["tasks"])
    tools.config["seq_len"] = 4
    return tools, oracle


@pytest.mark.parametrize("failure", [RuntimeError("CUDA out of memory"), ValueError("invalid mutant"), KeyboardInterrupt()])
def test_failed_evolve_restores_predictions_and_original_exception(failure):
    tools, oracle = tools_and_oracle()
    before = tools.predict_activity("AAAA", celltypes=[0, 1])
    prior_transform = oracle.transform

    def failing_evolve(**kwargs):
        oracle.add_transform(nn.Flatten(start_dim=1))
        raise failure

    with patch("grelu.design.evolve", side_effect=failing_evolve):
        with pytest.raises(type(failure)) as raised:
            tools.optimize_sequence([0], start_sequence="AAAA", max_iterations=1, verbose=False)
    assert raised.value is failure
    assert oracle.transform is prior_transform
    assert tools.predict_activity("AAAA", celltypes=[0, 1]) == before


def test_success_restores_existing_transform_and_repredicts_full_track_axis(tmp_path):
    tools, oracle = tools_and_oracle()
    prior_transform = oracle.transform

    def successful_evolve(**kwargs):
        oracle.add_transform(nn.Flatten(start_dim=1))
        # Also cover versions that leave a transform attached after success.
        return pd.DataFrame([{"iter": 0, "seq": "AAAA", "prediction_score": 4.0}])

    with patch("grelu.design.evolve", side_effect=successful_evolve):
        result = tools.optimize_sequence([0], start_sequence="AAAA", max_iterations=0,
                                         output_csv=str(tmp_path / "history.csv"), verbose=False)
    assert oracle.transform is prior_transform
    assert result["target_mean_final"] == 5
    assert tools.predict_activity("AAAA")["total_tracks"] == 2


@pytest.mark.skipif(is_stub(), reason="exercises installed gReLU evolve rather than its constructor-only CI stand-in")
def test_real_evolve_failure_restores_cached_oracle(monkeypatch):
    tools, oracle = tools_and_oracle()
    original = oracle.transform
    before = tools.predict_activity("AAAA", celltypes=[0, 1])

    def fail_inference(*args, **kwargs):
        assert oracle.transform is not original  # Actual evolve installed Specificity.
        raise RuntimeError("synthetic inference failure")

    monkeypatch.setattr(oracle, "predict_on_dataset", fail_inference, raising=False)
    with pytest.raises(RuntimeError, match="synthetic inference failure"):
        tools.optimize_sequence([0], start_sequence="AAAA", max_iterations=1, verbose=False)
    assert oracle.transform is original
    assert tools.predict_activity("AAAA", celltypes=[0, 1]) == before
