#!/usr/bin/env python
"""Rebuild the discussion drafts from packaged inputs, then assemble the packet.

One failing item does not stop the others. Every item runs, the table at the end
reports each result, and the exit status is non-zero when any item failed.
"""
from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parent

def run(name,script,cwd):
    """Run one builder. Return None on success, else a short reason. Never raises."""
    print('Building',name,flush=True)
    try:
        code=subprocess.run([sys.executable,str(script)],cwd=cwd).returncode
    except OSError as error:
        print(f'  {name} did not start: {error}',flush=True)
        return f'did not start: {error}'
    if code:
        print(f'  {name} exited with status {code}',flush=True)
        return f'exit status {code}'
    return None

results=[(s.parent.name,run(s.parent.name,s,s.parent)) for s in sorted(root.glob('SI-*/build.py'))]
if any(why for _,why in results):
    # Assembling the packet now would reuse the stale pages of the failed items.
    results.append(('build_packet.py','skipped: an item above failed'))
else:
    results.append(('build_packet.py',run('build_packet.py',root/'build_packet.py',root)))
bad=[(name,why) for name,why in results if why]
width=max(len(name) for name,_ in results)
print('\nResult')
for name,why in results:
    status='PASS' if why is None else ('SKIP' if why.startswith('skipped') else 'FAIL')
    print(f'  {name:<{width}}  {status}'+('' if why is None else f'  {why}'))
print(f'{len(results)-len(bad)}/{len(results)} passed.')
if bad:
    print('Not passing: '+', '.join(name for name,_ in bad)+'  (reasons in the table above)')
    sys.exit(1)
