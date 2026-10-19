"""Stage defaults and stage validation must follow the CONFIGURED checkpoint.

THE DEFECT THESE TESTS PIN, measured on this tree 2026-09-17 with the DanioCell
checkpoint configured (``configs/paths.yaml`` key ``decima_checkpoint``,
``hparams.yaml n_tasks=1047``):

    >>> tools.filter_celltypes("midbrain-hindbrain boundary")   # default "16hpf"
    OK Filtered tasks for midbrain-hindbrain boundary at 16hpf
      Target tasks: 0
      Background tasks: 0

Zero target heads, zero background heads, and nothing raised. The DanioCell
stage vocabulary holds hpf RANGES and no ``<n>hpf`` string at all, so the
hardcoded ``"16hpf"`` default matched no row. The same call in the bin that
contains 16 hpf returns 1 target / 73 background.

A green zero is worse than an exception: a grounding call that falls back to the
default reads as "this cell type has no head at this stage", so the agent drops
a real cell type and moves on. Two properties are asserted here, and the second
is the one that matters:

  1. no reachable stage default is a string from the other checkpoint;
  2. a stage outside the configured vocabulary RAISES, naming the stage and
     listing the vocabulary, instead of coming back as an empty split.

No GPU and no checkpoint file: ``$AGENTICCRE_ZEBRAFISH_CHECKPOINT`` selects the
configured checkpoint for detection, and the one end-to-end call runs against a
hand-built task table.
"""

import importlib
import inspect
import os
from typing import Any, Dict, List

import pandas as pd
import pytest

ENV_CKPT = "AGENTICCRE_ZEBRAFISH_CHECKPOINT"
ENV_CKPT_DIR = "DECIMA_CHECKPOINT_DIR"
ENV_EPS = "AGENTICCRE_RATIO_EPSILON"

# The wrapper functions whose signature default a caller can reach.
STAGE_BEARING_WRAPPERS = (
    "decima_predict",
    "decima_filter_tasks",
    "decima_optimize",
    "decima_list_celltypes",
)


def _reload_modules():
    """Reimport every module that freezes a stage default at import time.

    The MCP schemas are built by ``@tool`` decorators when the server module is
    imported, so a test that changes the configured checkpoint has to reimport
    them or it reads the schema of whichever checkpoint was configured first.
    """
    import agenticcre.sdk.tools.decima_tools as decima_tools

    decima_tools = importlib.reload(decima_tools)
    import agenticcre.mcp.prediction_server as prediction_server

    prediction_server = importlib.reload(prediction_server)
    import agenticcre.mcp.optimization_server as optimization_server

    optimization_server = importlib.reload(optimization_server)
    return decima_tools, prediction_server, optimization_server


@pytest.fixture
def configure(monkeypatch):
    """Configure a checkpoint, then hand back the freshly imported modules."""
    # Captured BEFORE anything is overridden. The teardown below reloads the
    # server modules, and a reload bakes whatever the environment says at that
    # moment into every MCP schema for the rest of the session. Popping the
    # variables instead of restoring them discarded an operator's real setting
    # and left nine tools advertising a checkpoint nobody had configured, which
    # turned all 18 tests in test_stage_list_surface.py red whenever this file
    # ran first. monkeypatch restores these too, but only AFTER this teardown,
    # and no reload follows it.
    ambient = {name: os.environ.get(name) for name in (ENV_CKPT, ENV_CKPT_DIR)}

    def _configure(checkpoint: str):
        if checkpoint == "undetermined":
            monkeypatch.delenv(ENV_CKPT, raising=False)
            # A path with no hparams.yaml: detection fails with a reason
            # instead of falling back to a vocabulary.
            monkeypatch.setenv(ENV_CKPT_DIR, "/nonexistent/decima/checkpoint")
        else:
            monkeypatch.setenv(ENV_CKPT, checkpoint)
        return _reload_modules()

    yield _configure
    # Leave the process holding the real configuration, so a later test file in
    # the same session does not inherit this one's override.
    for name, value in ambient.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
    _reload_modules()


def _schema_stage_props(module) -> Dict[str, Dict[str, Any]]:
    """Every ``timepoint`` property in a module's MCP tool schemas."""
    out: Dict[str, Dict[str, Any]] = {}
    for name in dir(module):
        obj = getattr(module, name)
        schema = getattr(obj, "input_schema", None)
        if isinstance(schema, dict) and isinstance(schema.get("properties"), dict):
            prop = schema["properties"].get("timepoint")
            if isinstance(prop, dict):
                out[f"{module.__name__}.{name}"] = prop
    return out


def _api_stage_props(decima_tools) -> Dict[str, Dict[str, Any]]:
    """Every ``timepoint`` property in DECIMA_TOOL_SCHEMAS."""
    out: Dict[str, Dict[str, Any]] = {}
    for entry in decima_tools.DECIMA_TOOL_SCHEMAS:
        prop = entry.get("input_schema", {}).get("properties", {}).get("timepoint")
        if isinstance(prop, dict):
            out[f"DECIMA_TOOL_SCHEMAS[{entry['name']}]"] = prop
    return out


def _all_stage_props(decima_tools, prediction_server, optimization_server):
    props = _api_stage_props(decima_tools)
    props.update(_schema_stage_props(prediction_server))
    props.update(_schema_stage_props(optimization_server))
    assert props, "found no timepoint schema property at all; the probe is broken"
    return props


def _signature_defaults(decima_tools) -> Dict[str, Any]:
    out = {}
    for name in STAGE_BEARING_WRAPPERS:
        func = getattr(decima_tools, name)
        out[name] = inspect.signature(func).parameters["timepoint"].default
    return out


def _fake_tools(decima_tools, monkeypatch):
    """A tools object with a hand-built DanioCell-shaped task table.

    Two cell types, two stage bins, V3 column names. Enough to show that a
    stage outside the vocabulary raises before any model is touched, and that a
    genuine empty bin still returns counts.
    """
    task_df = pd.DataFrame(
        [
            {"identity.super": "notochord", "stage.group": "14-21"},
            {"identity.super": "notochord", "stage.group": "24-34"},
            {"identity.super": "myotome", "stage.group": "14-21"},
            {"identity.super": "myotome", "stage.group": "24-34"},
        ]
    )

    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    tools.model = object()  # makes _load_model() a no-op: no GPU, no checkpoint
    tools.task_df = task_df
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda *a, **k: tools)
    return tools


# ---------------------------------------------------------------------------
# The two central assertions
# ---------------------------------------------------------------------------

def test_no_reachable_stage_default_is_a_foreign_literal_under_daniocell(configure):
    """Under a DanioCell config, every reachable stage default is a real bin.

    This is the test that fails against the pre-fix code: there, all of these
    are the literal "16hpf", which matches zero heads on DanioCell.
    """
    decima_tools, prediction_server, optimization_server = configure("daniocell")
    from agenticcre.sdk.tools.atlas_tools import DANIOCELL_STAGE_GROUPS

    allowed = {s.strip() for s in DANIOCELL_STAGE_GROUPS}

    # 1. schema defaults, which are what an agent reads
    offenders = []
    for where, prop in _all_stage_props(
        decima_tools, prediction_server, optimization_server
    ).items():
        default = prop.get("default")
        if default is None:
            offenders.append(f"{where}: no default under a determined checkpoint")
        elif str(default).strip() not in allowed:
            offenders.append(f"{where}: default={default!r}")
    assert not offenders, (
        "stage defaults that match ZERO DanioCell heads: " + "; ".join(offenders)
    )

    # 2. wrapper signature defaults, which are what a Python caller reaches
    for name, default in _signature_defaults(decima_tools).items():
        assert not isinstance(default, str), (
            f"{name}(timepoint=...) still defaults to the hardcoded stage "
            f"{default!r}; it must default to the sentinel so the default is "
            "resolved from the configured checkpoint"
        )
        assert isinstance(default, type(decima_tools.STAGE_UNSET)), (
            f"{name}(timepoint=...) default is {default!r}, expected STAGE_UNSET"
        )

    # 3. the handler named in the defect report, which built its own default
    resolved = decima_tools.resolve_stage()
    assert resolved.strip() in allowed
    assert "hpf" not in resolved
    # And the spelling handed out is the checkpoint's own, padding included.
    assert resolved in DANIOCELL_STAGE_GROUPS


def test_out_of_vocabulary_stage_raises_and_names_the_vocabulary(configure, monkeypatch):
    """A wrong stage string must be an error, never an empty split."""
    decima_tools, _, _ = configure("daniocell")
    from agenticcre.sdk.tools.atlas_tools import DANIOCELL_STAGE_GROUPS

    with pytest.raises(decima_tools.StageVocabularyError) as excinfo:
        decima_tools.resolve_stage("16hpf")
    message = str(excinfo.value)
    assert "16hpf" in message, "the error must name the stage that was rejected"
    assert "daniocell" in message.lower(), "the error must name the checkpoint"
    for stage in DANIOCELL_STAGE_GROUPS:
        assert repr(stage) in message or stage.strip() in message, (
            f"the error must list the valid vocabulary; {stage!r} is missing"
        )

    # A list is checked element by element.
    with pytest.raises(decima_tools.StageVocabularyError) as excinfo:
        decima_tools.resolve_stage([" 14-21", "16hpf"])
    assert "16hpf" in str(excinfo.value)

    # End to end: zero-of-zero must be unreachable through a bad stage string.
    _fake_tools(decima_tools, monkeypatch)
    with pytest.raises(decima_tools.StageVocabularyError):
        decima_tools.decima_filter_tasks("notochord", "16hpf")

    # ...while a GENUINE empty target in a real bin still returns counts, and
    # says which vocabulary it was measured against.
    result = decima_tools.decima_filter_tasks("notochord", " 36-46")
    assert result["target_count"] == 0
    assert result["background_count"] == 0
    assert result["checkpoint"] == "daniocell"
    # The caller's spelling is reported back unchanged; only matching strips.
    assert result["timepoint"] == " 36-46"


# ---------------------------------------------------------------------------
# Per-checkpoint behaviour
# ---------------------------------------------------------------------------

def test_daniocell_default_is_the_bin_that_contains_16_hpf(configure):
    decima_tools, _, _ = configure("daniocell")
    from agenticcre.sdk.tools.atlas_tools import DANIOCELL_STAGE_GROUPS

    default = decima_tools.default_stage()
    assert default == " 14-21", (
        "the DanioCell bin containing 16 hpf is ' 14-21'; got " + repr(default)
    )
    # Derived from the single source of truth, not written again here.
    assert default in DANIOCELL_STAGE_GROUPS
    info = decima_tools.checkpoint_stage_vocabulary()
    assert info["checkpoint"] == "daniocell"
    assert info["vocabulary"] == list(DANIOCELL_STAGE_GROUPS)
    assert info["ranges"] is True


def test_zebrahub_config_keeps_16hpf_and_rejects_daniocell_bins(configure):
    decima_tools, prediction_server, optimization_server = configure("zebrahub")
    from agenticcre.sdk.prompts import ZEBRAHUB_DECIMA_TIMEPOINTS

    assert decima_tools.default_stage() == "16hpf"
    assert decima_tools.default_stage() in ZEBRAHUB_DECIMA_TIMEPOINTS
    assert decima_tools.resolve_stage() == "16hpf"
    assert decima_tools.resolve_stage("24hpf") == "24hpf"

    # Every schema default follows the configured checkpoint, not the other one.
    for where, prop in _all_stage_props(
        decima_tools, prediction_server, optimization_server
    ).items():
        assert prop.get("default") in ZEBRAHUB_DECIMA_TIMEPOINTS, where

    # A DanioCell bin is out of vocabulary here, and so is the phantom 18hpf.
    for bad in (" 24-34", "14-21", "18hpf"):
        with pytest.raises(decima_tools.StageVocabularyError) as excinfo:
            decima_tools.resolve_stage(bad)
        assert "zebrahub" in str(excinfo.value).lower()


def test_detection_failure_refuses_rather_than_guessing_a_default(configure):
    decima_tools, prediction_server, optimization_server = configure("undetermined")

    info = decima_tools.checkpoint_stage_vocabulary()
    assert info["checkpoint"] == "undetermined"
    assert info["default"] is None
    assert info["reason"], "a refusal must carry a reason"

    with pytest.raises(decima_tools.StageCheckpointUndeterminedError) as excinfo:
        decima_tools.resolve_stage()
    message = str(excinfo.value)
    assert "could not be determined" in message
    assert info["reason"] in message
    assert ENV_CKPT in message, "the error must say how to resolve the refusal"

    # No schema may advertise a stage default nobody has checked.
    for where, prop in _all_stage_props(
        decima_tools, prediction_server, optimization_server
    ).items():
        assert "default" not in prop, (
            f"{where} still advertises default={prop.get('default')!r} with the "
            "checkpoint undetermined"
        )
        assert "NOT DETERMINED" in prop["description"], where

    # An EXPLICIT stage still passes through: there is no vocabulary to check
    # it against, and the caller named it deliberately.
    assert decima_tools.resolve_stage(" 24-34") == " 24-34"
    assert decima_tools.resolve_stage(["a", "b"]) == ["a", "b"]


# ---------------------------------------------------------------------------
# The stage LIST surface, which all twelve batch tasks use
# ---------------------------------------------------------------------------

def test_stage_list_stays_first_class_after_the_default_change(configure):
    decima_tools, prediction_server, optimization_server = configure("daniocell")

    for where, prop in _all_stage_props(
        decima_tools, prediction_server, optimization_server
    ).items():
        types = prop.get("type")
        assert isinstance(types, list) and "array" in types and "string" in types, (
            f"{where} accepts type={types!r}; the default change must not "
            "narrow the stage surface back to a single string"
        )
        assert prop.get("items") == {"type": "string"}, where

    four_bins = [" 10-12", " 14-21", " 24-34", " 36-46"]
    resolved = decima_tools.resolve_stage(four_bins)
    # Shape, order AND spelling survive: a padded list in is that list out, so
    # the trajectory CSV name and result["timepoint"] are unchanged.
    assert resolved == four_bins
    assert isinstance(resolved, list)
    # The trimmed spelling of the same bins is equally accepted.
    assert decima_tools.resolve_stage([b.strip() for b in four_bins]) == [
        b.strip() for b in four_bins
    ]

    # A stage TRAJECTORY keeps order and repeats, unlike a stage set.
    trajectory = decima_tools.validate_stage_sequence(
        [" 14-21", " 24-34", " 24-34", " 36-46"]
    )
    assert trajectory == [" 14-21", " 24-34", " 24-34", " 36-46"]
    with pytest.raises(decima_tools.StageVocabularyError):
        decima_tools.validate_stage_sequence([" 14-21", "16hpf"])


def test_stage_descriptions_state_the_configured_vocabulary(configure):
    """The description is what the agent acts on, so it must not be stale."""
    for checkpoint, own_source, other_source in (
        ("daniocell", "DANIOCELL_STAGE_GROUPS", "ZEBRAHUB_DECIMA_TIMEPOINTS"),
        ("zebrahub", "ZEBRAHUB_DECIMA_TIMEPOINTS", "DANIOCELL_STAGE_GROUPS"),
    ):
        decima_tools, prediction_server, optimization_server = configure(checkpoint)
        from agenticcre.sdk.prompts import ZEBRAHUB_DECIMA_TIMEPOINTS
        from agenticcre.sdk.tools.atlas_tools import DANIOCELL_STAGE_GROUPS

        vocabularies = {
            "DANIOCELL_STAGE_GROUPS": list(DANIOCELL_STAGE_GROUPS),
            "ZEBRAHUB_DECIMA_TIMEPOINTS": list(ZEBRAHUB_DECIMA_TIMEPOINTS),
        }
        own: List[str] = vocabularies[own_source]
        other: List[str] = vocabularies[other_source]

        for where, prop in _all_stage_props(
            decima_tools, prediction_server, optimization_server
        ).items():
            description = prop["description"]
            assert checkpoint in description.lower(), (
                f"{where} does not name the configured checkpoint"
            )
            for stage in own:
                assert repr(stage) in description, (
                    f"{where} omits the configured stage {stage!r}"
                )
            for stage in other:
                assert repr(stage) not in description, (
                    f"{where} quotes {stage!r} from the checkpoint that is NOT "
                    "configured; those strings match zero heads"
                )


def test_prediction_tool_descriptions_drop_the_stale_head_count(configure):
    """"304 zebrafish cell types" is the Zebrahub head count, and a mislabel."""
    _, prediction_server, _ = configure("daniocell")
    for name in ("decima_predict_mcp", "predict_activity_mcp"):
        obj = getattr(prediction_server, name)
        text = getattr(obj, "description", "") or ""
        schema_text = repr(getattr(obj, "input_schema", {}))
        assert "304" not in text + schema_text, (
            f"{name} still advertises 304 heads while daniocell (1047) is "
            "configured"
        )


# ---------------------------------------------------------------------------
# ratio_epsilon
# ---------------------------------------------------------------------------

def test_ratio_epsilon_is_reachable_and_carries_the_package_default(configure):
    decima_tools, _, optimization_server = configure("daniocell")
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    package_default = inspect.signature(
        ZebrafishDecimaTools.optimize_sequence
    ).parameters["ratio_epsilon"].default
    assert decima_tools.default_ratio_epsilon() == package_default

    # First-class on every tool where the objective is reachable.
    for obj_name in (
        "decima_optimize_mcp",
        "decima_optimize_seeds_mcp",
        "optimize_sequence_mcp",
    ):
        props = getattr(optimization_server, obj_name).input_schema["properties"]
        assert "ratio_epsilon" in props, obj_name
        assert props["ratio_epsilon"]["default"] == package_default, obj_name

    api = {e["name"]: e for e in decima_tools.DECIMA_TOOL_SCHEMAS}
    assert "ratio_epsilon" in api["decima_optimize"]["input_schema"]["properties"]

    # The wrapper takes it, and None means "the package default".
    params = inspect.signature(decima_tools.decima_optimize).parameters
    assert "ratio_epsilon" in params
    assert params["ratio_epsilon"].default is None


def test_ratio_epsilon_env_override_is_a_zero_line_change(configure, monkeypatch):
    decima_tools, _, _ = configure("daniocell")
    monkeypatch.setenv(ENV_EPS, "0.01")
    assert decima_tools.default_ratio_epsilon() == 0.01
    assert decima_tools.ratio_epsilon_schema_field()["default"] == 0.01
    # A typo must fail loud, not silently fall back to the package default.
    monkeypatch.setenv(ENV_EPS, "not-a-number")
    with pytest.raises(ValueError, match=ENV_EPS):
        decima_tools.default_ratio_epsilon()
    # Unset before the `configure` teardown reimports the modules: that import
    # builds the schemas, which would hit the same refusal.
    monkeypatch.delenv(ENV_EPS, raising=False)


# ---------------------------------------------------------------------------
# The handler named in the defect report
# ---------------------------------------------------------------------------

def test_seeds_handler_resolves_the_stage_before_submitting_anything(configure):
    """``optimization_server.py`` built its own ``args.get("timepoint", "16hpf")``.

    Every seed in the run shares the stage, so a fallback to a string that
    matches no head produced N zero-target/zero-background jobs at once. The
    stage must resolve, be echoed back, reach every seed, and a wrong one must
    refuse before a single job is submitted.
    """
    import asyncio

    _, _, optimization_server = configure("daniocell")
    submitted = []

    async def _fake_slurm(tool_name, tool_input):
        submitted.append((tool_name, tool_input))
        return {"best_score": 0.0}

    optimization_server.execute_with_slurm = _fake_slurm
    seeds = [
        {"max_iterations": 1, "start_sequence": "ACGT" * 50},
        {"max_iterations": 1, "start_sequence": "TGCA" * 50},
        {"max_iterations": 1, "start_sequence": "GGCC" * 50},
        {"max_iterations": 1},  # the random start: three peak seeds plus one
    ]

    async def _submit(extra):
        payload = {"target_celltype": "midbrain-hindbrain boundary", "seeds": seeds}
        payload.update(extra)
        result = await optimization_server.decima_optimize_seeds_mcp.handler(payload)
        await asyncio.sleep(0.05)  # let the fire-and-forget tasks run
        import json as _json

        return _json.loads(result["content"][0]["text"])

    # No stage argument: the configured default, on every seed.
    submitted.clear()
    echoed = asyncio.run(_submit({}))
    assert echoed["timepoint"] == " 14-21"
    assert echoed["ratio_epsilon"] == pytest.approx(0.1)
    assert len(submitted) == len(seeds)
    assert {args["timepoint"] for _, args in submitted} == {" 14-21"}

    # The four batch bins as a LIST reach every seed unflattened.
    submitted.clear()
    four_bins = [" 10-12", " 14-21", " 24-34", " 36-46"]
    echoed = asyncio.run(_submit({"timepoint": four_bins, "ratio_epsilon": 0.01}))
    assert echoed["timepoint"] == four_bins
    for _, args in submitted:
        assert args["timepoint"] == four_bins
        assert args["ratio_epsilon"] == pytest.approx(0.01)

    # A stage outside the vocabulary refuses BEFORE anything is submitted.
    submitted.clear()
    with pytest.raises(
        __import__("agenticcre.sdk.tools.decima_tools", fromlist=["x"]).StageVocabularyError
    ):
        asyncio.run(_submit({"timepoint": "16hpf"}))
    assert submitted == [], "a bad stage must not submit any job"


def test_every_pass_through_handler_injects_the_resolved_stage(configure):
    """A JSON-schema default is documentation; the MCP layer does not inject it.

    Six tool functions behind these handlers still carry
    ``timepoint: str = "16hpf"`` in their own signature
    (sdk/tools/ledidi_tools.py:313,805,937,
    sdk/tools/similarity_optimize_tools.py:71,163,
    sdk/tools/multi_init_tools.py:120). An omitted ``timepoint`` arrives as an
    absent key, so without an explicit injection here the schema default the
    agent reads and the stage that actually runs are different strings.
    """
    import asyncio

    decima_tools, _, optimization_server = configure("daniocell")

    def decima_tools_module():
        return decima_tools

    seen = []

    async def _fake_slurm(tool_name, tool_input):
        seen.append((tool_name, tool_input))
        return {"ok": True}

    async def _fake_direct(func, **kwargs):
        seen.append((getattr(func, "__name__", "direct"), kwargs))
        return {"ok": True}

    optimization_server.execute_with_slurm = _fake_slurm
    optimization_server.execute_direct = _fake_direct

    handlers = {
        "similarity_optimize_mcp": {"target_celltype": "notochord",
                                    "start_sequence": "ACGT"},
        "get_similarity_weights_mcp": {"target_celltype": "notochord"},
        "multi_init_optimize_mcp": {"target_celltype": "notochord",
                                    "seed_sequences": []},
        "ledidi_edit_mcp": {"sequence": "ACGT", "target_celltype": "notochord"},
        "ledidi_optimize_mcp": {"target_celltype": "notochord"},
        "ledidi_compare_to_ism_mcp": {"sequence": "ACGT",
                                      "target_celltype": "notochord"},
    }
    for name, payload in handlers.items():
        seen.clear()
        asyncio.run(getattr(optimization_server, name).handler(dict(payload)))
        assert len(seen) == 1, name
        _, forwarded = seen[0]
        assert forwarded["timepoint"] == " 14-21", (
            f"{name} forwarded timepoint={forwarded.get('timepoint')!r}; the "
            "tool function's own '16hpf' default would have fired"
        )

    # The two decima-routing handlers are deliberately NOT wrapped: they reach
    # decima_optimize, whose own default is the sentinel, so they forward the
    # absent key and the wrapper resolves it. Injecting there would reject a
    # caller's explicit stage before the tool that owns the vocabulary sees it.
    for name in ("decima_optimize_mcp", "optimize_sequence_mcp"):
        seen.clear()
        payload = {"target_celltype": "notochord"}
        if name == "optimize_sequence_mcp":
            payload["model"] = "decima"
        asyncio.run(getattr(optimization_server, name).handler(payload))
        assert "timepoint" not in seen[0][1], name
    # ...and the wrapper's own default is the configured bin, so the stage that
    # runs is the same either way.
    assert decima_tools_module().resolve_stage() == " 14-21"

    # A bad stage refuses at the MCP boundary for the six wrapped handlers,
    # before anything is submitted.
    seen.clear()
    from agenticcre.sdk.tools.decima_tools import StageVocabularyError

    with pytest.raises(StageVocabularyError):
        asyncio.run(optimization_server.ledidi_edit_mcp.handler(
            {"sequence": "ACGT", "target_celltype": "notochord",
             "timepoint": "16hpf"}
        ))
    assert seen == [], "a bad stage must not reach the executor"


# ---------------------------------------------------------------------------
# The derivation, so no third stage literal is introduced
# ---------------------------------------------------------------------------

def test_the_default_is_derived_not_written_twice(configure):
    decima_tools, _, _ = configure("daniocell")
    span = decima_tools._stage_span_hpf
    assert span("16hpf") == (16.0, 16.0)
    assert span("2dpf") == (48.0, 48.0)
    assert span(" 14-21") == (14.0, 21.0)
    assert span("120") == (120.0, 120.0)
    assert span("not-a-stage") is None

    # One rule, both vocabularies.
    from agenticcre.sdk.prompts import ZEBRAHUB_DECIMA_TIMEPOINTS
    from agenticcre.sdk.tools.atlas_tools import DANIOCELL_STAGE_GROUPS

    pick = decima_tools._stage_covering_hour
    assert pick(list(DANIOCELL_STAGE_GROUPS), 16.0) == " 14-21"
    assert pick(list(ZEBRAHUB_DECIMA_TIMEPOINTS), 16.0) == "16hpf"
    assert pick(list(ZEBRAHUB_DECIMA_TIMEPOINTS), 18.0) is None
