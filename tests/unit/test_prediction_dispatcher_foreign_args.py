"""Issue 459: a prediction dispatcher must take every parameter its schema advertises.

predict_activity, filter_celltypes and list_celltypes each advertise one schema.
The schema holds the Decima parameters and the gReLU parameters together. The
functions behind the tools take no **kwargs, so a parameter that belongs to the
other backend used to reach the call and raise TypeError.

The backends in this file have the real signatures and no behavior. A MagicMock
accepts every keyword, so the older dispatcher tests could not fail this way.

The full set of parameters comes from each tool's own schema. The keys that a
backend must drop come from the real function signatures. The expectation code
names only the dispatcher key ``model`` and the two flags in QUIET_FLAGS, so it
follows a schema change.
"""

import copy
import inspect
import json
from types import SimpleNamespace

import pytest

from agenticcre.mcp import prediction_server as ps
from agenticcre.sdk.tools import decima_tools as dt
from agenticcre.sdk.tools import grelu_tools as gt

# dispatcher name -> (core dispatch function, MCP tool, Decima function, gReLU function)
DISPATCHERS = {
    "predict_activity": (
        ps._dispatch_predict, ps.predict_activity_mcp,
        dt.decima_predict, gt.grelu_predict,
    ),
    "filter_celltypes": (
        ps._dispatch_filter_celltypes, ps.filter_celltypes_mcp,
        dt.decima_filter_tasks, gt.grelu_list_celltypes,
    ),
    "list_celltypes": (
        ps._dispatch_list_celltypes, ps.list_celltypes_mcp,
        dt.decima_list_celltypes, gt.grelu_list_celltypes,
    ),
}

# A false value for either flag is a schema default that a client filled in, so it
# carries no request. predict_activity removes it from a gReLU call without a report.
# test_mcp_servers.py::test_grelu_prediction_ignores_false_decima_schema_defaults
# pins that behavior. A true value raises ValueError instead.
QUIET_FLAGS = frozenset({"legacy_scaffold", "return_full"})

# Every model name the dispatchers route. Written out here rather than read
# from the tool schema: the schema's ``model`` field is a free string, because a
# checkpoint registered in configs/custom_models.yaml can be named there and an
# enumeration of the built-in names could never hold it. 'grelu-custom-example'
# stands for such a registration, and must be filtered exactly like a built-in
# gReLU name. The stand-in backends below never load a model, so the name does
# not have to be registered for this test.
DISPATCHER_MODELS = [
    "decima",
    "daniodecima",
    "grelu-borzoi",
    "grelu-catlas",
    "grelu-mpra-gosai",
    "grelu-custom-example",
]

CASES = [(name, model) for name in DISPATCHERS for model in DISPATCHER_MODELS]
CASE_IDS = [f"{name}-{model}" for name, model in CASES]
PREDICT_MODELS = [model for name, model in CASES if name == "predict_activity"]


def _is_grelu(model):
    """The schema names the families itself: ``grelu-*`` selects the gReLU zoo."""
    return model.startswith("grelu-")


def _sample_value(spec):
    """A value for one advertised property, read from that property's own schema."""
    if "default" in spec:
        return spec["default"]
    if "enum" in spec:
        return spec["enum"][0]
    kind = spec["type"][0] if isinstance(spec["type"], list) else spec["type"]
    return {"string": "x", "integer": 1, "number": 1.0, "boolean": False, "array": []}[kind]


def _schema_union(tool):
    """Every property the tool advertises, each with a value."""
    return {
        key: _sample_value(spec)
        for key, spec in tool.input_schema["properties"].items()
    }


def _expectation(name, model):
    """What a correct dispatch of the full union does.

    ``received`` holds the keyword arguments the backend function must get.
    ``reported`` holds the keys the result must name in ignored_args.
    """
    _, tool, decima_fn, grelu_fn = DISPATCHERS[name]
    union = _schema_union(tool)
    backend_fn = grelu_fn if _is_grelu(model) else decima_fn
    accepted = set(inspect.signature(backend_fn).parameters)
    advertised = set(union) - {"model"}
    foreign = advertised - accepted
    quiet = set()
    if name == "predict_activity" and _is_grelu(model):
        quiet = QUIET_FLAGS & foreign
    received = {key: union[key] for key in advertised & accepted}
    if _is_grelu(model):
        received["model"] = model[len("grelu-"):]
    return SimpleNamespace(
        args={**union, "model": model},
        backend_fn=backend_fn,
        received=received,
        reported=sorted(foreign - quiet),
    )


def _stand_in(real_fn, calls):
    """A function with the signature of ``real_fn`` and no behavior.

    ``Signature.bind`` raises the TypeError that a real call raises for an
    unexpected or a missing argument, so the stand-in fails where the real
    function fails.
    """
    signature = inspect.signature(real_fn)

    def stand_in(*args, **kwargs):
        signature.bind(*args, **kwargs)
        calls.append((real_fn.__name__, kwargs))
        return {"stand_in": real_fn.__name__}

    return stand_in


@pytest.fixture
def backends(monkeypatch):
    """Install the stand-ins and return the list of calls they record."""
    calls = []
    decima = SimpleNamespace(**{
        name: _stand_in(getattr(dt, name), calls)
        for name in ("decima_predict", "decima_filter_tasks", "decima_list_celltypes")
    })
    grelu = SimpleNamespace(**{
        name: _stand_in(getattr(gt, name), calls)
        for name in ("grelu_predict", "grelu_list_celltypes")
    })
    monkeypatch.setattr(ps, "_get_decima", lambda: decima)
    monkeypatch.setattr(ps, "_get_grelu", lambda: grelu)
    return calls


@pytest.mark.parametrize("name,model", CASES, ids=CASE_IDS)
def test_dispatcher_takes_the_full_schema_union(backends, name, model):
    dispatch = DISPATCHERS[name][0]
    want = _expectation(name, model)
    assert want.reported, "no key of the union is foreign to this backend: nothing to test"
    args = copy.deepcopy(want.args)

    result = dispatch(args)

    assert args == want.args, "the dispatcher changed the dict of the caller"
    [(called, received)] = backends
    assert called == want.backend_fn.__name__
    assert received == want.received
    assert result["stand_in"] == called
    assert result["ignored_args"] == want.reported
    assert model in result["ignored_args_reason"]


def test_filter_celltypes_with_target_celltype_on_a_grelu_model(backends):
    """The example in issue 459. grelu_list_celltypes takes no target_celltype."""
    result = ps._dispatch_filter_celltypes(
        {"model": "grelu-catlas", "target_celltype": "hepatocyte"}
    )
    assert backends == [("grelu_list_celltypes", {"model": "catlas"})]
    assert result["ignored_args"] == ["target_celltype"]


@pytest.mark.asyncio
@pytest.mark.parametrize("route", ["scheduler", "in_process"])
@pytest.mark.parametrize("model", PREDICT_MODELS)
async def test_predict_activity_sends_no_foreign_key_on_either_route(
    backends, monkeypatch, route, model,
):
    """On the scheduler route a job calls the named function with the payload as sent.

    That route never passes through _dispatch_predict, so it needs the filter too.
    """
    want = _expectation("predict_activity", model)
    sent = []

    async def execute(tool_name, payload, direct_handler=None):
        sent.append((tool_name, dict(payload)))
        if route == "in_process":
            return direct_handler(tool_name, payload)
        inspect.signature(want.backend_fn).bind(**payload)
        return {"route": "scheduler"}

    monkeypatch.setattr(ps, "execute_with_slurm", execute)

    out = await ps.predict_activity_mcp.handler(copy.deepcopy(want.args))

    body = json.loads(out["content"][0]["text"])
    assert sent == [(want.backend_fn.__name__, want.received)]
    assert body["ignored_args"] == want.reported
    if route == "in_process":
        assert [name for name, _ in backends] == [want.backend_fn.__name__]
    else:
        assert backends == [], "the scheduler route must not run the function in process"


@pytest.mark.asyncio
@pytest.mark.parametrize("flag", sorted(QUIET_FLAGS))
async def test_true_decima_flag_on_a_grelu_model_raises_on_both_routes(
    backends, monkeypatch, flag,
):
    async def execute(*args, **kwargs):
        pytest.fail("the call reached the router")

    monkeypatch.setattr(ps, "execute_with_slurm", execute)
    args = {"sequence": "ACGT", "model": "grelu-catlas", flag: True}

    with pytest.raises(ValueError, match="supported only for Decima"):
        ps._dispatch_predict(dict(args))
    with pytest.raises(ValueError, match="supported only for Decima"):
        await ps.predict_activity_mcp.handler(dict(args))


@pytest.mark.parametrize("model", ["decima", "grelu-catlas"])
def test_a_key_that_neither_backend_takes_still_raises(backends, model):
    """Only keys known to belong to the other backend are dropped. A typo stays loud."""
    with pytest.raises(TypeError, match="bogus_key"):
        ps._dispatch_list_celltypes({"model": model, "bogus_key": 1})
