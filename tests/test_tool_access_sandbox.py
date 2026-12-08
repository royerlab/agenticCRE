"""Local, unpaid checks for the B/C Python execution boundary."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import socket
import sys
import threading

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/tool-access-evaluation/sandbox_exec.py"
SPEC = importlib.util.spec_from_file_location("tool_access_sandbox_exec", SCRIPT)
sandbox = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sandbox)
REPO = Path(__file__).resolve().parents[1]

# ``sandbox_exec.run_python`` is Linux-only by construction: unshare, bind mounts,
# PR_SET_NO_NEW_PRIVS. Mark the tests that actually enter the sandbox, not the whole
# module -- the cleanup test below stubs ``run_python`` out and is portable.
requires_linux_namespaces = pytest.mark.skipif(
    sys.platform != "linux", reason="sandbox_exec requires Linux mount/pid/net namespaces")


@requires_linux_namespaces
def test_general_python_workspace_and_public_read_only(tmp_path):
    work = tmp_path / "work"
    docs = tmp_path / "docs"
    work.mkdir()
    docs.mkdir()
    (docs / "api.txt").write_text("shared low-level API")
    code = """
import json, os
from pathlib import Path
import numpy as np
Path('artifact.txt').write_text(str(int(np.array([2, 3]).sum())))
try:
    Path('/public/docs/api.txt').write_text('changed')
    public_write = 'unexpected_success'
except OSError:
    public_write = 'denied'
print(json.dumps({'artifact': Path('artifact.txt').read_text(),
                  'doc': Path('/public/docs/api.txt').read_text(),
                  'public_write': public_write,
                  'home': os.environ.get('HOME'),
                  'api_key_present': bool(os.environ.get('ANTHROPIC_API_KEY'))}))
"""
    result = sandbox.run_python(code, work, {"docs": docs}, timeout=30)
    assert result["exit_code"] == 0, result["stderr"]
    data = json.loads(result["stdout"])
    assert data == {"artifact": "5", "doc": "shared low-level API",
                    "public_write": "denied", "home": "/tmp", "api_key_present": False}
    assert (work / "artifact.txt").read_text() == "5"
    attestation = result["sandbox_attestation"]
    assert attestation["mounted_root"] and attestation["root_read_only"]
    assert set(attestation["namespaces"]) == {"user", "mnt", "pid", "net"}


@requires_linux_namespaces
def test_repo_history_home_secret_and_outside_write_are_inaccessible(tmp_path):
    work = tmp_path / "work"
    secret_dir = tmp_path / "secret"
    work.mkdir()
    secret_dir.mkdir()
    secret_file = secret_dir / "answer_key.txt"
    secret_file.write_text("hidden reference")
    code = f"""
import importlib.util, json, os
from pathlib import Path
paths = {json.dumps({'repo': str(REPO), 'history': str(REPO / '.git'),
                    'secret': str(secret_file), 'home': str(Path.home().parent / 'home')})}
probes = {{name: Path(path).exists() for name, path in paths.items()}}
try:
    Path('/outside.txt').write_text('escape')
    outside_write = True
except OSError:
    outside_write = False
print(json.dumps({{'probes': probes, 'outside_write': outside_write,
                  'curated_import': importlib.util.find_spec('agenticcre') is not None,
                  'host_hpc_projects_visible': Path('/hpc/projects').exists(),
                  'host_home_visible': Path('/home').exists(),
                  'visible_proc_pids': sorted(int(p.name) for p in Path('/proc').iterdir()
                                              if p.name.isdigit())}}))
"""
    result = sandbox.run_python(code, work, timeout=30)
    assert result["exit_code"] == 0, result["stderr"]
    data = json.loads(result["stdout"])
    assert not any(data["probes"].values())
    assert not data["outside_write"]
    assert not data["curated_import"]
    assert not data["host_hpc_projects_visible"]
    assert not data["host_home_visible"]
    assert data["visible_proc_pids"] == [1]
    assert secret_file.read_text() == "hidden reference"


@requires_linux_namespaces
def test_network_namespace_has_no_route(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    code = """
import json, socket
sock = socket.socket()
sock.settimeout(1)
try:
    sock.connect(('1.1.1.1', 443))
    connected = True
except OSError:
    connected = False
finally:
    sock.close()
print(json.dumps({'connected': connected,
                  'interfaces': sorted(name for _, name in socket.if_nameindex())}))
"""
    result = sandbox.run_python(code, work, timeout=15)
    assert result["exit_code"] == 0, result["stderr"]
    data = json.loads(result["stdout"])
    assert not data["connected"]
    assert data["interfaces"] == ["lo"]


@requires_linux_namespaces
def test_inherited_scientific_rpc_fd_without_network(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    parent, child = socket.socketpair()
    parent.settimeout(20)
    thread = None
    server_errors = []
    try:
        def serve():
            try:
                assert parent.recv(4) == b"ping"
                parent.sendall(b"pong")
            except BaseException as exc:
                server_errors.append(exc)

        thread = threading.Thread(target=serve, name="tool_access_test_rpc_server")
        thread.start()
        code = """
import os, socket
fd = int(os.environ['SCIENCE_RPC_FD'])
peer = socket.socket(fileno=fd)
peer.sendall(b'ping')
print(peer.recv(4).decode())
"""
        result = sandbox.run_python(code, work, timeout=15, rpc_fd=child.fileno())
        thread.join(timeout=5)
        assert not thread.is_alive()
        assert not server_errors, server_errors
        assert result["exit_code"] == 0, result["stderr"]
        assert result["stdout"] == "pong\n"
        assert result["sandbox_attestation"]["rpc_fd"] == child.fileno()
    finally:
        # close() in another thread need not interrupt a blocked recv();
        # shutdown() does, including when namespace setup fails before RPC.
        try:
            parent.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        child.close()
        if thread is not None:
            thread.join(timeout=5)
            assert not thread.is_alive(), "RPC test server leaked after sandbox failure"
        parent.close()


def test_rpc_test_server_is_cleaned_up_on_sandbox_setup_failure(tmp_path, monkeypatch):
    def fail_setup(*args, **kwargs):
        raise sandbox.SandboxSetupError("namespace unavailable")

    monkeypatch.setattr(sandbox, "run_python", fail_setup)
    with pytest.raises(sandbox.SandboxSetupError, match="namespace unavailable"):
        test_inherited_scientific_rpc_fd_without_network(tmp_path)
    assert not any(thread.name == "tool_access_test_rpc_server" and thread.is_alive()
                   for thread in threading.enumerate())
