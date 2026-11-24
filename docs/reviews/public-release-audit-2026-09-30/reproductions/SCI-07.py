# Run at the repository root. Only committed task metadata is read.
import json
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
from agenticcre.sdk.tools import decima_tools as dt
from agenticcre.design.temporal_objective import TemporalSpecificityObjective
df = pd.DataFrame.from_dict(json.loads(Path("data/task_to_celltype_mapping.json").read_text()), orient="index")
df.index = df.index.astype(int)
z = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
z.task_df = df.rename(columns={"celltype": "cell_type"})
z._load_model = lambda: None
z.predict_activity = lambda *a, **kw: np.ones(len(df))
objective = TemporalSpecificityObjective("blood cell", ["2dpf", "3dpf"])
print(objective.target_tasks_by_timepoint)  # {'2dpf': [146], '3dpf': [185]}
with patch.object(dt, "get_tools_instance", return_value=z):
    print(dt.decima_optimize("blood cell", start_sequence="ACGT"*50,
        temporal_pattern="increasing", timepoints=["2dpf", "3dpf"],
        max_iterations=1, verbose=False))
# error: No tasks found for ['blood cell'] at16hpf.
