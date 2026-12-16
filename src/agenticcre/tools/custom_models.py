"""Registration and loading of gReLU checkpoints beyond the four built-in ones.

``agenticcre.tools.grelu_tools.MODEL_REGISTRY`` holds four entries, keyed by
``(model, organism)``. This module adds a second registry for checkpoints the
user supplies, and one loader that opens either kind. The built-in entries are
never read from here and never change.

An entry names its ``source``. Three sources are supported:

``huggingface``
    A gReLU model-zoo repository. ``grelu.resources.load_model`` downloads
    ``filename`` from ``repo_id`` and returns a ``LightningModel``. This is the
    same call the four built-in entries use, so a new zoo checkpoint needs no
    code change.

``checkpoint``
    A local ``.ckpt`` file that
    ``grelu.lightning.LightningModel.load_from_checkpoint`` can open. gReLU
    writes the task table into the checkpoint under ``data_params``, so a
    checkpoint saved by gReLU carries its own cell-type names.

``factory``
    A dotted path ``module.path:callable``. The callable takes no arguments and
    returns either a ``LightningModel`` or a plain ``torch.nn.Module``. A plain
    module is adapted by :func:`adapt_torch_module`, which performs the
    embedding/head/activation split that the gReLU documentation describes for
    external PyTorch models.

Entries reach the registry two ways:

1. A YAML file. :func:`default_config_path` picks it: the path in
   ``AGENTICCRE_CUSTOM_MODELS`` when that variable is set, otherwise
   ``configs/custom_models.yaml`` in the source checkout. The file is read once
   per process, on the first lookup that misses the built-in registry.
2. :func:`register_custom_model`, for a Python caller that builds an entry at
   run time.

Neither path may shadow a built-in ``(model, organism)`` key. Registration
raises on a collision.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

#: The three shapes an entry can take. See the module docstring.
CUSTOM_MODEL_SOURCES = ("huggingface", "checkpoint", "factory")

#: Environment variable naming an explicit custom-model YAML file.
CUSTOM_MODELS_ENV = "AGENTICCRE_CUSTOM_MODELS"

#: Default YAML file, relative to the source checkout root.
DEFAULT_CONFIG_RELPATH = Path("configs") / "custom_models.yaml"

#: Prefix the dispatcher tools put in front of a gReLU-family model name.
GRELU_DISPATCHER_PREFIX = "grelu-"

#: Schema text for a gReLU ``model`` field. Every tool schema that carries one
#: uses this string, so the agent reads the same rule at each of them. These
#: fields are free strings and not enumerations: an enumeration of the four
#: built-in names can never name a checkpoint the user registers.
MODEL_ARG_DESCRIPTION = (
    "Model name. Built in: 'borzoi' (human and mouse), 'catlas' (human), "
    "'mpra-gosai' (human). A checkpoint registered in configs/custom_models.yaml "
    "is named here too. Call list_models for every registered name and the "
    "organism each one accepts."
)

#: Schema text for a gReLU ``organism`` field.
ORGANISM_ARG_DESCRIPTION = (
    "Organism the model was trained on. The built-in models cover 'human' and "
    "'mouse'. A custom registration declares its own organism; call list_models "
    "to read which organism each model accepts."
)

#: Schema text for the ``model`` field of the model-agnostic dispatcher tools.
DISPATCHER_MODEL_DESCRIPTION = (
    "``grelu-<name>`` routes to the gReLU backend: 'grelu-borzoi' (needs a "
    "524 kb input), 'grelu-catlas' and 'grelu-mpra-gosai' (200 bp input), or "
    "'grelu-<name>' for a checkpoint registered in configs/custom_models.yaml. "
    "Call list_models for every registered name."
)

_ALLOWED_FIELDS = frozenset({
    "name", "organism", "source", "description", "genome", "seq_len",
    "needs_insertion_site", "repo_id", "filename", "path", "factory",
    "tasks", "tasks_csv",
})

_custom_registry: Dict[Tuple[str, str], Dict[str, Any]] = {}
_config_loaded = False
_config_source: Optional[str] = None


# ---------------------------------------------------------------------------
# Configuration file discovery
# ---------------------------------------------------------------------------

def default_config_path() -> Optional[Path]:
    """Return the custom-model YAML file to read, or None when there is none.

    ``AGENTICCRE_CUSTOM_MODELS`` wins when it is set, and the file it names must
    exist: an explicit request that silently finds nothing is worse than an
    error. Otherwise the source checkout's ``configs/custom_models.yaml`` is
    used when it is present, and a missing file means no custom models.

    The file is deliberately not bundled into the wheel. It names local
    checkpoints and local Python factories, so it belongs to the site, not to
    the package. An installed wheel therefore reaches a custom model only
    through ``AGENTICCRE_CUSTOM_MODELS`` or :func:`register_custom_model`.
    """
    override = os.environ.get(CUSTOM_MODELS_ENV)
    if override:
        return Path(override).expanduser()

    # Editable installs keep the file in the source tree. Confirm the known
    # layout rather than walking ancestors, which could select another
    # project's configs directory.
    package_root = Path(__file__).resolve().parents[1]
    source_root = package_root.parent.parent
    if (source_root / "src" / "agenticcre").resolve() == package_root:
        candidate = source_root / DEFAULT_CONFIG_RELPATH
        if candidate.is_file():
            return candidate
    return None


# ---------------------------------------------------------------------------
# Entry validation
# ---------------------------------------------------------------------------

def _require(value: Any, message: str) -> Any:
    if value in (None, ""):
        raise ValueError(message)
    return value


def _normalise_tasks(raw: Any, label: str) -> List[Dict[str, Any]]:
    """Validate an inline task table and return it as a list of records."""
    if not isinstance(raw, (list, tuple)) or not raw:
        raise ValueError(
            f"{label}: 'tasks' must be a non-empty list of mappings, each with "
            f"a 'name' key."
        )
    records: List[Dict[str, Any]] = []
    for row in raw:
        if not isinstance(row, dict):
            raise ValueError(f"{label}: every 'tasks' row must be a mapping; got {row!r}.")
        if not str(row.get("name") or "").strip():
            raise ValueError(f"{label}: every 'tasks' row needs a non-empty 'name'; got {row!r}.")
        records.append({str(k): v for k, v in row.items()})
    return records


def _normalise_entry(
    entry: Dict[str, Any], *, base_dir: Optional[Path] = None,
) -> Tuple[str, str, Dict[str, Any]]:
    """Validate one entry and return ``(name, organism, config)``.

    ``base_dir`` resolves a relative ``path`` or ``tasks_csv`` against the
    directory holding the YAML file, so a config file can sit beside its
    checkpoint.
    """
    if not isinstance(entry, dict):
        raise ValueError(
            f"A custom model entry must be a mapping; got {type(entry).__name__}."
        )

    unknown = sorted(set(entry) - _ALLOWED_FIELDS)
    if unknown:
        raise ValueError(
            f"Unknown field(s) {unknown} in a custom model entry. "
            f"Known fields: {sorted(_ALLOWED_FIELDS)}."
        )

    name = str(_require(entry.get("name"), "A custom model entry needs a non-empty 'name'.")).strip()
    label = f"custom model {name!r}"
    organism = str(_require(entry.get("organism"), f"{label}: needs a non-empty 'organism'.")).strip()
    source = str(_require(entry.get("source"), f"{label}: needs a 'source'.")).strip()
    if source not in CUSTOM_MODEL_SOURCES:
        raise ValueError(
            f"{label}: source={source!r} is not supported. "
            f"Choose one of {list(CUSTOM_MODEL_SOURCES)}."
        )

    seq_len = entry.get("seq_len")
    config: Dict[str, Any] = {
        "source": source,
        "description": str(entry.get("description") or ""),
        "genome": entry.get("genome"),
        "seq_len": None if seq_len is None else int(seq_len),
        "needs_insertion_site": bool(entry.get("needs_insertion_site", False)),
    }

    if source == "huggingface":
        config["repo_id"] = str(
            _require(entry.get("repo_id"), f"{label}: source='huggingface' needs a 'repo_id'.")
        )
        config["filename"] = str(entry.get("filename") or "model.ckpt")

    elif source == "checkpoint":
        raw_path = str(
            _require(entry.get("path"), f"{label}: source='checkpoint' needs a 'path'.")
        )
        path = Path(raw_path).expanduser()
        if not path.is_absolute() and base_dir is not None:
            path = base_dir / path
        config["path"] = str(path)

    else:  # factory
        factory = str(
            _require(entry.get("factory"), f"{label}: source='factory' needs a 'factory'.")
        )
        if ":" not in factory:
            raise ValueError(
                f"{label}: factory={factory!r} must be 'module.path:callable'."
            )
        config["factory"] = factory
        if entry.get("tasks") is not None and entry.get("tasks_csv") is not None:
            raise ValueError(f"{label}: give 'tasks' or 'tasks_csv', not both.")
        if entry.get("tasks") is not None:
            config["tasks"] = _normalise_tasks(entry["tasks"], label)
        elif entry.get("tasks_csv") is not None:
            csv_path = Path(str(entry["tasks_csv"])).expanduser()
            if not csv_path.is_absolute() and base_dir is not None:
                csv_path = base_dir / csv_path
            config["tasks_csv"] = str(csv_path)
        if config["seq_len"] is None:
            raise ValueError(
                f"{label}: source='factory' needs 'seq_len'. The loader runs one "
                f"forward pass of that length to read the model's output shape."
            )

    return name, organism, config


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

def _builtin_registry() -> Dict[Tuple[str, str], Dict[str, Any]]:
    # Imported here: grelu_tools imports this module, so a module-level import
    # would be a cycle.
    from agenticcre.tools.grelu_tools import MODEL_REGISTRY

    return MODEL_REGISTRY


def register_custom_model(
    name: str,
    organism: str,
    source: str,
    *,
    overwrite: bool = False,
    base_dir: Optional[Path] = None,
    **fields: Any,
) -> Dict[str, Any]:
    """Register one checkpoint and return the stored config.

    Args:
        name: model name, as passed to ``GReLUTools(model=...)``.
        organism: organism name, as passed to ``GReLUTools(organism=...)``.
        source: one of ``CUSTOM_MODEL_SOURCES``.
        overwrite: replace an existing custom entry with the same key.
        base_dir: directory that a relative ``path`` or ``tasks_csv`` resolves
            against.
        **fields: the remaining entry fields. See the module docstring.

    Raises:
        ValueError: the entry is invalid, or its key names a built-in model, or
            it collides with a registered custom model and ``overwrite`` is False.
    """
    entry = {"name": name, "organism": organism, "source": source, **fields}
    key_name, key_organism, config = _normalise_entry(entry, base_dir=base_dir)
    key = (key_name, key_organism)

    if key in _builtin_registry():
        raise ValueError(
            f"(model={key_name!r}, organism={key_organism!r}) is a built-in model. "
            f"Custom registration may not shadow it; choose another name."
        )
    if key in _custom_registry and not overwrite:
        raise ValueError(
            f"(model={key_name!r}, organism={key_organism!r}) is already registered. "
            f"Pass overwrite=True to replace it."
        )

    _custom_registry[key] = config
    return dict(config)


def unregister_custom_model(name: str, organism: str) -> bool:
    """Remove one custom entry. Returns whether an entry was present."""
    return _custom_registry.pop((name, organism), None) is not None


def clear_custom_models() -> None:
    """Drop every custom entry and forget that the YAML file was read."""
    global _config_loaded, _config_source
    _custom_registry.clear()
    _config_loaded = False
    _config_source = None


def load_config(
    path: Optional[Any] = None, *, replace: bool = False,
) -> List[Dict[str, Any]]:
    """Read a custom-model YAML file and register every entry it holds.

    Args:
        path: file to read. Defaults to :func:`default_config_path`.
        replace: drop the registered custom entries first.

    Returns:
        One summary dict per registered entry.

    Raises:
        FileNotFoundError: ``path`` was given, or ``AGENTICCRE_CUSTOM_MODELS``
            was set, and names a file that does not exist.
    """
    global _config_loaded, _config_source

    import yaml

    explicit = path is not None or bool(os.environ.get(CUSTOM_MODELS_ENV))
    config_path = Path(path).expanduser() if path is not None else default_config_path()

    if replace:
        _custom_registry.clear()

    if config_path is None or not config_path.is_file():
        if explicit:
            raise FileNotFoundError(
                f"Custom model config not found: {config_path}. "
                f"Unset {CUSTOM_MODELS_ENV} or point it at an existing file."
            )
        _config_loaded = True
        _config_source = None
        return []

    with open(config_path, "r", encoding="utf-8") as handle:
        document = yaml.safe_load(handle)

    if document is None:
        entries: List[Any] = []
    elif isinstance(document, dict):
        entries = document.get("models") or []
    elif isinstance(document, list):
        entries = document
    else:
        raise ValueError(
            f"{config_path}: expected a mapping with a 'models' list, or a list; "
            f"got {type(document).__name__}."
        )
    if not isinstance(entries, list):
        raise ValueError(f"{config_path}: 'models' must be a list; got {type(entries).__name__}.")

    base_dir = config_path.parent
    registered: List[Dict[str, Any]] = []
    for entry in entries:
        name, organism, config = _normalise_entry(entry, base_dir=base_dir)
        key = (name, organism)
        if key in _builtin_registry():
            raise ValueError(
                f"{config_path}: (model={name!r}, organism={organism!r}) is a "
                f"built-in model and may not be redefined."
            )
        if key in _custom_registry:
            raise ValueError(
                f"{config_path}: (model={name!r}, organism={organism!r}) is "
                f"registered twice."
            )
        _custom_registry[key] = config
        registered.append({"model": name, "organism": organism, **config})

    _config_loaded = True
    _config_source = str(config_path)
    return registered


def _ensure_config_loaded() -> None:
    """Read the YAML file once per process, on the first lookup that needs it.

    ``load_config`` sets the flag only after it finishes, so a malformed file
    raises again on the next lookup rather than being swallowed into an empty
    registry. Editing the file and retrying therefore works without a restart.
    """
    if not _config_loaded:
        load_config()


def config_source() -> Optional[str]:
    """Return the YAML file the registered custom entries came from, if any."""
    _ensure_config_loaded()
    return _config_source


def list_custom_models() -> List[Dict[str, Any]]:
    """Return every registered custom entry as a list of dicts."""
    _ensure_config_loaded()
    return [
        {"model": name, "organism": organism, **config}
        for (name, organism), config in _custom_registry.items()
    ]


def list_all_models() -> List[Dict[str, Any]]:
    """Return the built-in entries followed by the custom ones."""
    builtin = [
        {"model": name, "organism": organism, "builtin": True, "source": "huggingface", **config}
        for (name, organism), config in _builtin_registry().items()
    ]
    custom = [{**entry, "builtin": False} for entry in list_custom_models()]
    return builtin + custom


def resolve_model_config(model: str, organism: str) -> Dict[str, Any]:
    """Return the config for a built-in or custom ``(model, organism)`` pair.

    The built-in registry is consulted first and is never overridden, so the
    four built-in pairs resolve exactly as they did before this module existed.

    Raises:
        ValueError: neither registry holds the pair.
    """
    key = (model, organism)
    builtin = _builtin_registry()
    if key in builtin:
        return dict(builtin[key])

    _ensure_config_loaded()
    if key in _custom_registry:
        return dict(_custom_registry[key])

    where = _config_source or default_config_path() or "configs/custom_models.yaml"
    raise ValueError(
        f"Unsupported (model={model!r}, organism={organism!r}). "
        f"Supported combinations: {list(builtin.keys()) + list(_custom_registry.keys())}. "
        f"Register another checkpoint in {where}, or set {CUSTOM_MODELS_ENV} to a "
        f"custom-model YAML file."
    )


def grelu_name_from_dispatcher(model: str) -> Optional[str]:
    """Map a dispatcher model name to a gReLU model name, or return None.

    The dispatcher tools (``predict_activity``, ``optimize_sequence`` and the
    celltype listings) name a gReLU-family model ``grelu-<name>``. Any name
    carrying that prefix routes to gReLU, so a custom registration is reachable
    through the dispatchers without a code change here. ``GReLUTools`` rejects a
    name that no registry holds.
    """
    if not isinstance(model, str) or not model.startswith(GRELU_DISPATCHER_PREFIX):
        return None
    name = model[len(GRELU_DISPATCHER_PREFIX):]
    return name or None


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def _import_callable(dotted: str):
    module_name, _, attribute = dotted.partition(":")
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:
        raise ValueError(
            f"Cannot import {module_name!r} for factory {dotted!r}: "
            f"{type(exc).__name__}: {exc}"
        ) from exc
    target: Any = module
    for part in attribute.split("."):
        target = getattr(target, part, None)
        if target is None:
            raise ValueError(f"{module_name!r} has no attribute {attribute!r} (factory {dotted!r}).")
    if not callable(target):
        raise ValueError(f"Factory {dotted!r} resolved to a non-callable {type(target).__name__}.")
    return target


def _entry_tasks(config: Dict[str, Any], label: str):
    """Return the task table of a factory entry as a DataFrame, or None."""
    import pandas as pd

    if config.get("tasks") is not None:
        return pd.DataFrame(config["tasks"])
    if config.get("tasks_csv") is not None:
        csv_path = Path(config["tasks_csv"])
        if not csv_path.is_file():
            raise FileNotFoundError(f"{label}: tasks_csv not found: {csv_path}")
        frame = pd.read_csv(csv_path, encoding="utf-8")
        if "name" not in frame.columns:
            raise ValueError(f"{label}: {csv_path} has no 'name' column.")
        return frame
    return None


def adapt_torch_module(
    module: Optional[Any] = None,
    *,
    tasks: Any,
    seq_len: int,
    embedding: Optional[Any] = None,
    head: Optional[Any] = None,
    activation: Optional[Any] = None,
    add_length_axis: Optional[bool] = None,
):
    """Wrap a PyTorch module as a gReLU ``LightningModel``.

    gReLU takes inputs of shape ``(N, 4, input_len)`` and returns
    ``(N, n_tasks, output_len)``. A model that scores a whole element returns
    ``(N, n_tasks)``; this function appends a trailing axis so that
    ``output_len`` is 1.

    Args:
        module: an ``nn.Sequential`` to split. The last ``nn.Linear`` child
            becomes the head, the children before it the embedding, and a single
            trailing child the activation. Give ``embedding`` and ``head``
            instead when the model is not a flat ``nn.Sequential``.
        tasks: task table. A DataFrame, or anything ``pandas.DataFrame`` accepts,
            carrying a ``name`` column. One row per output task.
        seq_len: input length in base pairs. One forward pass of this length
            reads the output shape.
        embedding: everything up to the head. Mutually exclusive with ``module``.
        head: the final linear layer. Mutually exclusive with ``module``.
        activation: final non-linearity. ``nn.Identity`` when omitted and the
            split finds none.
        add_length_axis: force or suppress the trailing axis. A probe forward
            pass decides when this is None.

    Returns:
        A ``LightningModel`` whose ``data_params['tasks']`` makes the task names
        addressable, for example by ``grelu.transforms.prediction_transforms.Specificity``.
    """
    import pandas as pd
    import torch
    from torch import nn

    from agenticcre.model_runtime import require_grelu_lightning

    lightning_model_cls = require_grelu_lightning()

    if (module is None) == (embedding is None and head is None):
        raise ValueError(
            "adapt_torch_module takes either 'module', or both 'embedding' and 'head'."
        )

    tasks_frame = tasks if isinstance(tasks, pd.DataFrame) else pd.DataFrame(tasks)
    if "name" not in tasks_frame.columns:
        raise ValueError("The tasks table needs a 'name' column, one row per output task.")
    n_tasks = len(tasks_frame)
    if n_tasks == 0:
        raise ValueError("The tasks table is empty; a model needs at least one task.")

    if module is not None:
        embedding, head, split_activation = _split_sequential(module)
        if activation is None:
            activation = split_activation
    else:
        if embedding is None or head is None:
            raise ValueError("Give both 'embedding' and 'head', or give 'module'.")

    embedding = embedding if isinstance(embedding, nn.Module) else nn.Sequential(*embedding)
    head = head if isinstance(head, nn.Module) else nn.Sequential(*head)
    embedding.eval()
    head.eval()

    if add_length_axis is None:
        with torch.no_grad():
            probe = torch.zeros(1, 4, int(seq_len))
            output = head(embedding(probe))
        if output.ndim == 2:
            add_length_axis = True
        elif output.ndim == 3:
            add_length_axis = False
        else:
            raise ValueError(
                f"The module returned a {output.ndim}-dimensional output for a "
                f"(1, 4, {seq_len}) input. gReLU needs (N, n_tasks) or "
                f"(N, n_tasks, output_len)."
            )

    if add_length_axis:
        head = nn.Sequential(head, add_new_axis_module())

    head.n_tasks = n_tasks

    model = lightning_model_cls(
        model_params={"model_type": "BaseModel", "embedding": embedding, "head": head}
    )
    model.activation = activation if activation is not None else nn.Identity()
    model.data_params["tasks"] = tasks_frame.to_dict(orient="list")
    model.data_params["train"] = {"seq_len": int(seq_len)}
    return model


def add_new_axis_module():
    """Return a module that turns ``(N, T)`` into ``(N, T, 1)``.

    Imported lazily so that importing this module does not import torch. The
    class itself lives in `agenticcre.tools._torch_adapters`, because
    ``torch.save`` pickles a module by its import path.
    """
    from agenticcre.tools._torch_adapters import AddNewAxis

    return AddNewAxis()


def _split_sequential(module: Any):
    """Split an ``nn.Sequential`` into (embedding, head, activation)."""
    from torch import nn

    if not isinstance(module, nn.Sequential):
        raise ValueError(
            f"Cannot split a {type(module).__name__} automatically. Pass "
            f"'embedding' and 'head' explicitly: everything up to the final "
            f"linear layer is the embedding, that layer is the head."
        )
    children = list(module)
    linear_positions = [i for i, child in enumerate(children) if isinstance(child, nn.Linear)]
    if not linear_positions:
        raise ValueError(
            "The module has no nn.Linear child, so the head cannot be found. "
            "Pass 'embedding' and 'head' explicitly."
        )
    cut = linear_positions[-1]
    trailing = children[cut + 1:]
    if len(trailing) > 1:
        raise ValueError(
            f"{len(trailing)} layers follow the final nn.Linear, so the split "
            f"between head and activation is ambiguous. Pass 'embedding', "
            f"'head' and 'activation' explicitly."
        )
    activation = trailing[0] if trailing else None
    return nn.Sequential(*children[:cut]), nn.Sequential(children[cut]), activation


def _load_local_checkpoint(lightning_model_cls: Any, path: Path, device: Any):
    """Open a checkpoint file that the user registered, with full unpickling.

    PyTorch 2.6 changed ``torch.load`` to ``weights_only=True``. That mode
    rejects the pickled ``torch.nn`` modules that a gReLU checkpoint stores in
    its hyper-parameters. The user chose this file and put its path in the
    custom-model config, so it is trusted input, and the load runs with
    ``weights_only=False``. The zebrafish path makes the same choice. A
    checkpoint from a source you do not trust must not be registered.

    Newer Lightning accepts ``weights_only`` in ``load_from_checkpoint``. For an
    older Lightning, the function sets the same flag for the duration of the
    call, then restores ``torch.load``.
    """
    import inspect

    loader = lightning_model_cls.load_from_checkpoint
    if "weights_only" in inspect.signature(loader).parameters:
        return loader(str(path), map_location=device, weights_only=False)

    import torch

    original_load = torch.load

    def _trusted_load(*args: Any, **kwargs: Any) -> Any:
        kwargs["weights_only"] = False
        return original_load(*args, **kwargs)

    torch.load = _trusted_load  # type: ignore[assignment]
    try:
        return loader(str(path), map_location=device)
    finally:
        torch.load = original_load  # type: ignore[assignment]


def load_model_from_config(config: Dict[str, Any], device: Any = "cpu", label: str = "model"):
    """Open the checkpoint a config names and return a gReLU ``LightningModel``.

    A config with no ``source`` key is a built-in entry and loads from the gReLU
    model zoo, which is the call the built-in entries have always made.
    """
    source = config.get("source", "huggingface")

    if source == "huggingface":
        from agenticcre.model_runtime import require_grelu_resources

        resources = require_grelu_resources()
        return resources.load_model(
            repo_id=config["repo_id"],
            filename=config["filename"],
            device=device,
        )

    if source == "checkpoint":
        from agenticcre.model_runtime import require_grelu_lightning

        lightning_model_cls = require_grelu_lightning()
        path = Path(config["path"])
        if not path.is_file():
            raise FileNotFoundError(
                f"{label}: checkpoint not found at {path}. Stage the file, or "
                f"correct 'path' in the custom-model config."
            )
        return _load_local_checkpoint(lightning_model_cls, path, device)

    if source == "factory":
        from agenticcre.model_runtime import require_grelu_lightning

        lightning_model_cls = require_grelu_lightning()
        built = _import_callable(config["factory"])()
        tasks_frame = _entry_tasks(config, label)

        if isinstance(built, lightning_model_cls):
            model = built
            if tasks_frame is not None:
                model.data_params["tasks"] = tasks_frame.to_dict(orient="list")
            if "tasks" not in model.data_params:
                raise ValueError(
                    f"{label}: the factory returned a LightningModel without "
                    f"data_params['tasks'], and the config declares no 'tasks'. "
                    f"Cell types cannot be named without a task table."
                )
            model.data_params.setdefault("train", {})
            model.data_params["train"].setdefault("seq_len", int(config["seq_len"]))
            return model

        if tasks_frame is None:
            raise ValueError(
                f"{label}: the factory returned a {type(built).__name__}, so the "
                f"config must declare 'tasks' or 'tasks_csv' to name the outputs."
            )
        return adapt_torch_module(built, tasks=tasks_frame, seq_len=int(config["seq_len"]))

    raise ValueError(
        f"{label}: source={source!r} is not supported. "
        f"Choose one of {list(CUSTOM_MODEL_SOURCES)}."
    )
