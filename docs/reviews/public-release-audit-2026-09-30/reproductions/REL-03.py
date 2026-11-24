import json
from unittest.mock import patch, MagicMock
from agenticcre.cli.main import _run_dry_run
from agenticcre.sdk.client import AgenticCREClient
import agenticcre.sdk.execution as ex
from agenticcre.sdk.result import DesignResult
calls=[]
def fake_design(self,goal,max_turns):
 calls.append({'execution_mode':self.execution_mode})
 self._execute_tool('decima_predict',{'sequence':'ACGT'*63})
 return DesignResult()
def trap_execute(self,**kwargs):
 calls.append({'slurm_execute_intercepted':kwargs['tool_name']})
 return {'error':'intercepted audit call; no job submitted'}
with patch('agenticcre.sdk.client.get_backend_from_model',return_value=MagicMock()), \
 patch.object(AgenticCREClient,'design',fake_design), \
 patch.object(ex,'detect_node_type',return_value=ex.NodeType.LOGIN), \
 patch.object(ex,'is_slurm_available',return_value=True), \
 patch('agenticcre.sdk.slurm_executor.SLURMToolExecutor.execute',trap_execute):
 _run_dry_run('audit routing only','zebrafish','claude-opus-4-6',1,None,False,use_ui=False)
print(json.dumps(calls,indent=2))
assert any('slurm_execute_intercepted' in c for c in calls)

