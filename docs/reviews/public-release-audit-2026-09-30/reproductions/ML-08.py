from pathlib import Path
import tempfile,json
from unittest.mock import patch
from agenticcre.sdk.slurm_executor import SLURMToolExecutor, JobState, JobStatus
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    (root/'output.json').write_text(json.dumps({'error':'No track matches celltype query BAD','tool_name':'grelu_optimize'}))
    ex=SLURMToolExecutor(output_dir=root,runner_script=Path('/unused'))
    state=JobState(job_id='MOCK',tool_name='grelu_optimize',status=JobStatus.FAILED,job_dir=root)
    with patch.object(ex,'_submit_job',return_value=state),patch.object(ex,'_wait_for_completion',return_value=state):
        print(ex.execute('grelu_optimize',{'target_celltype':'BAD'}))
# Actual error becomes 'SLURM job failed: Unknown error'. No job submitted.

