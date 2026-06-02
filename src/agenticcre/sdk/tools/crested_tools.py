"""CREsted (DeepZebraFish) SDK tool wrappers.

OPTIONAL / PHASE 2 / ISOLATED. Thin dispatch layer over agenticcre.oracles.crested.
The loader (and therefore Keras) is imported lazily inside get_crested_loader, so
importing this module is safe in the default gReLu env.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Union

# Cache one loader per model name so repeated tool calls reuse the loaded model.
_LOADERS: Dict[str, Any] = {}


def get_crested_loader(model_name: str = "DeepZebraFish") -> Any:
    """Return a cached CREstedLoader for ``model_name`` (lazy import)."""
    if model_name not in _LOADERS:
        from agenticcre.oracles.crested import CREstedLoader

        _LOADERS[model_name] = CREstedLoader(model_name=model_name)
    return _LOADERS[model_name]


def _json_safe(value: Any) -> Any:
    """Best-effort conversion of model-native outputs into JSON-ish objects."""
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    return value


def crested_predict(
    sequence: Union[str, List[str]],
    celltypes: Optional[List[Union[str, int]]] = None,
    model_name: str = "DeepZebraFish",
    batch_size: int = 128,
) -> Dict[str, Any]:
    """Predict chromatin accessibility for a DNA sequence with CREsted."""
    loader = get_crested_loader(model_name)
    preds = loader.predict(sequence, celltypes=celltypes, batch_size=batch_size)
    return {
        "model": "crested",
        "model_name": model_name,
        "task": "chromatin_accessibility",
        "celltypes": list(celltypes) if celltypes is not None else None,
        "seq_len": loader.seq_len,
        "predictions": _json_safe(preds),
    }


def crested_design(
    target_celltype: Union[str, int],
    n_sequences: int = 1,
    n_mutations: int = 10,
    model_name: str = "DeepZebraFish",
    objective: str = "target",
    off_target_celltypes: Optional[List[Union[str, int]]] = None,
) -> Dict[str, Any]:
    """Design synthetic enhancers for a target class via in-silico evolution.

    Phase 1 exposes only the fixed ISE knobs above; the loader's ``design``
    accepts ``**kwargs`` for advanced/version-specific ISE options, but those are
    intentionally not surfaced at the tool/MCP/CLI layer until the GPU smoke test
    confirms the live CREsted signature.
    """
    loader = get_crested_loader(model_name)
    result = loader.design(
        target_celltype,
        n_sequences=n_sequences,
        n_mutations=n_mutations,
        objective=objective,
        off_target_celltypes=off_target_celltypes,
    )
    return {
        "model": "crested",
        "model_name": model_name,
        "method": "in_silico_evolution",
        "target_celltype": target_celltype,
        "n_sequences": n_sequences,
        "n_mutations": n_mutations,
        "seq_len": loader.seq_len,
        "sequences": _json_safe(result),
        "objective": objective,
        "off_target_celltypes": list(off_target_celltypes) if off_target_celltypes else None,
    }


def crested_list_celltypes(
    contains: Optional[str] = None,
    model_name: str = "DeepZebraFish",
    max_rows: int = 200,
) -> Dict[str, Any]:
    """List the model's output classes (639 for DeepZebraFish), optionally filtered."""
    loader = get_crested_loader(model_name)
    classes = loader.classes
    matches = [
        {"index": i, "name": name}
        for i, name in enumerate(classes)
        if contains is None or contains.lower() in name.lower()
    ]
    return {
        "model": "crested",
        "model_name": model_name,
        "n_classes_total": len(classes),
        "n_matched": len(matches),
        "classes": matches[:max_rows],
    }


TOOL_FUNCTIONS = {
    "crested_predict": crested_predict,
    "crested_design": crested_design,
    "crested_list_celltypes": crested_list_celltypes,
}


def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch a CREsted tool call by name."""
    fn = TOOL_FUNCTIONS.get(tool_name)
    if fn is None:
        return {"error": f"Unknown CREsted tool: {tool_name}"}
    try:
        return fn(**tool_input)
    except Exception as exc:  # noqa: BLE001 - surface as structured error
        return {"error": str(exc), "tool_name": tool_name}


CRESTED_TOOL_SCHEMAS = [
    {
        "name": "crested_predict",
        "description": (
            "Predict cell-type-specific chromatin ACCESSIBILITY (not expression) "
            "for a DNA sequence using the CREsted DeepZebraFish model."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {"type": ["string", "array"], "items": {"type": "string"}},
                "celltypes": {"type": "array", "items": {"type": ["string", "integer"]}},
                "model_name": {"type": "string", "default": "DeepZebraFish"},
                "batch_size": {"type": "integer", "default": 128},
            },
            "required": ["sequence"],
        },
    },
    {
        "name": "crested_design",
        "description": (
            "Design synthetic enhancer sequences for a target zebrafish "
            "cell-type class via CREsted in-silico evolution."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {"type": ["string", "integer"]},
                "n_sequences": {"type": "integer", "default": 1},
                "n_mutations": {"type": "integer", "default": 10},
                "model_name": {"type": "string", "default": "DeepZebraFish"},
                "objective": {
                    "type": "string",
                    "enum": ["target", "simple_gap", "log_gap"],
                    "default": "target",
                },
                "off_target_celltypes": {
                    "type": "array",
                    "items": {"type": ["string", "integer"]},
                },
            },
            "required": ["target_celltype"],
        },
    },
    {
        "name": "crested_list_celltypes",
        "description": (
            "List the DeepZebraFish output classes (639 cell-type x timepoint), "
            "optionally filtered by a substring."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "contains": {"type": "string"},
                "model_name": {"type": "string", "default": "DeepZebraFish"},
                "max_rows": {"type": "integer", "default": 200},
            },
            "required": [],
        },
    },
]


__all__ = [
    "get_crested_loader",
    "crested_predict",
    "crested_design",
    "crested_list_celltypes",
    "handle_tool_call",
    "TOOL_FUNCTIONS",
    "CRESTED_TOOL_SCHEMAS",
]
