import torch
from agenticcre.sdk.tools.grelu_tools import get_grelu_tools_instance, reset_grelu_tools_instances
reset_grelu_tools_instances()
t=get_grelu_tools_instance()
print('CUDA available',torch.cuda.is_available(),'chosen device',t.device)
# The installed grelu loader/predict_on_seqs uses this same .to(device):
try:
    torch.zeros(1).to(t.device)
except Exception as e:
    print(type(e).__name__,str(e))
# On CPU-only hosts: Cannot access accelerator device when none is available.

