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
    except Exception as exc:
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


def require_grelu_lightning():
    """Import gReLU's LightningModel class; do not read any weights.

    `require_grelu_resources` covers the model-zoo download path. A local
    checkpoint and an adapted PyTorch module need the class itself, which lives
    in `grelu.lightning`.
    """
    try:
        lightning = importlib.import_module('grelu.lightning')
    except Exception as exc:
        raise ModelRuntimeUnavailable(
            "The gReLU model runtime is unavailable or has incompatible native dependencies. "
            "Install the optional runtime with `python -m pip install 'agenticcre[grelu]'` "
            "in a separate environment, then verify `import grelu.lightning`. "
            "See docs/reference/model-runtime-availability.md. "
            f"Original import error: {type(exc).__name__}: {exc}"
        ) from exc
    model_class = getattr(lightning, 'LightningModel', None)
    if not isinstance(model_class, type):
        raise ModelRuntimeUnavailable(
            "The imported grelu.lightning lacks LightningModel; install the version "
            "specified by agenticcre[grelu] and restart this process."
        )
    return model_class


def require_daniodecima_class(source_dir: str | None):
    """Import the custom zebrafish implementation, never the unrelated Lightning API.

    Select a compatible checkout through DECIMA_SRC_DIR/configured decima_src.
    The runtime documentation records a public pinned source and probe limits.
    """
    remediation = (
        "DanioDecima requires its custom lightning.py exporting LightningModel. "
        "Set DECIMA_SRC_DIR to the compatible implementation's source directory. "
        "Installing pytorch-lightning, lightning, or human decima does not provide "
        "this zebrafish implementation. See the pinned public source and import-only "
        "check in docs/reference/model-runtime-availability.md."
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
        # The public implementation also uses bare imports for its siblings.
        # A cached human/other implementation would bypass sys.path ordering.
        for name in ('lightning', 'decima_model', 'loss'):
            expected = (source / f'{name}.py').resolve()
            if name != 'lightning' and not expected.is_file():
                continue
            if name in sys.modules:
                origin = getattr(sys.modules[name], '__file__', None)
                if origin is None or Path(origin).resolve() != expected:
                    raise ModelRuntimeUnavailable(
                        remediation + f" A different {name} module is already imported; "
                        "restart in an isolated process with the configured source."
                    )
        # Configuration is authoritative even if this directory was already
        # present later than an unrelated package on the import search path.
        sys.path[:] = [entry for entry in sys.path if entry != str(source)]
        sys.path.insert(0, str(source))
        importlib.invalidate_caches()
    else:
        source = None
    try:
        module = importlib.import_module('lightning')
    except Exception as exc:
        raise ModelRuntimeUnavailable(remediation + f" Import failed: {type(exc).__name__}: {exc}") from exc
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


def main(argv=None):
    """Report import provenance without constructing models or reading weights."""
    import argparse
    from contextlib import redirect_stdout
    from importlib.metadata import PackageNotFoundError, version
    import json
    import os
    import platform

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', choices=('grelu', 'daniodecima'), required=True)
    parser.add_argument('--source-dir', default=os.environ.get('DECIMA_SRC_DIR'),
                        help='DanioDecima directory containing lightning.py; defaults to DECIMA_SRC_DIR')
    args = parser.parse_args(argv)
    report = {'runtime': args.runtime, 'scope': 'import-only',
              'checkpoint_loaded': False, 'inference_tested': False,
              'python': platform.python_version(), 'executable': sys.executable}
    report['versions'] = {}
    for name in ('grelu', 'torch', 'numpy', 'pytorch-lightning', 'torchmetrics'):
        try:
            report['versions'][name] = version(name)
        except PackageNotFoundError:
            report['versions'][name] = None
    try:
        # Keep JSON stdout parseable even when dependencies print during import.
        with redirect_stdout(sys.stderr):
            if args.runtime == 'grelu':
                require_grelu_resources()
                names = ('grelu.resources',)
            else:
                require_daniodecima_class(args.source_dir)
                names = ('lightning', 'decima_model', 'loss')
        report['status'] = 'importable'
        report['modules'] = {name: getattr(sys.modules.get(name), '__file__', None)
                             for name in names if name in sys.modules}
    except Exception as exc:
        report['status'] = 'unavailable'
        report['error'] = f'{type(exc).__name__}: {exc}'
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report['status'] == 'importable' else 1


if __name__ == '__main__':
    raise SystemExit(main())
