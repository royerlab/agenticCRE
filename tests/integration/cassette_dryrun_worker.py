"""Local MCP worker for the cassette agent acceptance test.

The normal scoring and optimizer handlers run against a two-head CPU fixture.
Only this test entry point installs the fixture. No production checkpoint,
reference genome, atlas, scheduler or analysis service is contacted.
"""

import importlib
import os
import sys
from contextlib import ExitStack
from unittest.mock import patch


def make_tools(cassette):
    import pandas as pd
    import torch

    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    anchor = len(cassette.sequence) + 32
    stop = anchor - len(cassette.promoter_seq) - len(cassette.fixed_suffix)
    start = stop - len(cassette.element)

    class FixtureModel(torch.nn.Module):
        def forward(self, x):
            # Decima predict passes (channels, length), while Ledidi passes a batch.
            windows = x.reshape(-1, 5, x.shape[-1])
            target = 1.0 + 0.25 * windows[:, 0, start:stop].sum(dim=1)
            return torch.stack((target, torch.ones_like(target)), dim=1).unsqueeze(-1)

    class FixtureTools(ZebrafishDecimaTools):
        @property
        def checkpoint_provenance(self):
            return {"source": "simulated", "name": "cassette_agent_cpu_fixture"}

        def __init__(self):
            self.model = FixtureModel()
            self.device = "cpu"
            self.genome = cassette.assembly
            self.chrom = cassette.chromosome
            self.tss_start = cassette.site_position
            self.tss_offset = anchor
            self.window_size = 2 * anchor
            self.minimal_promoter_seq = ""
            self._oracle_calls = 0
            self.task_df = pd.DataFrame(
                {"cell_type": ["notochord", "background"], "timepoint": ["16hpf", "16hpf"]}
            )

        def _load_model(self):
            pass

        def _get_full_sequence(self):
            return "T" * self.window_size

    torch.set_num_threads(1)
    torch.manual_seed(42)
    return FixtureTools()


def main(name):
    os.environ.update({
        "CUDA_VISIBLE_DEVICES": "",
        "AGENTICCRE_EXECUTION_MODE": "direct",
        "AGENTICCRE_ZEBRAFISH_CHECKPOINT": "zebrahub",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
    })
    from agenticcre.construct.reporter_import import reporter_cassette_from_env
    from agenticcre.mcp.server_factory import create_sdk_mcp_server
    from agenticcre.mcp.server_runner import run_server

    supported = {
        "prediction": [
            "predict_activity", "filter_celltypes", "list_celltypes",
            "decima_predict", "decima_filter_tasks", "decima_list_celltypes",
        ],
        "optimization": [
            "ledidi_optimize", "decima_optimize", "decima_optimize_seeds",
            "decima_optimize_seeds_wait", "optimize_sequence",
        ],
        "synthesis": ["read_session_report", "write_session_report", "record_step"],
    }
    if name not in supported:
        raise ValueError(f"Unsupported cassette dry-run server {name!r}")
    cassette = reporter_cassette_from_env()
    if cassette is None:
        raise ValueError("The cassette dry-run worker requires the validated reporter snapshot.")
    module = importlib.import_module(f"agenticcre.mcp.{name}_server")
    tools = [getattr(module, f"{tool}_mcp") for tool in supported[name]]
    with ExitStack() as fixtures:
        def server():
            return create_sdk_mcp_server(name, tools=tools)

        fixtures.enter_context(patch.object(module, f"create_{name}_server", server))
        if name in {"prediction", "optimization"}:
            from agenticcre.sdk.tools import decima_tools

            oracle = make_tools(cassette)

            def get_fixture(insertion_site=None):
                if insertion_site not in (None, cassette.insertion_site):
                    raise ValueError("The requested site differs from the fixture cassette.")
                return oracle

            fixtures.enter_context(patch.object(decima_tools, "get_tools_instance", get_fixture))
        if name == "prediction":
            fixtures.enter_context(patch.object(
                module, "_get_grelu", side_effect=ValueError("Only the cassette test oracle is available.")
            ))
        run_server(name)


if __name__ == "__main__":
    main(sys.argv[1])
