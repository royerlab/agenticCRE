#!/usr/bin/env python3
"""Opt-in Linux wheel acceptance test with a fresh, dependency-complete venv.

Example::

    python -m build --wheel --outdir /large/scratch/dist
    python scripts/check_clean_install.py /large/scratch/dist/agenticcre-*.whl \
        --work-dir /large/scratch

The work directory must have room for PyTorch, Scanpy, and their dependencies.
No model weights, external data, GPU, SLURM, or LLM credentials are used.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import venv


SMOKE = textwrap.dedent('''
    import asyncio
    import importlib.metadata as metadata
    import json
    from importlib.resources import files
    from pathlib import Path

    import agenticcre
    import torch
    from agenticcre.mcp import create_all_servers
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from agenticcre.model_runtime import (ModelRuntimeUnavailable,
                                          require_daniodecima_class,
                                          require_grelu_resources)

    site = Path(__import__('sys').prefix).resolve()
    package = Path(agenticcre.__file__).resolve()
    assert package.is_relative_to(site), package
    resources = files('agenticcre').joinpath('_resources')
    for name in ('configs/constructs.yaml', 'data/fluorescent_proteins.fa',
                 'data/task_to_celltype_mapping.json'):
        resource = Path(str(resources.joinpath(name))).resolve()
        assert resource.is_relative_to(site) and resource.is_file(), resource
    assert not torch.cuda.is_available()
    assert torch.version.cuda is None, torch.version.cuda

    servers = create_all_servers()
    expected = {'prediction': 8, 'optimization': 13, 'analysis': 17,
                'discovery': 17, 'synthesis': 5, 'mammalian': 4}
    assert set(servers) == set(expected), set(servers)
    for name, config in servers.items():
        assert config['name'] == name
        assert config['instance'] is not None

    async def protocol_smoke():
        inventories = {}
        for name in sorted(expected):
            params = StdioServerParameters(command=__import__('sys').executable,
                                           args=['-I', '-m', 'agenticcre.mcp.server_runner', name])
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    initialized = await asyncio.wait_for(session.initialize(), timeout=30)
                    assert initialized.capabilities.tools is not None, name
                    listing = await asyncio.wait_for(session.list_tools(), timeout=30)
                    names = [tool.name for tool in listing.tools]
                    assert len(names) == expected[name], (name, names)
                    assert len(names) == len(set(names)), (name, names)
                    inventories[name] = names
                    if name == 'analysis':
                        assert 'pareto_rank' in names, names
                        result = await asyncio.wait_for(session.call_tool(
                            'pareto_rank', {'population': [
                                {'seq_id': 'smoke', 'target_mean': 0.8,
                                 'background_mean': 0.1}]}), timeout=30)
                        wire = result.model_dump(by_alias=True)
                        assert wire['isError'] is False, wire
                        bodies = [json.loads(block['text']) for block in wire['content']
                                  if block['type'] == 'text']
                        assert len(bodies) == 1, bodies
                        body = bodies[0]
                        assert body['n_total'] == 1 and body['n_above_floor'] == 1, body
                        assert body['ranked'][0]['seq_id'] == 'smoke', body
                        assert body['picks'] == {
                            'max_activity': 'smoke', 'max_log_gap': 'smoke',
                            'max_simple_gap': 'smoke'}, body
        return inventories
    inventories = asyncio.run(protocol_smoke())

    for check, needle in ((require_grelu_resources, 'gReLU model runtime'),
                          (lambda: require_daniodecima_class(None), 'DanioDecima')):
        try:
            check()
        except ModelRuntimeUnavailable as exc:
            assert needle in str(exc), str(exc)
        else:
            raise AssertionError(f'{needle} unexpectedly available in base wheel')

    print(json.dumps({'package': str(package),
                      'agenticcre': metadata.version('agenticcre'),
                      'torch': torch.__version__,
                      'servers': {name: len(tools) for name, tools in inventories.items()},
                      'safe_mcp_call': 'analysis.pareto_rank over stdio',
                      'optional_runtimes': 'actionable unavailable errors'}))
''')


def isolated_environment(root: Path) -> dict[str, str]:
    """Keep only connection settings needed for public package downloads."""
    environment = {
        key: os.environ[key] for key in ('SSL_CERT_FILE',
                                         'REQUESTS_CA_BUNDLE', 'HTTPS_PROXY', 'HTTP_PROXY',
                                         'NO_PROXY') if key in os.environ
    }
    environment.update(PATH=str(root / 'venv' / 'bin') + ':/usr/bin:/bin',
                       HOME=str(root / 'home'), XDG_CACHE_HOME=str(root / 'cache'),
                       TMPDIR=str(root / 'tmp'), PIP_CONFIG_FILE=os.devnull,
                       PIP_NO_CACHE_DIR='1', PIP_DISABLE_PIP_VERSION_CHECK='1',
                       PYTHONNOUSERSITE='1', HF_HUB_OFFLINE='1')
    return environment


def make_outside_cwd() -> Path:
    """Use only a small empty directory on /tmp, outside any checkout."""
    return Path(tempfile.mkdtemp(prefix='agenticcre-clean-cwd-', dir='/tmp'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wheel', type=Path, help='Built agenticcre wheel')
    parser.add_argument('--work-dir', type=Path, required=True,
                        help='Existing large scratch directory (a unique child is created)')
    parser.add_argument('--keep', action='store_true', help='Keep the venv and logs')
    args = parser.parse_args()
    wheel = args.wheel.resolve(strict=True)
    if wheel.suffix != '.whl':
        parser.error('wheel must end in .whl')
    if not args.work_dir.is_dir():
        parser.error('--work-dir must be an existing directory')
    root = Path(tempfile.mkdtemp(prefix='agenticcre-clean-install-', dir=args.work_dir))
    home = root / 'home'
    home.mkdir()
    outside = make_outside_cwd()
    environment = isolated_environment(root)
    (root / 'tmp').mkdir()
    venv_dir = root / 'venv'
    success = False

    def run(label, command, timeout=900):
        log = root / (label + '.log')
        with log.open('w') as output:
            result = subprocess.run(command, cwd=outside, env=environment,
                                    stdout=output, stderr=subprocess.STDOUT,
                                    timeout=timeout, check=False)
        if result.returncode:
            raise RuntimeError(f'{label} failed (exit {result.returncode}); see {log}')
        print(f'{label}: ok', flush=True)

    try:
        venv.EnvBuilder(with_pip=True, system_site_packages=False).create(venv_dir)
        python = str(venv_dir / 'bin' / 'python')
        cli = str(venv_dir / 'bin' / 'agenticcre')
        run('upgrade-pip', [python, '-m', 'pip', 'install', '--upgrade', 'pip'])
        run('cpu-torch', [python, '-m', 'pip', 'install', '--index-url',
                          'https://download.pytorch.org/whl/cpu', '--extra-index-url',
                          'https://pypi.org/simple', 'torch==2.6.0+cpu'],
            timeout=1800)
        run('install-wheel', [python, '-m', 'pip', 'install', str(wheel)], timeout=1800)
        run('pip-check', [python, '-m', 'pip', 'check'])
        run('pip-list', [python, '-m', 'pip', 'list', '--format=json'])
        run('cli-help', [cli, '--help'])
        run('cli-fetch-list', [cli, 'fetch-data', '--list'])
        run('installed-smoke', [python, '-I', '-c', SMOKE], timeout=180)
        smoke = json.loads((root / 'installed-smoke.log').read_text().strip().splitlines()[-1])
        summary = {
            'wheel': wheel.name,
            'wheel_sha256': hashlib.sha256(wheel.read_bytes()).hexdigest(),
            'driver_python': sys.version.split()[0],
            'base_prefix': sys.base_prefix,
            'smoke': smoke,
            'installed_packages': json.loads((root / 'pip-list.log').read_text()),
        }
        summary_path = args.work_dir / (root.name + '.summary.json')
        summary_path.write_text(json.dumps(summary, indent=2) + '\n')
        print(f'Acceptance summary: {summary_path}', flush=True)
        print(json.dumps(smoke), flush=True)
        success = True
    finally:
        shutil.rmtree(outside)
        if args.keep or not success:
            print(f'Artifacts: {root}', flush=True)
        else:
            shutil.rmtree(root)


if __name__ == '__main__':
    main()
