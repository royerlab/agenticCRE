"""Install one or both release files in separate venvs and check the offline CLI."""

import argparse
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import venv


CLI_TESTS = Path(__file__).resolve().parents[1] / "tests/integration/test_offline_cli.py"


def install_and_test(archive, version, wheelhouse):
    with tempfile.TemporaryDirectory(prefix="agenticcre-install-") as tmp:
        work = Path(tmp)
        venv.create(work / "runtime", with_pip=True)
        python = str(work / "runtime/bin/python")

        def run(*args):
            subprocess.run([python, "-I", *args], cwd=work, check=True)

        pip = ["-m", "pip", "--disable-pip-version-check", "--no-cache-dir"]
        torch = "torch==2.6.0+cpu" if sys.platform == "linux" else "torch==2.6.0"
        if wheelhouse:
            # This directory must also contain the sdist build requirements.
            source = ["--no-index", "--find-links", str(wheelhouse)]
        else:
            source = []
            run(*pip, "install", "--upgrade", "pip")
            if sys.platform == "linux":
                # Keep the CPU index specific to torch, separate from PyPI.
                run(*pip, "download", "--no-deps", "--index-url",
                    "https://download.pytorch.org/whl/cpu", torch)
                cpu_wheel, = work.glob("torch-*.whl")
                torch = str(cpu_wheel)
        run(*pip, "install", "--no-compile", *source, str(archive), torch)
        run(*pip, "check")
        run(str(CLI_TESTS), version, str(archive))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("version", help="Expected package version, without a v prefix")
    parser.add_argument("--archive", choices=["wheel", "sdist"], help="Default: test both")
    parser.add_argument("--wheelhouse", type=Path,
                        help="Use only pre-downloaded dependencies for this platform")
    args = parser.parse_args()
    system = (platform.system(), platform.machine())
    if system not in {("Linux", "x86_64"), ("Darwin", "arm64")}:
        parser.error(f"Unsupported release runner {system}")
    print(*system, sys.version, flush=True)
    suffixes = {"wheel": "-py3-none-any.whl", "sdist": ".tar.gz"}
    archives = []
    for kind, suffix in suffixes.items():
        if args.archive is None or args.archive == kind:
            candidate = args.dist.resolve() / f"agenticcre-{args.version}{suffix}"
            if not candidate.is_file() or candidate.parent != args.dist.resolve():
                parser.error(f"Expected archive {candidate}")
            archives.append(candidate)
    for archive in archives:
        install_and_test(archive, args.version,
                         args.wheelhouse.resolve() if args.wheelhouse else None)


if __name__ == "__main__":
    main()
