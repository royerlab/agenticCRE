from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from agenticcre.sdk.slurm_executor import SLURMToolExecutor
with tempfile.TemporaryDirectory() as d:
    ex=SLURMToolExecutor(output_dir=Path(d),runner_script=Path('/unused'))
    with patch('agenticcre.sdk.slurm_executor.subprocess.run',return_value=SimpleNamespace(returncode=0,stdout='CANCELLED by 12345\n',stderr='')):
        print(ex._check_job_status('MOCK'))  # UNKNOWN, expected CANCELLED

