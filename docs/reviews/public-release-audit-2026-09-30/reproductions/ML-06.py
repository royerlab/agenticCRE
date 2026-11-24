from pathlib import Path
import tempfile
from unittest.mock import patch
from agenticcre.sdk.slurm_executor import SLURMToolExecutor, JobState, JobStatus
from agenticcre.sdk.execution import SLURM_TOOL_CONFIGS
with tempfile.TemporaryDirectory() as d:
    ex=SLURMToolExecutor(output_dir=Path(d),runner_script=Path('/unused'))
    state=JobState(job_id='MOCK',tool_name='grelu_optimize',status=JobStatus.RUNNING,job_dir=Path(d))
    with patch('agenticcre.sdk.slurm_executor.time.time',side_effect=[0,14401]), patch.object(ex,'_check_job_status',return_value=JobStatus.RUNNING) as status, patch.object(ex,'cancel_job') as cancel:
        r=ex._wait_for_completion(state,Path(d))
        print(SLURM_TOOL_CONFIGS['grelu_optimize']['time'],ex.max_wait_time,r.status,status.called,cancel.called)
# 6:00:00,14400,TIMEOUT,False,False; no actual jobs submitted.

