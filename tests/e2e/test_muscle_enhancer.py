"""
End-to-end test for muscle enhancer design.

This test runs the full agent workflow with real GPU and Claude API.
It should be run as a SLURM job with GPU access.

Run locally (requires GPU):
    TEST_MODE=full pytest tests/e2e/test_muscle_enhancer.py -v

Run via SLURM:
    sbatch tests/run_e2e_slurm.sh
"""

import pytest
import sys
import os
from pathlib import Path

# Add source to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))


@pytest.mark.e2e
@pytest.mark.gpu
@pytest.mark.slow
class TestMuscleEnhancerDesign:
    """End-to-end tests for muscle enhancer design workflow."""

    @pytest.fixture(autouse=True)
    def check_environment(self):
        """Ensure we have necessary resources for E2E tests."""
        # Check for API key
        if not os.environ.get("ANTHROPIC_API_KEY"):
            pytest.skip("ANTHROPIC_API_KEY not set")

        # Check for GPU (basic check)
        try:
            import torch
            if not torch.cuda.is_available():
                pytest.skip("CUDA not available")
        except ImportError:
            pytest.skip("PyTorch not installed")

    def test_design_myotome_enhancer_16hpf(self):
        """
        Design a myotome-specific enhancer at 16hpf.

        This is the canonical test case for the agenticCRE system.
        Expected runtime: 10-30 minutes depending on GPU and optimization iterations.
        """
        from agenticcre.sdk import AgenticCREClient

        client = AgenticCREClient(
            organism="zebrafish",
            verbose=True,
            execution_mode="direct",  # Run directly on GPU
        )

        result = client.design(
            "Design a muscle-specific enhancer targeting myotome cells at 16hpf. "
            "Optimize for high specificity, avoiding brain and heart expression.",
            max_turns=15,
        )

        # Basic success checks
        assert result.success is True, f"Design failed: {result.error_message}"
        assert result.designed_sequence is not None, "No sequence designed"
        assert len(result.designed_sequence) >= 200, "Sequence too short"

        # Quality checks
        assert result.scores.get("specificity", 0) > 0.3, \
            f"Specificity too low: {result.scores.get('specificity')}"

        # Check that tools were called
        tool_names = [tc.get("tool_name") for tc in result.tool_calls]
        assert "decima_filter_tasks" in tool_names, "Filter tasks not called"
        assert "decima_optimize" in tool_names, "Optimize not called"

        # Check reasoning trace
        assert result.reasoning is not None, "No reasoning trace"
        assert len(result.reasoning.steps) >= 2, "Too few reasoning steps"

        # Print summary for manual inspection
        print("\n" + "=" * 70)
        print("E2E TEST RESULTS")
        print("=" * 70)
        print(result.summary())
        print("\n" + result.reasoning.summary())

    def test_design_with_validation(self):
        """
        Design and validate an enhancer.

        This test includes the validation step to verify the designed sequence.
        """
        from agenticcre.sdk import AgenticCREClient

        client = AgenticCREClient(
            organism="zebrafish",
            verbose=True,
            execution_mode="direct",
        )

        result = client.design(
            "Design a muscle-specific enhancer for myotome at 16hpf, "
            "then validate the design by predicting its activity across all cell types.",
            max_turns=20,
        )

        assert result.success is True
        assert result.designed_sequence is not None

        # Check that validation prediction was done
        tool_names = [tc.get("tool_name") for tc in result.tool_calls]
        predict_calls = [tc for tc in result.tool_calls if tc.get("tool_name") == "decima_predict"]
        assert len(predict_calls) >= 1, "Validation prediction not performed"

    def test_list_celltypes_basic(self):
        """
        Test basic cell type listing (quick sanity check).

        This is a fast CPU-only operation to verify basic connectivity.
        """
        from agenticcre.sdk import AgenticCREClient

        client = AgenticCREClient(
            organism="zebrafish",
            verbose=False,
            execution_mode="direct",
        )

        celltypes = client.list_celltypes(timepoint="16hpf")

        assert isinstance(celltypes, list), "Expected list of cell types"
        assert len(celltypes) > 0, "No cell types returned"
        assert any("myotome" in ct.lower() for ct in celltypes), \
            "Expected myotome in cell types"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
