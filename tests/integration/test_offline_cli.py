"""Offline CLI regression tests, also runnable against a pip-installed release.

Run under pytest in development, or with an isolated venv interpreter and
two arguments (version, archive) from outside the checkout for release CI.
"""

import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

import agenticcre


class OfflineCLI(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.cwd = Path(home.name)
        # Avoid credentials, cached data, the real Claude CLI and network calls.
        stub = self.cwd / "auth-stub"
        stub.write_text("""#!/bin/sh
[ "$1" = "--setting-sources" ] && [ -z "$2" ] && shift 2
[ "$*" = "auth status --json" ] || exit 2
echo '{"loggedIn": false}'
exit 1
""")
        stub.chmod(0o700)
        (self.cwd / "sitecustomize.py").write_text("""
import sys
def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("network access during offline CLI check")
sys.addaudithook(offline)
""")
        self.env = {
            "HOME": str(self.cwd), "TMPDIR": str(self.cwd),
            "PATH": os.pathsep.join([str(Path(sys.executable).parent), os.defpath]),
            "AGENTICCRE_CLAUDE_BIN": str(stub),
            "NO_COLOR": "1", "COLUMNS": "140", "PYTHONUTF8": "1",
            "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(self.cwd),
        }
        if __name__ == "__main__":
            self.cli = [str(Path(sys.executable).with_name("agenticcre"))]
        else:
            # In a developer checkout test the same package pytest imported.
            self.env["PYTHONPATH"] += os.pathsep + str(Path(agenticcre.__file__).parents[1])
            self.cli = [sys.executable, "-m", "agenticcre"]

    def run_cli(self, *args, status=0, stdin="", module=None):
        command = self.cli if module is None else [sys.executable, "-m", module]
        result = subprocess.run(
            [*command, *args], cwd=self.cwd, env=self.env, input=stdin,
            capture_output=True, text=True, timeout=60,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, status, output)
        self.assertNotIn("Traceback", output)
        return output.strip()

    def test_version(self):
        expected = f"AgenticCRE v{agenticcre.__version__}"
        for module in (None, "agenticcre", "agenticcre.cli"):
            with self.subTest(module=module):
                self.assertEqual(self.run_cli("--version", module=module), expected)
        self.assertEqual(self.run_cli("version").splitlines()[0], expected)

    def test_startup_and_help(self):
        startup = self.run_cli()
        self.assertIn("agenticcre auth status", startup)
        self.assertIn("charges may apply", startup)
        help_text = self.run_cli("--help")
        for command in ("auth", "stream", "design", "--help-all"):
            self.assertIn(command, help_text)
        self.assertIn("fetch-data", self.run_cli("--help-all"))

    def test_empty_input(self):
        self.assertIn("No goal entered", self.run_cli("stream", stdin="\n"))
        self.assertIn("--batch requires a prompt", self.run_cli("stream", "--batch", status=2))

    def test_no_credentials(self):
        status = self.run_cli("auth", "status", status=1)
        self.assertIn("No credential was found", status)
        self.assertIn("agenticcre auth login", status)

    def test_packaged_manifest(self):
        self.assertIn("daniodecima_checkpoint", self.run_cli("fetch-data", "--list"))


def check_install(version, archive):
    from agenticcre.data.paths import checkout_root

    prefix = Path(sys.prefix).resolve()
    package = Path(agenticcre.__file__).resolve()
    if sys.prefix == sys.base_prefix or not package.is_relative_to(prefix) or checkout_root():
        raise RuntimeError(f"Expected a clean venv installation, got {package}")
    dist = metadata.distribution("agenticcre")
    if dist.version != version or agenticcre.__version__ != version:
        raise RuntimeError(f"Expected {version}, got {dist.version} / {agenticcre.__version__}")
    receipt = json.loads(dist.read_text("direct_url.json"))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    # macOS may spell the same runner directory /var or /private/var.
    source = urlsplit(receipt["url"])
    if (source.scheme != "file" or source.netloc
            or Path(unquote(source.path)).resolve() != archive.resolve()
            or receipt["archive_info"]["hashes"]["sha256"] != digest):
        raise RuntimeError(f"pip did not install the expected archive {archive}")
    print(f"Verified {package} from {archive.name} ({digest})")


if __name__ == "__main__":
    _, expected_version, artifact = sys.argv
    check_install(expected_version, Path(artifact))
    unittest.main(argv=[sys.argv[0]], verbosity=2)
