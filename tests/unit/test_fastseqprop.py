"""
Unit tests for FastSeqProp gradient-based optimizer.

Tests the gradient optimization infrastructure without requiring GPU or
real Decima model. All tests are mock-based (TEST_MODE=fast compatible).
"""

import pytest
import numpy as np
import torch
import torch.nn.functional as F
from unittest.mock import MagicMock, patch, PropertyMock
import pandas as pd

# These tests exercise ZebrafishDecimaTools, which imports the heavy, conda-only
# gReLU package (not in the pip [dev] extras). A module-level importorskip here
# hid this file from every CI run, so the stand-in supplies the few pure helpers
# the code path reaches. A gReLu env still gets the real package.
from tests.grelu_stub import ensure_grelu

ensure_grelu()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_task_df():
    """Create a minimal task dataframe for testing."""
    tasks = []
    # 2 target tasks (MHB at 16hpf)
    for i in range(2):
        tasks.append({
            'cell_type': 'midbrain hindbrain boundary',
            'timepoint': '16hpf',
        })
    # 5 background tasks (other celltypes at 16hpf)
    for ct in ['myotome', 'neural crest', 'adaxial cell', 'epidermal', 'notochord']:
        tasks.append({
            'cell_type': ct,
            'timepoint': '16hpf',
        })
    return pd.DataFrame(tasks)


@pytest.fixture
def mock_tools(mock_task_df):
    """Create a ZebrafishDecimaTools instance with mocked model."""
    with patch(
        'agenticcre.tools.zebrafish_decima_tools.ZebrafishDecimaTools._load_model'
    ):
        from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

        tools = ZebrafishDecimaTools(
            checkpoint_dir='/fake/path',
            genome='GRCz11',
            tss_location=('4', 29480218),
            device='cpu'
        )

        # Set up mock model
        tools.model = MagicMock()
        tools.task_df = mock_task_df
        tools.data_params = {'tasks': mock_task_df.to_dict('records')}
        tools.device = torch.device('cpu')
        tools.full_sequence = 'A' * 524288  # Fake genome

        return tools


# ---------------------------------------------------------------------------
# Tests: _build_gradient_input
# ---------------------------------------------------------------------------

class TestBuildGradientInput:
    """Tests for _build_gradient_input() helper."""

    @pytest.mark.unit
    def test_output_shape(self, mock_tools):
        """Output shape should be (batch, 5, 524288)."""
        # Mock the genomic background loading
        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            element = torch.randn(1, 4, 200)
            result = mock_tools._build_gradient_input(element, cargo_seq='')

            assert result.shape == (1, 5, 524288)

    @pytest.mark.unit
    def test_output_shape_with_cargo(self, mock_tools):
        """Output shape with cargo should still be (batch, 5, 524288)."""
        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            element = torch.randn(1, 4, 200)
            cargo = 'ATCG' * 25  # 100bp cargo
            result = mock_tools._build_gradient_input(element, cargo_seq=cargo)

            assert result.shape == (1, 5, 524288)

    @pytest.mark.unit
    def test_mask_channel_placement(self, mock_tools):
        """Mask channel should be 1 at element+cargo positions, 0 elsewhere."""
        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            elem_len = 200
            cargo = 'ATCG' * 25  # 100bp
            element = torch.randn(1, 4, elem_len)
            result = mock_tools._build_gradient_input(element, cargo_seq=cargo)

            mask = result[0, 4, :]  # 5th channel = mask
            tss_offset = mock_tools.tss_offset

            # Mask should be 1 in element+cargo region
            assert mask[tss_offset:tss_offset + elem_len + len(cargo)].sum() == elem_len + len(cargo)

            # Mask should be 0 outside
            assert mask[:tss_offset].sum() == 0
            assert mask[tss_offset + elem_len + len(cargo):].sum() == 0

    @pytest.mark.unit
    def test_mask_channel_no_cargo(self, mock_tools):
        """Mask channel without cargo covers only element region."""
        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            elem_len = 200
            element = torch.randn(1, 4, elem_len)
            result = mock_tools._build_gradient_input(element, cargo_seq='')

            mask = result[0, 4, :]
            tss_offset = mock_tools.tss_offset

            assert mask[tss_offset:tss_offset + elem_len].sum() == elem_len
            assert mask.sum() == elem_len

    @pytest.mark.unit
    def test_element_region_is_differentiable(self, mock_tools):
        """The element region should carry gradients."""
        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            element = torch.randn(1, 4, 200, requires_grad=True)
            result = mock_tools._build_gradient_input(element, cargo_seq='')

            # Sum the element region and backprop
            tss = mock_tools.tss_offset
            loss = result[0, :4, tss:tss + 200].sum()
            loss.backward()

            assert element.grad is not None
            assert element.grad.abs().sum() > 0

    @pytest.mark.unit
    def test_background_is_frozen(self, mock_tools):
        """Background regions should NOT carry gradients."""
        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            element = torch.randn(1, 4, 200, requires_grad=True)
            result = mock_tools._build_gradient_input(element, cargo_seq='')

            # Sum a background region and backprop
            loss = result[0, :4, :100].sum()  # Upstream background
            loss.backward()

            # Element grad should be None or zero (background loss doesn't affect element)
            if element.grad is not None:
                assert element.grad.abs().sum() == 0


# ---------------------------------------------------------------------------
# Tests: _compute_gradient_objective
# ---------------------------------------------------------------------------

class TestComputeGradientObjective:
    """Tests for _compute_gradient_objective() helper."""

    @pytest.mark.unit
    def test_simple_objective_sign(self):
        """Simple objective should be negative when target > background."""
        from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

        with patch.object(ZebrafishDecimaTools, '_load_model'):
            tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)

            predictions = torch.tensor([5.0, 4.0, 1.0, 1.5, 0.5, 1.0, 2.0])
            target_idx = np.array([0, 1])
            bg_idx = np.array([2, 3, 4, 5, 6])

            loss = tools._compute_gradient_objective(
                predictions, target_idx, bg_idx, "simple"
            )

            # target_mean = 4.5, bg_mean = 1.2 → loss = -(4.5 - 1.2) = -3.3
            assert loss.item() < 0

    @pytest.mark.unit
    def test_log_gap_objective_sign(self):
        """Log-gap objective should be negative when target > background."""
        from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

        tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)

        predictions = torch.tensor([5.0, 4.0, 1.0, 1.5, 0.5, 1.0, 2.0])
        target_idx = np.array([0, 1])
        bg_idx = np.array([2, 3, 4, 5, 6])

        loss = tools._compute_gradient_objective(
            predictions, target_idx, bg_idx, "log_gap", ratio_epsilon=0.01
        )

        assert loss.item() < 0

    @pytest.mark.unit
    def test_min_gap_objective_sign(self):
        """Min-gap objective should be negative when target > worst off-target."""
        from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

        tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)

        predictions = torch.tensor([5.0, 4.0, 1.0, 1.5, 0.5, 1.0, 2.0])
        target_idx = np.array([0, 1])
        bg_idx = np.array([2, 3, 4, 5, 6])

        loss = tools._compute_gradient_objective(
            predictions, target_idx, bg_idx, "min_gap",
            min_gap_top_k=1, lambda_offtarget=1.0
        )

        # target_mean = 4.5, worst bg = 2.0 → loss = -(4.5 - 2.0) = -2.5
        assert loss.item() < 0

    @pytest.mark.unit
    def test_objective_is_differentiable(self):
        """Objective should produce gradients."""
        from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

        tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)

        predictions = torch.tensor(
            [5.0, 4.0, 1.0, 1.5, 0.5, 1.0, 2.0], requires_grad=True
        )
        target_idx = np.array([0, 1])
        bg_idx = np.array([2, 3, 4, 5, 6])

        for mode in ["simple", "log_gap", "min_gap"]:
            predictions.grad = None
            loss = tools._compute_gradient_objective(
                predictions, target_idx, bg_idx, mode,
                ratio_epsilon=0.01, min_gap_top_k=1, lambda_offtarget=1.0
            )
            loss.backward()

            assert predictions.grad is not None, f"No gradient for mode={mode}"
            assert predictions.grad.abs().sum() > 0, f"Zero gradient for mode={mode}"

    @pytest.mark.unit
    def test_unknown_mode_raises(self):
        """Unknown objective mode should raise ValueError."""
        from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

        tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)

        predictions = torch.tensor([1.0, 2.0, 3.0])
        with pytest.raises(ValueError, match="Unsupported gradient objective"):
            tools._compute_gradient_objective(
                predictions, np.array([0]), np.array([1, 2]), "invalid_mode"
            )

    @pytest.mark.unit
    def test_simple_vs_log_gap_ordering(self):
        """Both objectives should agree on which direction is better."""
        from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

        tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)

        # Good case: target >> background
        good_preds = torch.tensor([5.0, 4.0, 0.5, 0.5, 0.5])
        # Bad case: target ≈ background
        bad_preds = torch.tensor([2.0, 2.0, 1.8, 1.8, 1.8])

        target_idx = np.array([0, 1])
        bg_idx = np.array([2, 3, 4])

        for mode in ["simple", "log_gap"]:
            good_loss = tools._compute_gradient_objective(
                good_preds, target_idx, bg_idx, mode, ratio_epsilon=0.01
            )
            bad_loss = tools._compute_gradient_objective(
                bad_preds, target_idx, bg_idx, mode, ratio_epsilon=0.01
            )
            # Good case should have lower loss (more negative)
            assert good_loss.item() < bad_loss.item(), (
                f"mode={mode}: good_loss={good_loss.item():.4f} >= bad_loss={bad_loss.item():.4f}"
            )


# ---------------------------------------------------------------------------
# Tests: STE gradient flow
# ---------------------------------------------------------------------------

class TestSTEGradientFlow:
    """Tests for straight-through estimator mechanics."""

    @pytest.mark.unit
    def test_ste_forward_is_discrete(self):
        """STE forward pass should produce one-hot sequences."""
        logits = torch.randn(4, 200)
        soft = torch.softmax(logits, dim=0)
        hard = F.one_hot(soft.argmax(dim=0), 4).T.float()
        ste = hard.detach() + soft - soft.detach()

        # Each position should have exactly one 1 and three 0s in forward
        assert torch.allclose(ste.sum(dim=0), torch.ones(200))
        # Values should be approximately 0 or 1 (float precision)
        vals = ste.detach().numpy().flatten()
        assert np.allclose(vals, np.round(vals), atol=1e-5)

    @pytest.mark.unit
    def test_ste_backward_has_gradients(self):
        """STE backward pass should produce non-zero gradients for logits."""
        logits = torch.randn(4, 200, requires_grad=True)

        soft = torch.softmax(logits, dim=0)
        hard = F.one_hot(soft.argmax(dim=0), 4).T.float()
        ste = hard.detach() + soft - soft.detach()

        # Simulate a loss
        loss = ste[0, :].sum()  # sum of first base at all positions
        loss.backward()

        assert logits.grad is not None
        assert logits.grad.abs().sum() > 0

    @pytest.mark.unit
    def test_logit_normalization(self):
        """Logit normalization should center and scale per-position."""
        logits = torch.tensor([
            [10.0, 0.0, 0.0],
            [0.0, 10.0, 0.0],
            [0.0, 0.0, 10.0],
            [0.0, 0.0, 0.0],
        ])  # (4, 3) - 3 positions, peaked at different bases

        normed = (logits - logits.mean(dim=0, keepdim=True)) / (
            logits.std(dim=0, keepdim=True) + 1e-8
        )

        # Each position should have mean ≈ 0
        pos_means = normed.mean(dim=0)
        assert torch.allclose(pos_means, torch.zeros(3), atol=1e-5)

        # Each position should have std ≈ 1
        pos_stds = normed.std(dim=0)
        assert torch.allclose(pos_stds, torch.ones(3), atol=0.1)


# ---------------------------------------------------------------------------
# Tests: Temperature annealing
# ---------------------------------------------------------------------------

class TestTemperatureAnnealing:
    """Tests for temperature annealing schedule."""

    @pytest.mark.unit
    def test_temperature_decreases(self):
        """Temperature should decrease monotonically with annealing."""
        temp = 1.0
        anneal = 0.995
        temps = [temp]
        for _ in range(100):
            temp *= anneal
            temps.append(temp)

        for i in range(1, len(temps)):
            assert temps[i] < temps[i - 1]

    @pytest.mark.unit
    def test_annealing_approaches_zero(self):
        """After many steps, temperature should be near zero."""
        temp = 1.0
        for _ in range(1000):
            temp *= 0.995
        assert temp < 0.01

    @pytest.mark.unit
    def test_lower_temperature_gives_sharper_softmax(self):
        """Lower temperature should make softmax more peaked."""
        logits = torch.tensor([2.0, 0.0, 0.0, 0.0])

        soft_high = torch.softmax(logits / 1.0, dim=0)
        soft_low = torch.softmax(logits / 0.1, dim=0)

        # Low temp should have higher max probability
        assert soft_low.max() > soft_high.max()
        # Low temp entropy should be lower
        entropy_high = -(soft_high * torch.log(soft_high + 1e-10)).sum()
        entropy_low = -(soft_low * torch.log(soft_low + 1e-10)).sum()
        assert entropy_low < entropy_high


# ---------------------------------------------------------------------------
# Tests: optimize_sequence_gradient (integration with mocks)
# ---------------------------------------------------------------------------

class TestOptimizeSequenceGradient:
    """Integration tests for the full optimization loop with mocked model."""

    @pytest.mark.unit
    def test_returns_expected_keys(self, mock_tools):
        """Result dict should contain all expected keys."""
        # Mock model forward to return tensor of correct shape
        n_tasks = len(mock_tools.task_df)

        def mock_forward(x):
            return torch.randn(1, n_tasks)

        mock_tools.model.forward = mock_forward
        mock_tools.model.train = MagicMock()
        mock_tools.model.eval = MagicMock()
        mock_tools.model.parameters = MagicMock(return_value=iter([]))

        # Mock predict_activity for hard eval
        mock_tools.predict_activity = MagicMock(
            return_value=np.random.randn(n_tasks)
        )

        # Mock genome loading
        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            result = mock_tools.optimize_sequence_gradient(
                start_sequence='ATCG' * 50,  # 200bp
                target_celltype='midbrain hindbrain boundary',
                timepoint='16hpf',
                max_iterations=20,
                eval_every=10,
                verbose=False,
            )

        expected_keys = {
            'best_sequence', 'best_score', 'best_step', 'final_sequence',
            'history', 'num_iterations', 'target_mean', 'background_mean',
            'objective_mode', 'method', 'wall_time',
        }
        assert set(result.keys()) == expected_keys

    @pytest.mark.unit
    def test_method_is_fastseqprop(self, mock_tools):
        """Method field should be 'fastseqprop'."""
        n_tasks = len(mock_tools.task_df)

        mock_tools.model.forward = lambda x: torch.randn(1, n_tasks)
        mock_tools.model.train = MagicMock()
        mock_tools.model.eval = MagicMock()
        mock_tools.model.parameters = MagicMock(return_value=iter([]))
        mock_tools.predict_activity = MagicMock(
            return_value=np.random.randn(n_tasks)
        )

        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            result = mock_tools.optimize_sequence_gradient(
                start_sequence='ATCG' * 50,
                target_celltype='midbrain hindbrain boundary',
                max_iterations=10,
                eval_every=10,
                verbose=False,
            )

        assert result['method'] == 'fastseqprop'

    @pytest.mark.unit
    def test_output_sequence_is_valid_dna(self, mock_tools):
        """Output sequence should be valid DNA of correct length."""
        n_tasks = len(mock_tools.task_df)

        mock_tools.model.forward = lambda x: torch.randn(1, n_tasks)
        mock_tools.model.train = MagicMock()
        mock_tools.model.eval = MagicMock()
        mock_tools.model.parameters = MagicMock(return_value=iter([]))
        mock_tools.predict_activity = MagicMock(
            return_value=np.random.randn(n_tasks)
        )

        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            result = mock_tools.optimize_sequence_gradient(
                start_sequence='ATCG' * 50,
                target_celltype='midbrain hindbrain boundary',
                max_iterations=10,
                eval_every=10,
                verbose=False,
            )

        seq = result['best_sequence']
        assert len(seq) == 200
        assert set(seq).issubset({'A', 'C', 'G', 'T'})

    @pytest.mark.unit
    def test_history_dataframe(self, mock_tools):
        """History should be a DataFrame with expected columns."""
        n_tasks = len(mock_tools.task_df)

        mock_tools.model.forward = lambda x: torch.randn(1, n_tasks)
        mock_tools.model.train = MagicMock()
        mock_tools.model.eval = MagicMock()
        mock_tools.model.parameters = MagicMock(return_value=iter([]))
        mock_tools.predict_activity = MagicMock(
            return_value=np.random.randn(n_tasks)
        )

        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            result = mock_tools.optimize_sequence_gradient(
                start_sequence='ATCG' * 50,
                target_celltype='midbrain hindbrain boundary',
                max_iterations=30,
                eval_every=10,
                verbose=False,
            )

        hist = result['history']
        assert isinstance(hist, pd.DataFrame)
        assert len(hist) > 0
        expected_cols = {
            'step', 'loss', 'hard_score', 'target_mean',
            'background_mean', 'temperature', 'n_edits', 'sequence',
            'time_elapsed',
        }
        assert expected_cols.issubset(set(hist.columns))

    @pytest.mark.unit
    def test_csv_output(self, mock_tools, tmp_path):
        """CSV output should be written when output_csv is specified."""
        n_tasks = len(mock_tools.task_df)

        mock_tools.model.forward = lambda x: torch.randn(1, n_tasks)
        mock_tools.model.train = MagicMock()
        mock_tools.model.eval = MagicMock()
        mock_tools.model.parameters = MagicMock(return_value=iter([]))
        mock_tools.predict_activity = MagicMock(
            return_value=np.random.randn(n_tasks)
        )

        csv_path = tmp_path / "test_trajectory.csv"

        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            mock_tools.optimize_sequence_gradient(
                start_sequence='ATCG' * 50,
                target_celltype='midbrain hindbrain boundary',
                max_iterations=10,
                eval_every=10,
                verbose=False,
                output_csv=str(csv_path),
            )

        assert csv_path.exists()
        df = pd.read_csv(csv_path)
        assert len(df) > 0

    @pytest.mark.unit
    def test_invalid_celltype_raises(self, mock_tools):
        """Invalid cell type should raise ValueError."""
        with patch.object(mock_tools, '_get_full_sequence', return_value='A' * 524288):
            with pytest.raises(ValueError, match="No tasks found"):
                mock_tools.optimize_sequence_gradient(
                    start_sequence='ATCG' * 50,
                    target_celltype='nonexistent_celltype',
                    max_iterations=10,
                    verbose=False,
                )
