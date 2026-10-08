"""Reproducible focused gReLU safe-global compatibility probe.

Run with an isolated environment containing NumPy 1.26 and Torch 2.4 or 2.5:
  python probe_checkpoint_compat.py --source /path/to/agenticCRE/src/agenticcre/tools/grelu_tools.py

Torch 2.4 checks only the pre-existing default loader path. Torch 2.5 checks
weights_only NumPy metadata loading, scoped-global restoration, and rejection
of a pickle payload that would otherwise execute a marker-writing function.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import pickle
import platform
import sys
import tempfile

import numpy as np
import torch


def _write_marker(path: str) -> None:
    pathlib.Path(path).write_text("executed", encoding="utf-8")


class _ExecutablePayload:
    def __init__(self, marker: pathlib.Path):
        self.marker = marker

    def __reduce__(self):
        return _write_marker, (str(self.marker),)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=pathlib.Path)
    args = parser.parse_args()
    source = args.source.resolve()
    source_bytes = source.read_bytes()
    spec = importlib.util.spec_from_file_location("compat_probe_grelu_tools", source)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    major_minor = tuple(int(x) for x in torch.__version__.split("+", 1)[0].split(".")[:2])
    safe_api = callable(getattr(torch.serialization, "safe_globals", None))
    result = {
        "python": sys.version,
        "executable": sys.executable,
        "platform": {"system": platform.system(), "release": platform.release(), "machine": platform.machine()},
        "torch": torch.__version__,
        "numpy": np.__version__,
        "safe_globals_api": safe_api,
        "source": str(source),
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "checks": {},
    }

    with tempfile.TemporaryDirectory(prefix="checkpoint-compat-") as temp_dir:
        root = pathlib.Path(temp_dir)
        checkpoint = root / "numpy-metadata.ckpt"
        expected = np.array([1.25, -2.5], dtype=np.float32)
        torch.save({"array": expected}, checkpoint)

        if major_minor == (2, 4):
            if safe_api:
                raise AssertionError("Torch 2.4 probe expects legacy API without safe_globals")
            with module._grelu_checkpoint_safe_globals(torch):
                loaded = torch.load(checkpoint, map_location="cpu")
            np.testing.assert_array_equal(loaded["array"], expected)
            result["checks"]["legacy_default_numpy_metadata_load"] = "PASS"
            result["scope_note"] = "Torch 2.4 legacy default load only; weights_only=True is not asserted"
        elif major_minor == (2, 5):
            if not safe_api:
                raise AssertionError("Torch 2.5 probe requires safe_globals")
            prior_globals = list(torch.serialization.get_safe_globals())
            with module._grelu_checkpoint_safe_globals(torch):
                loaded = torch.load(checkpoint, map_location="cpu", weights_only=True)
            np.testing.assert_array_equal(loaded["array"], expected)
            if torch.serialization.get_safe_globals() != prior_globals:
                raise AssertionError("safe-global state changed after successful load")
            result["checks"]["weights_only_numpy_metadata_load"] = "PASS"

            marker = root / "should-not-exist"
            malicious = root / "unknown-global.ckpt"
            torch.save({"payload": _ExecutablePayload(marker)}, malicious)
            prior_globals = list(torch.serialization.get_safe_globals())
            try:
                with module._grelu_checkpoint_safe_globals(torch):
                    torch.load(malicious, map_location="cpu", weights_only=True)
            except pickle.UnpicklingError as exc:
                if "Unsupported global" not in str(exc):
                    raise
            else:
                raise AssertionError("unknown executable global was accepted")
            if marker.exists():
                raise AssertionError("unknown executable pickle payload ran")
            if torch.serialization.get_safe_globals() != prior_globals:
                raise AssertionError("safe-global state changed after failed load")
            result["checks"]["unknown_executable_rejected"] = "PASS"

            # Ensure the helper does not remove safe globals owned by its caller.
            caller_global = np.ndarray
            with torch.serialization.safe_globals([caller_global]):
                prior_globals = list(torch.serialization.get_safe_globals())
                with module._grelu_checkpoint_safe_globals(torch):
                    torch.load(checkpoint, map_location="cpu", weights_only=True)
                if torch.serialization.get_safe_globals() != prior_globals:
                    raise AssertionError("caller-owned safe global was removed")
            result["checks"]["caller_safe_global_preserved"] = "PASS"
            result["scope_note"] = "Torch 2.5 weights_only security and scoped-global checks"
        else:
            raise AssertionError(f"probe supports Torch 2.4 or 2.5, got {torch.__version__}")

    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
