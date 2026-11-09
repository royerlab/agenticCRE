#!/usr/bin/env python3
"""Run untrusted comparison-arm Python inside a small Linux mount namespace.

The supervisor remains outside the sandbox.  It may give both arms the same
scientific RPC socket through ``rpc_fd``; model credentials and reference
answers are never copied into the child environment or filesystem.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
from typing import Mapping


MS_RDONLY = 1
MS_NOSUID = 2
MS_NODEV = 4
MS_BIND = 4096
MS_REMOUNT = 32
MS_PRIVATE = 1 << 18
MS_REC = 16384
PR_SET_NO_NEW_PRIVS = 38
LIBC = ctypes.CDLL(None, use_errno=True)


class SandboxSetupError(RuntimeError):
    """The child did not enter the required isolation boundary."""


def _mount(source: str | None, target: Path, fs_type: str | None = None,
           flags: int = 0, data: str | None = None) -> None:
    def c(value: str | None):
        return None if value is None else os.fsencode(value)

    result = LIBC.mount(c(source), c(str(target)), c(fs_type), flags, c(data))
    if result != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(target))


def _bind(source: Path, destination: Path, *, read_only: bool) -> None:
    if source.is_dir():
        destination.mkdir(parents=True, exist_ok=True)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.touch()
    _mount(str(source), destination, flags=MS_BIND)
    if read_only:
        _mount(None, destination, flags=MS_BIND | MS_REMOUNT | MS_RDONLY)


def _namespace_id(kind: str) -> str:
    return os.readlink(f"/proc/self/ns/{kind}")


def _write_attestation(fd: int, value: dict) -> None:
    os.write(fd, (json.dumps(value, sort_keys=True) + "\n").encode())
    os.close(fd)


def _child(spec: dict) -> None:
    root = Path(spec["root"])
    attestation_fd = spec["attestation_fd"]
    try:
        # unshare --propagation private already does this; repeat so this
        # remains safe if the invocation is changed later.
        _mount(None, Path("/"), flags=MS_REC | MS_PRIVATE)
        _mount("tmpfs", root, "tmpfs", MS_NOSUID | MS_NODEV, "size=64m,mode=0755")

        _bind(Path("/usr"), root / "usr", read_only=True)
        for name in ("bin", "sbin", "lib", "lib64"):
            source = Path("/") / name
            destination = root / name
            if source.is_symlink():
                destination.symlink_to(os.readlink(source))
            elif source.exists():
                _bind(source, destination, read_only=True)

        python_prefix = Path(spec["python_prefix"])
        if not python_prefix.is_relative_to(Path("/usr")):
            _bind(python_prefix, root / python_prefix.relative_to("/"), read_only=True)

        _bind(Path(spec["workspace"]), root / "workspace", read_only=False)
        (root / "public").mkdir()
        for name, path in spec["public_dirs"].items():
            _bind(Path(path), root / "public" / name, read_only=True)

        (root / "tmp").mkdir()
        _mount("tmpfs", root / "tmp", "tmpfs", MS_NOSUID | MS_NODEV,
               "size=256m,mode=1777")
        (root / "dev").mkdir()
        _mount("tmpfs", root / "dev", "tmpfs", MS_NOSUID, "size=1m,mode=0755")
        for name in ("null", "zero", "random", "urandom"):
            _bind(Path("/dev") / name, root / "dev" / name, read_only=False)
        (root / "dev" / "fd").symlink_to("/proc/self/fd")
        (root / "dev" / "stdin").symlink_to("/proc/self/fd/0")
        (root / "dev" / "stdout").symlink_to("/proc/self/fd/1")
        (root / "dev" / "stderr").symlink_to("/proc/self/fd/2")

        (root / "proc").mkdir()
        _mount("proc", root / "proc", "proc", MS_NOSUID | MS_NODEV, "hidepid=2")
        (root / "etc").mkdir()
        (root / "etc" / "passwd").write_text("root:x:0:0:sandbox:/tmp:/bin/sh\n")
        (root / "etc" / "group").write_text("root:x:0:\n")
        # The root tmpfs itself becomes read-only. /workspace, /tmp and /dev
        # remain separate writable mounts.
        _mount(None, root, flags=MS_REMOUNT | MS_RDONLY)

        os.chroot(root)
        os.chdir("/workspace")
        if LIBC.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error), "prctl")
        attestation = {
            "mounted_root": True,
            "root_read_only": True,
            "workspace": "/workspace",
            "public_dirs": sorted(spec["public_dirs"]),
            "namespaces": {name: _namespace_id(name)
                           for name in ("user", "mnt", "pid", "net")},
            "rpc_fd": spec.get("rpc_fd"),
        }
        _write_attestation(attestation_fd, attestation)
        environment = {
            "PATH": "/usr/bin:/bin",
            "HOME": "/tmp",
            "TMPDIR": "/tmp",
            "XDG_CACHE_HOME": "/tmp/.cache",
            "LANG": "C.UTF-8",
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        if spec.get("rpc_fd") is not None:
            environment["SCIENCE_RPC_FD"] = str(spec["rpc_fd"])
        os.execve(spec["python_executable"],
                  [spec["python_executable"], "-I", "-c", spec["code"]], environment)
    except BaseException as exc:
        try:
            _write_attestation(attestation_fd, {"setup_error": f"{type(exc).__name__}: {exc}"})
        except OSError:
            pass
        raise


def run_python(code: str, workspace: str | Path,
               public_dirs: Mapping[str, str | Path] | None = None,
               timeout: float = 30, *, python_executable: str | Path | None = None,
               rpc_fd: int | None = None) -> dict:
    """Run code with general Python/files and return output plus OS attestation.

    ``public_dirs`` are visible at ``/public/<name>``. The caller owns the
    workspace and any scientific RPC peer; this function never reads secrets.
    Setup failure raises ``SandboxSetupError`` and must abort the run.
    """
    if not isinstance(code, str):
        raise TypeError("code must be a string")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    workspace = Path(workspace).resolve(strict=True)
    if not workspace.is_dir():
        raise ValueError("workspace must be an existing directory")
    public = {}
    for name, path in (public_dirs or {}).items():
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
            raise ValueError(f"invalid public mount name: {name!r}")
        source = Path(path).resolve(strict=True)
        if not source.is_dir():
            raise ValueError(f"public mount must be a directory: {source}")
        public[name] = str(source)
    python = Path(python_executable or sys.executable).resolve(strict=True)
    if not python.is_file():
        raise ValueError("python_executable must be a file")
    prefix = Path(sys.prefix).resolve(strict=True)
    if python_executable is not None:
        probe = subprocess.run([str(python), "-c", "import sys; print(sys.prefix)"],
                               capture_output=True, text=True, timeout=10, check=True)
        prefix = Path(probe.stdout.strip()).resolve(strict=True)
    if not python.is_relative_to(prefix) and not python.is_relative_to(Path("/usr")):
        raise ValueError("Python executable must be under its prefix or /usr")
    if rpc_fd is not None:
        os.fstat(rpc_fd)
    read_fd, write_fd = os.pipe()
    try:
        with tempfile.TemporaryDirectory(prefix="agenticcre-sandbox-") as root:
            spec = {
                "root": root, "workspace": str(workspace),
                "public_dirs": public, "code": code,
                "python_executable": str(python), "python_prefix": str(prefix),
                "attestation_fd": write_fd, "rpc_fd": rpc_fd,
            }
            command = ["unshare", "--map-root-user", "--user", "--mount",
                       "--pid", "--fork", "--net", "--mount-proc",
                       "--propagation", "private", str(python),
                       str(Path(__file__).resolve()), "--child", json.dumps(spec)]
            inherited = (write_fd,) if rpc_fd is None else (write_fd, rpc_fd)
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       text=True, pass_fds=inherited,
                                       env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
                                       start_new_session=True)
            os.close(write_fd)
            write_fd = -1
            try:
                stdout, stderr = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                stdout, stderr = process.communicate()
                raise SandboxSetupError(f"sandbox exceeded {timeout}s; stderr={stderr[-500:]}")
            with os.fdopen(read_fd, "r") as stream:
                line = stream.readline()
            read_fd = -1
            try:
                attestation = json.loads(line)
            except (ValueError, TypeError):
                raise SandboxSetupError(f"no sandbox attestation; stderr={stderr[-500:]}")
            if "setup_error" in attestation:
                raise SandboxSetupError(attestation["setup_error"])
            if not attestation.get("mounted_root") or not attestation.get("root_read_only"):
                raise SandboxSetupError("incomplete sandbox attestation")
            return {"stdout": stdout, "stderr": stderr, "exit_code": process.returncode,
                    "sandbox_attestation": attestation}
    finally:
        if write_fd >= 0:
            os.close(write_fd)
        if read_fd >= 0:
            os.close(read_fd)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--child", required=True)
    args = parser.parse_args()
    _child(json.loads(args.child))


if __name__ == "__main__":
    main()
