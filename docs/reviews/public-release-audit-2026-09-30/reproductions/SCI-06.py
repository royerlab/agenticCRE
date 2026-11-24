# Run from the repository with its CPU test/model dependencies installed.
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
z = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
z._load_model = lambda: None  # no checkpoint, GPU or model forward
z.optimize_sequence("ACGT"*4, "myotome", temporal_pattern="pulse",
    timepoints=["16hpf", "19hpf", "24hpf"], peak_timepoint="19hpf",
    max_iterations=1, verbose=False)
# ValueError: PULSE pattern requires peak_timepoint to be specified.
