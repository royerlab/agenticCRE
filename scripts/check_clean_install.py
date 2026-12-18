#!/usr/bin/env python3
"""Opt-in Linux and macOS wheel acceptance test with a fresh venv.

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
    import platform
    import sys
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
    expected = {'prediction': 9, 'optimization': 13, 'analysis': 17,
                'discovery': 20, 'synthesis': 5, 'mammalian': 4}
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
                    if name == 'prediction':
                        assert 'list_models' in names, names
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

    pyvenv_cfg = Path(sys.prefix, 'pyvenv.cfg').read_text().splitlines()
    system_site_packages = next(
        line.split('=', 1)[1].strip().lower() == 'true'
        for line in pyvenv_cfg
        if line.strip().lower().startswith('include-system-site-packages')
    )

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
                      'platform': {'system': platform.system(),
                                   'release': platform.release(),
                                   'machine': platform.machine()},
                      'runtime_python': sys.version.split()[0],
                      'runtime_executable': sys.executable,
                      'runtime_resolved_executable': str(Path(sys.executable).resolve()),
                      'runtime_prefix': sys.prefix,
                      'runtime_base_prefix': sys.base_prefix,
                      'runtime_system_site_packages': system_site_packages,
                      'torch_mps_available': getattr(torch.backends, 'mps', None) is not None
                          and torch.backends.mps.is_available(),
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


def absolute_directory(path: Path) -> Path:
    """Resolve an existing directory before subprocesses change their cwd."""
    return path.resolve(strict=True)


def read_logged_json(path: Path):
    """Read JSON payloads from a stage log that starts with command metadata."""
    lines = path.read_text().splitlines()
    for index, line in enumerate(lines):
        if line.lstrip().startswith(('[', '{')):
            try:
                return json.loads('\n'.join(lines[index:]))
            except json.JSONDecodeError:
                continue
    raise ValueError(f'no JSON payload found in {path}')


def torch_install_command(python: str, source: str) -> list[str]:
    if source == 'pytorch-cpu':
        return [python, '-m', 'pip', 'install', '--index-url',
                'https://download.pytorch.org/whl/cpu', '--extra-index-url',
                'https://pypi.org/simple', 'torch==2.6.0+cpu']
    if source == 'pypi':
        return [python, '-m', 'pip', 'install', 'torch==2.6.0']
    raise ValueError(f'unsupported torch source: {source}')


def make_outside_cwd() -> Path:
    """Use only a small empty directory on /tmp, outside any checkout."""
    return Path(tempfile.mkdtemp(prefix='agenticcre-clean-cwd-', dir='/tmp'))


def check_cli_startup(run, bin_dir: Path, path: str, version: str) -> None:
    """Check the README startup commands in the isolated environment."""
    cli = str(bin_dir / 'agenticcre')
    found = shutil.which('agenticcre', path=path)
    if found != cli:
        raise RuntimeError(f'Expected {cli} on PATH, found {found!r}')

    def capture(label, command):
        return run(label, command, timeout=30, capture=True)

    reported = capture('cli-version', [cli, '--version']).strip()
    if reported != f'AgenticCRE v{version}':
        raise RuntimeError(f'Expected installed version {version}, got {reported!r}')
    if 'Usage: agenticcre' not in capture('cli-help', [cli, '--help']):
        raise RuntimeError('Missing usage hint in cli-help.log')
    welcome = capture('cli-welcome', [cli])
    module = capture('module-welcome', [str(bin_dir / 'python'), '-m', 'agenticcre'])
    if 'agenticcre --help' not in welcome or welcome != module:
        raise RuntimeError('Missing or different welcome screens in cli-welcome.log and module-welcome.log')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wheel', type=Path, help='Built agenticcre wheel')
    parser.add_argument('--work-dir', type=Path, required=True,
                        help='Existing large scratch directory (a unique child is created)')
    parser.add_argument('--artifact-dir', type=Path,
                        help='Existing directory for logs and acceptance summary (defaults to work-dir)')
    parser.add_argument('--torch-source', choices=('pytorch-cpu', 'pypi'),
                        default='pytorch-cpu',
                        help='Install CPU-only torch from the PyTorch index (default) or PyPI')
    parser.add_argument('--keep', action='store_true', help='Keep the venv and logs')
    args = parser.parse_args()
    wheel = args.wheel.resolve(strict=True)
    if wheel.suffix != '.whl':
        parser.error('wheel must end in .whl')
    if not args.work_dir.is_dir():
        parser.error('--work-dir must be an existing directory')
    artifact_dir = args.artifact_dir or args.work_dir
    if not artifact_dir.is_dir():
        parser.error('--artifact-dir must be an existing directory')
    work_dir = absolute_directory(args.work_dir)
    artifact_dir = absolute_directory(artifact_dir)
    root = Path(tempfile.mkdtemp(prefix='agenticcre-clean-install-', dir=work_dir))
    if artifact_dir == work_dir:
        artifact_root = work_dir / (root.name + '-artifacts')
    else:
        artifact_root = artifact_dir / root.name
    artifact_root.mkdir()
    home = root / 'home'
    home.mkdir()
    outside = make_outside_cwd()
    environment = isolated_environment(root)
    (root / 'tmp').mkdir()
    venv_dir = root / 'venv'
    success = False

    def run(label, command, timeout=900, *, capture=False):
        log = artifact_root / (label + '.log')
        with log.open('w') as output:
            output.write('COMMAND: ' + json.dumps(command) + '\n')
            output.write('CWD: ' + str(outside) + '\n')
            output.flush()
            result = subprocess.run(command, cwd=outside, env=environment,
                                    stdout=subprocess.PIPE if capture else output,
                                    stderr=output if capture else subprocess.STDOUT,
                                    text=capture, stdin=subprocess.DEVNULL if capture else None,
                                    timeout=timeout, check=False)
            if capture:
                output.write(result.stdout)
        if result.returncode:
            raise RuntimeError(f'{label} failed (exit {result.returncode}); see {log}')
        print(f'{label}: ok', flush=True)
        return result.stdout

    try:
        venv.EnvBuilder(with_pip=True, system_site_packages=False).create(venv_dir)
        python = str(venv_dir / 'bin' / 'python')
        cli = str(venv_dir / 'bin' / 'agenticcre')
        run('upgrade-pip', [python, '-m', 'pip', 'install', '--upgrade', 'pip'])
        run('torch', torch_install_command(python, args.torch_source), timeout=1800)
        run('install-wheel', [python, '-m', 'pip', 'install', str(wheel)], timeout=1800)
        run('pip-check', [python, '-m', 'pip', 'check'])
        run('pip-list', [python, '-m', 'pip', 'list', '--format=json'])
        packages = read_logged_json(artifact_root / 'pip-list.log')
        version = next((p['version'] for p in packages if p['name'].lower() == 'agenticcre'), None)
        if version is None:
            raise RuntimeError('Missing AgenticCRE distribution in pip-list.log')
        check_cli_startup(run, venv_dir / 'bin', environment['PATH'], version)
        run('cli-fetch-list', [cli, 'fetch-data', '--list'])
        run('installed-smoke', [python, '-I', '-c', SMOKE], timeout=180)
        smoke = read_logged_json(artifact_root / 'installed-smoke.log')
        summary = {
            'wheel': wheel.name,
            'wheel_sha256': hashlib.sha256(wheel.read_bytes()).hexdigest(),
            'torch_source': args.torch_source,
            'driver_python': sys.version.split()[0],
            'driver_executable': str(Path(sys.executable).resolve()),
            'platform': {'system': __import__('platform').system(),
                         'release': __import__('platform').release(),
                         'machine': __import__('platform').machine(),
                         'architecture': __import__('platform').architecture()[0]},
            'driver_base_prefix': sys.base_prefix,
            'smoke': smoke,
            'installed_packages': packages,
        }
        summary_path = artifact_root / 'summary.json'
        summary_path.write_text(json.dumps(summary, indent=2) + '\n')
        print(f'Acceptance summary: {summary_path}', flush=True)
        print(json.dumps(smoke), flush=True)
        success = True
    finally:
        shutil.rmtree(outside)
        if args.keep or not success:
            print(f'Scratch: {root}', flush=True)
            print(f'Artifacts: {artifact_root}', flush=True)
        else:
            shutil.rmtree(root)


if __name__ == '__main__':
    main()
