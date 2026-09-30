#!/usr/bin/env python
"""Rebuild the discussion drafts from packaged inputs, then assemble the packet."""
from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parent
for script in sorted(root.glob('SI-*/build.py')):
    print('Building',script.parent.name,flush=True)
    subprocess.run([sys.executable,str(script)],cwd=script.parent,check=True)
subprocess.run([sys.executable,str(root/'build_packet.py')],cwd=root,check=True)
