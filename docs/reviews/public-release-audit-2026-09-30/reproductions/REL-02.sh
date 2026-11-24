# Inspect requirements without executing a model:
python - <<'CHECK'
from importlib.metadata import requires
print(requires("agenticcre"))
import grelu.resources
from lightning import LightningModel
CHECK
# On a base-only install the gReLU import fails; the DanioDecima LightningModel
# import requires its separate, versioned implementation even with weights staged.
