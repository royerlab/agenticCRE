"""Actionable optional-runtime checks, executed before checkpoint loading."""
from __future__ import annotations

import importlib
from pathlib import Path
import sys


class ModelRuntimeUnavailable(RuntimeError):
    """The requested model implementation cannot be imported in this process."""


def require_grelu_resources():
    """Import the model-zoo API; do not download or construct a model."""
    try:
        resources = importlib.import_module('grelu.resources')
    except (ImportError, OSError) as exc:
        raise ModelRuntimeUnavailable(
            "The gReLU model runtime is unavailable or has incompatible native dependencies. "
            "Install the optional runtime with `python -m pip install 'agenticcre[grelu]'` "
            "in a separate environment, then verify `import grelu.resources`. "
            "See docs/reference/model-runtime-availability.md. "
            f"Original import error: {type(exc).__name__}: {exc}"
        ) from exc
    if not callable(getattr(resources, 'load_model', None)):
        raise ModelRuntimeUnavailable(
            "The imported grelu.resources lacks load_model; install the version specified "
            "by agenticcre[grelu] and restart this process."
        )
    return resources


def require_daniodecima_class(source_dir: str | None):
    """Import the custom zebrafish implementation, never the unrelated Lightning API.

    No public source release is currently configured. An existing compatible
    lab checkout remains supported through DECIMA_SRC_DIR/configured decima_src.
    """
    remediation = (
        "DanioDecima requires its custom lightning.py exporting LightningModel. "
        "Set DECIMA_SRC_DIR to the compatible implementation's source directory. "
        "Installing pytorch-lightning, lightning, or human decima does not provide "
        "this zebrafish implementation. A public versioned source release is still "
        "required; see docs/reference/model-runtime-availability.md."
    )
    collision = (
        remediation + " A different lightning module is already imported; "
        "restart in an isolated process with the configured source."
    )
    if source_dir:
        source = Path(source_dir).expanduser().resolve()
        expected_file = (source / 'lightning.py').resolve()
        if not expected_file.is_file():
            raise ModelRuntimeUnavailable(remediation + f" Missing {source / 'lightning.py'}.")
        # Do not evict an imported module that another runtime may be using,
        # or execute any new module before detecting its cached-name collision.
        if 'lightning' in sys.modules:
            origin = getattr(sys.modules['lightning'], '__file__', None)
            if origin is None or Path(origin).resolve() != expected_file:
                raise ModelRuntimeUnavailable(collision)
        # Configuration is authoritative even if this directory was already
        # present later than an unrelated package on the import search path.
        sys.path[:] = [entry for entry in sys.path if entry != str(source)]
        sys.path.insert(0, str(source))
        importlib.invalidate_caches()
    else:
        source = None
    try:
        module = importlib.import_module('lightning')
    except (ImportError, OSError) as exc:
        raise ModelRuntimeUnavailable(remediation + f" Import failed: {exc}") from exc
    implementation = getattr(module, 'LightningModel', None)
    if not callable(implementation):
        raise ModelRuntimeUnavailable(
            remediation + " The imported lightning module has no LightningModel; "
            "restart after configuring the source to clear any cached module collision."
        )
    if source is not None:
        origin = getattr(module, '__file__', None)
        if origin is None or Path(origin).resolve() != expected_file:
            raise ModelRuntimeUnavailable(collision)
    return implementation
