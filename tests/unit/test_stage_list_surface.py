"""The agent-facing surface must accept a stage LIST, not only one stage.

The runtime has taken a stage list since the four-bin DanioCell batch landed:
``_normalize_stage`` / ``_stage_mask`` / ``resolve_targets`` in
``agenticcre.tools.zebrafish_decima_tools`` all declare
``Optional[Union[str, List[str]]]``, and ``resolve_targets`` keys one target
group per (cell type, stage) once more than one stage is asked for.

That branch was unreachable from the agent. Measured on this tree before the
change:

- every ``timepoint`` property in ``mcp/optimization_server.py`` declared
  ``{"type": "string"}`` (9 tools);
- every stage parameter in ``sdk/tools/decima_tools.py`` was annotated ``str``,
  and its three ``DECIMA_TOOL_SCHEMAS`` stage properties were ``"string"``
  (``decima_predict`` had no stage property at all);
- the auto-named trajectory CSV f-stringed the raw argument, so a stage list
  produced a 116-character filename holding brackets, quotes, commas and
  spaces, and put back the padded spelling the normaliser strips elsewhere.

Every assertion below fails against that state. No GPU, no checkpoint: the
schema and annotation checks import nothing heavy, and the two end-to-end
checks drive ``decima_optimize`` against a stand-in oracle.

RE-POINTED 2026-09-18, after the stage surface became CHECKPOINT-AWARE. Three
of the assertions here had frozen the old single-checkpoint literals:

- the schema default was asserted to be ``"16hpf"``. It is now whatever the
  CONFIGURED checkpoint's vocabulary supplies (``' 14-21'`` on DanioCell), and
  nothing at all when no checkpoint can be determined. The literal was a
  Zebrahub label, so on the DanioCell checkpoint this batch drives it named a
  stage that matches ZERO heads;
- the annotation was asserted to be exactly ``Union[str, List[str]]``. It grew
  a fourth member, the ``STAGE_UNSET`` sentinel, which is what lets an omitted
  stage resolve per checkpoint instead of defaulting to a literal. A list is
  still admitted, so the property this file exists for is unchanged and is now
  asserted over the Union's MEMBERS;
- two single-stage fixtures passed ``"16hpf"`` and now take their stage from
  the configured checkpoint's own vocabulary.

Refusal of an out-of-vocabulary stage is pinned in
``test_decima_predict_celltype_guard.py``, not here.
"""
from __future__ import annotations

import inspect
import typing
from datetime import datetime

import numpy as np
import pytest

import importlib

from agenticcre.mcp import optimization_server as opt_server
from agenticcre.sdk.tools import decima_tools


# The four DanioCell bins that fall inside 10-48 hpf, in the padded spelling
# `atlas_tools.DANIOCELL_STAGE_GROUPS` hands the agent.
FOUR_BINS = [" 10-12", " 14-21", " 24-34", " 36-46"]
CELLTYPE = "midbrain-hindbrain boundary"

# Tools in optimization_server.py that take a stage. `timepoints` (the temporal
# -pattern trajectory) and `peak_timepoint` are a different feature and are not
# part of this surface.
SOFTMIN_TOOLS = {"decima_optimize", "decima_optimize_seeds", "optimize_sequence"}
POOLED_TOOLS = {
    "similarity_optimize", "get_similarity_weights", "multi_init_optimize",
    "ledidi_edit", "ledidi_optimize", "ledidi_compare_to_ism",
}
STAGE_TOOLS = SOFTMIN_TOOLS | POOLED_TOOLS

STAGE_FUNCTIONS = (
    "decima_predict", "decima_filter_tasks", "decima_optimize",
    "decima_list_celltypes",
)


@pytest.fixture
def daniocell(monkeypatch):
    """Pin the CONFIGURED checkpoint to DanioCell, the one this batch drives.

    ``_detect_checkpoint`` is the seam the runtime documents for this
    (``decima_tools.py:226-236``): no checkpoint file is read. Without the pin
    every stage literal in this file would depend on whatever checkpoint the
    machine happens to have configured, and the four-bin tests would be red on
    a Zebrahub box for a reason that has nothing to do with the stage surface.

    The two schema tests deliberately do NOT take this fixture: an MCP schema
    is built when its module is imported, so it carries the checkpoint that was
    configured then, and those tests compare it against the live configuration.
    """
    monkeypatch.setattr(
        decima_tools,
        "_detect_checkpoint",
        lambda: {"checkpoint": "daniocell", "reason": "pinned by test",
                 "path": None},
    )
    info = decima_tools.checkpoint_stage_vocabulary()
    assert info["checkpoint"] == "daniocell", "the pin did not take"
    assert info["default"] in info["vocabulary"]
    return info


def _unpadded_stage(info) -> str:
    """A vocabulary label that carries no padding, for a byte-exact filename."""
    for label in info["vocabulary"]:
        if label == label.strip():
            return label
    raise AssertionError("every label of this vocabulary is padded")


def _server_stage_props():
    """{tool name: the tool's `timepoint` property} for every MCP tool here.

    Reloads the server module first. The ``@tool`` decorators bake the
    configured checkpoint's stage default and vocabulary into each schema AT
    IMPORT, and this module is imported at line 53, before
    ``_declare_daniocell_checkpoint`` pins the checkpoint. Reading the schema
    without a reload compares this file's DanioCell expectations against
    whichever checkpoint the machine happened to have: green on a DanioCell
    box, red on a Zebrahub one, and red in CI where none is configured.
    """
    module = importlib.reload(opt_server)
    out = {}
    for obj in vars(module).values():
        if type(obj).__name__ != "SdkMcpTool":
            continue
        prop = obj.input_schema.get("properties", {}).get("timepoint")
        if prop is not None:
            out[obj.name] = prop
    return out


def _admits_array(prop) -> bool:
    declared = prop.get("type")
    types = declared if isinstance(declared, list) else [declared]
    return "array" in types


# ---------------------------------------------------------------------------
# 1. The JSON schema an agent is handed
# ---------------------------------------------------------------------------

def test_every_stage_taking_mcp_tool_is_still_discovered():
    """Guards the rest of this file: a renamed tool must not shrink coverage."""
    assert set(_server_stage_props()) == STAGE_TOOLS


@pytest.mark.parametrize("name", sorted(STAGE_TOOLS))
def test_mcp_schema_admits_a_stage_array(name):
    prop = _server_stage_props()[name]
    assert _admits_array(prop), f"{name}.timepoint rejects an array: {prop['type']!r}"
    assert "string" in prop["type"], f"{name}.timepoint dropped the string form"
    assert prop.get("items", {}).get("type") == "string"

    # The DEFAULT is checkpoint-aware, so the contract is not a string but a
    # relation: the schema advertises the configured checkpoint's own default,
    # that label is in that checkpoint's vocabulary, and the runtime's own
    # validator accepts it. The pre-change literal "16hpf" fails the last two
    # against DanioCell, which is how a default that matched zero heads reached
    # nine agent-facing tools.
    info = decima_tools.checkpoint_stage_vocabulary()
    if info["default"] is None:
        assert "default" not in prop, (
            f"{name}.timepoint advertises default {prop.get('default')!r} while "
            f"the checkpoint is undetermined ({info['reason']})"
        )
    else:
        assert prop.get("default") == info["default"], (
            f"{name}.timepoint default {prop.get('default')!r} is not the "
            f"{info['checkpoint']} default {info['default']!r}"
        )
        assert prop["default"] in info["vocabulary"]
        assert decima_tools.resolve_stage(prop["default"]) == prop["default"]


@pytest.mark.parametrize("name", sorted(STAGE_TOOLS))
def test_mcp_description_tells_the_agent_a_list_is_accepted(name):
    """The description is what the agent reads, so it carries the instruction."""
    desc = _server_stage_props()[name]["description"]
    assert "LIST" in desc
    # Both spellings resolve — the padded one is what atlas_tools publishes.
    assert "' 24-34'" in desc and "'24-34'" in desc
    if name in SOFTMIN_TOOLS:
        assert "soft-min" in desc
        assert "(cell type, stage)" in desc
    else:
        # Saying soft-min here would be false: these optimizers pool the heads.
        assert "soft-min" in desc and "POOLS" in desc


def test_decima_tool_schemas_admit_a_stage_array():
    """The legacy Anthropic-API surface, registered by sdk/tools/registry.py."""
    by_name = {s["name"]: s for s in decima_tools.DECIMA_TOOL_SCHEMAS}
    # decima_predict takes a stage and had no stage property at all.
    assert set(by_name) == set(STAGE_FUNCTIONS)
    for name in STAGE_FUNCTIONS:
        prop = by_name[name]["input_schema"]["properties"]["timepoint"]
        assert _admits_array(prop), f"{name}.timepoint rejects an array"
        assert prop.get("items", {}).get("type") == "string"
        assert "LIST" in prop["description"]


# ---------------------------------------------------------------------------
# 2. The Python annotations behind it
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fn_name", STAGE_FUNCTIONS)
def test_python_annotation_admits_a_stage_list(fn_name):
    """Asserted over the MEMBERS of the Union, not against the Union itself.

    The annotation grew a fourth member (the ``STAGE_UNSET`` sentinel) so that
    an omitted stage can resolve against the configured checkpoint. Pinning the
    exact Union turned that deliberate change into a red; pinning nothing would
    let a narrowing back to plain ``str`` through. What this file is for is the
    LIST form, and it is still there.
    """
    param = inspect.signature(getattr(decima_tools, fn_name)).parameters["timepoint"]
    members = typing.get_args(param.annotation)
    assert members, f"{fn_name}(timepoint=) is annotated {param.annotation!r}"
    assert typing.List[str] in members, (
        f"{fn_name}(timepoint=) rejects a stage list: {param.annotation!r}"
    )
    assert str in members, f"{fn_name}(timepoint=) dropped the single-stage form"
    assert type(None) in members, (
        f"{fn_name}(timepoint=) dropped None, which means every stage"
    )
    # The default is a SENTINEL, not a stage literal: an omitted stage is
    # resolved at call time from the configured checkpoint. A literal here is
    # exactly what sent "16hpf" into a DanioCell task table.
    assert isinstance(param.default, type(decima_tools.STAGE_UNSET)), (
        f"{fn_name}(timepoint=) defaults to {param.default!r}, a stage literal"
    )


# ---------------------------------------------------------------------------
# 3. A stage list survives the agent-facing entry point into the runtime
# ---------------------------------------------------------------------------

class _FakeTools:
    """Stand-in for ZebrafishDecimaTools. Records what the entry point forwards.

    ``resolve_targets`` mirrors the real per-stage keying ("<name> @ <stage>"
    once more than one stage is requested) so the branch ``decima_optimize``
    picks downstream is the one the real runtime would pick.
    """

    minimal_promoter_seq = ""

    def __init__(self):
        self.resolve_calls = []
        self.optimize_kwargs = None
        self.objective_calls = []

    def predict_activity(self, *_a, **_k):
        return np.linspace(0.1, 1.0, 12)

    def resolve_targets(self, target_celltypes, timepoint):
        self.resolve_calls.append((target_celltypes, timepoint))
        names = ([target_celltypes] if isinstance(target_celltypes, str)
                 else list(target_celltypes))
        stages = [timepoint] if isinstance(timepoint, str) else list(timepoint)
        groups, idx = {}, 0
        for name in names:
            for stage in stages:
                key = name if len(stages) == 1 else f"{name} @ {stage.strip()}"
                groups[key] = [idx]
                idx += 1
        return {
            "target_groups": groups,
            "target_indices": sorted(i for g in groups.values() for i in g),
            "background_indices": list(range(idx, 12)),
            "requested": names,
            "resolved": list(groups),
            "unresolved": [],
            "n_requested": len(names),
            "n_resolved": len(groups),
            "timepoint": stages if len(stages) > 1 else stages[0],
        }

    def _compute_objective(self, *_a, **_k):
        self.objective_calls.append("single")
        return (0.5,)

    def _compute_multitarget_objective(self, *_a, **_k):
        self.objective_calls.append("multi")
        return (0.5,)

    def optimize_sequence(self, **kwargs):
        self.optimize_kwargs = kwargs
        return {
            "best_sequence": kwargs["start_sequence"],
            "best_score": 1.0,
            "num_iterations": 1,
            "target_mean": 0.9,
            "background_mean": 0.3,
            "history": None,
        }


class _FrozenClock:
    STAMP = datetime(2026, 9, 17, 17, 6, 55)

    @classmethod
    def now(cls):
        return cls.STAMP


@pytest.fixture
def fake_tools(monkeypatch, daniocell):
    tools = _FakeTools()
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda *a, **k: tools)
    monkeypatch.setattr(decima_tools, "datetime", _FrozenClock)
    return tools


def _optimize(timepoint, **kw):
    return decima_tools.decima_optimize(
        target_celltype=CELLTYPE, timepoint=timepoint,
        start_sequence="ACGT" * 50, max_iterations=1, verbose=False, **kw,
    )


def test_stage_list_reaches_the_runtime_unflattened(fake_tools):
    result = _optimize(FOUR_BINS)
    assert fake_tools.resolve_calls == [(CELLTYPE, FOUR_BINS)]
    assert fake_tools.optimize_kwargs["timepoint"] == FOUR_BINS
    assert result["timepoint"] == FOUR_BINS


def test_stage_list_selects_the_multitarget_soft_min_branch(fake_tools):
    """Four stages of one cell type = four target groups, so the soft-min runs."""
    _optimize(FOUR_BINS)
    assert fake_tools.objective_calls == ["multi"]


def test_single_stage_string_keeps_the_single_target_branch(fake_tools, daniocell):
    """One stage is still one target group, so the single-target path runs.

    The stage comes from the configured checkpoint's vocabulary. The literal
    this used to pass, ``"16hpf"``, is a Zebrahub label and is now REFUSED
    against DanioCell, so the test could no longer reach the branch it names.
    """
    stage = daniocell["default"]
    _optimize(stage)
    assert fake_tools.objective_calls == ["single"]
    assert fake_tools.resolve_calls == [(CELLTYPE, stage)]
    assert fake_tools.optimize_kwargs["timepoint"] == stage


# ---------------------------------------------------------------------------
# 4. The trajectory filename
# ---------------------------------------------------------------------------

_UNSAFE_IN_A_PATH = set("[]',\" ")


def test_filename_is_path_safe_for_a_stage_list(fake_tools):
    """The measured pre-change name was 116 chars of repr; this one is neither."""
    name = _optimize(FOUR_BINS)["output_csv"]
    stage_token = name.split(f"_{CELLTYPE}_", 1)[1].rsplit("_2026", 1)[0]
    assert not (_UNSAFE_IN_A_PATH & set(stage_token)), f"unsafe token {stage_token!r}"
    assert stage_token == "10-12+14-21+24-34+36-46"
    # Informative: every requested bin is still readable in the name.
    for bin_ in FOUR_BINS:
        assert bin_.strip() in stage_token


def test_filename_is_byte_identical_for_a_single_stage_string(
    fake_tools, daniocell,
):
    """Backward compatibility, checked against the pre-change f-string itself.

    Taken on an UNPADDED label of the configured vocabulary, which is the case
    where the token can be byte-identical at all: ``_fs_token`` strips padding,
    and the padded case is the test below.
    """
    timepoint = _unpadded_stage(daniocell)
    name = _optimize(timepoint)["output_csv"]
    timestamp = _FrozenClock.STAMP.strftime("%Y%m%d_%H%M%S")
    target_celltype = CELLTYPE
    pre_change = (
        f"optimization_history_decima_{target_celltype}_"
        f"{timepoint}_{timestamp}.csv"
    )
    assert name == pre_change


def test_a_padded_single_stage_differs_from_the_f_string_only_by_its_padding(
    fake_tools, daniocell,
):
    """The DanioCell labels are padded, and a path may not carry that space.

    So for a padded stage the name is the pre-change f-string with the padding
    removed, and the padded and trimmed spellings -- which select the same
    heads -- name the same run.
    """
    padded = daniocell["default"]
    assert padded != padded.strip(), "pick a padded label for this test"
    timestamp = _FrozenClock.STAMP.strftime("%Y%m%d_%H%M%S")

    name = _optimize(padded)["output_csv"]
    assert name == (
        f"optimization_history_decima_{CELLTYPE}_{padded.strip()}_{timestamp}.csv"
    )
    assert not (_UNSAFE_IN_A_PATH & set(padded.strip()))
    assert _optimize(padded.strip())["output_csv"] == name


def test_stage_token_is_stable_for_the_same_request(fake_tools):
    first = _optimize(FOUR_BINS)["output_csv"]
    second = _optimize(list(FOUR_BINS))["output_csv"]
    assert first == second
    # The padded and the trimmed spelling name the same run.
    trimmed = _optimize([s.strip() for s in FOUR_BINS])["output_csv"]
    assert trimmed == first


def test_multi_target_celltype_list_is_not_embedded_as_a_repr(fake_tools):
    """Same f-string, same defect: target_celltype also accepts a list."""
    result = decima_tools.decima_optimize(
        target_celltype=["notochord", "midbrain-hindbrain boundary"],
        timepoint=FOUR_BINS, start_sequence="ACGT" * 50,
        max_iterations=1, verbose=False,
    )
    name = result["output_csv"]
    assert not (_UNSAFE_IN_A_PATH & set(name)), f"unsafe filename {name!r}"
    assert "notochord+midbrain-hindbrain_boundary" in name


def test_fs_token_bounds_a_long_stage_list_deterministically():
    many = [f"{i}-{i + 2}" for i in range(20)]
    token = decima_tools._fs_token(many)
    assert len(token) <= decima_tools._TOKEN_MAX_LEN
    assert token == decima_tools._fs_token(list(many))
    assert token.startswith("20x_")
    assert token != decima_tools._fs_token(many[:-1])


def test_fs_token_leaves_a_plain_string_alone():
    assert decima_tools._fs_token("16hpf") == "16hpf"
    assert decima_tools._fs_token(CELLTYPE) == CELLTYPE
    # A padded single stage loses only its padding.
    assert decima_tools._fs_token(" 24-34") == "24-34"


# ---------------------------------------------------------------------------
# 5. decima_list_celltypes did its own `== timepoint` comparison
# ---------------------------------------------------------------------------

def test_list_celltypes_accepts_a_stage_list(monkeypatch, daniocell):
    """A raw `task_df[col] == [4 stages]` raises; padded values matched nothing."""
    pd = pytest.importorskip("pandas")

    class _ListTools:
        task_df = pd.DataFrame({
            "identity.super": ["notochord", "MHB", "heart", "retina"],
            "stage.group": [" 10-12", " 24-34", " 36-46", " 48-58"],
        })

        def _load_model(self):
            return None

    monkeypatch.setattr(
        decima_tools, "get_tools_instance", lambda *a, **k: _ListTools()
    )
    out = decima_tools.decima_list_celltypes(FOUR_BINS)
    assert out["celltypes"] == ["MHB", "heart", "notochord"]
    assert out["count"] == 3
    # The normalised stage list is reported, not the padded argument.
    assert out["timepoint"] == [s.strip() for s in FOUR_BINS]
    # And the padded single spelling still resolves.
    assert decima_tools.decima_list_celltypes(" 24-34")["celltypes"] == ["MHB"]


# ---------------------------------------------------------------------------
# 6. The same list against the REAL resolve_targets (no GPU, injected task_df)
# ---------------------------------------------------------------------------

def test_real_resolve_targets_keys_one_group_per_celltype_and_stage():
    pytest.importorskip("torch")
    pd = pytest.importorskip("pandas")
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    tools.task_df = pd.DataFrame({
        "identity.super": [CELLTYPE] * 4 + ["heart"] * 4,
        "stage.group": FOUR_BINS * 2,
    })
    tools._load_model = lambda: None

    res = tools.resolve_targets(CELLTYPE, FOUR_BINS)
    assert res["n_resolved"] == 4
    assert list(res["target_groups"]) == [
        f"{CELLTYPE} @ {s.strip()}" for s in FOUR_BINS
    ]
    # The four heart heads are the background, and no target leaks into it.
    assert len(res["background_indices"]) == 4
    assert not set(res["target_indices"]) & set(res["background_indices"])


@pytest.fixture(scope="module", autouse=True)
def _rebake_server_schemas_on_exit():
    """Leave the server module baked under the AMBIENT checkpoint, not ours.

    ``_server_stage_props`` reloads it under this module's DanioCell pin, which
    would otherwise hand DanioCell schemas to every later test file in the
    session. That is the same import-time staleness this file was the victim
    of, so it is closed at both ends. Module scope runs after the
    function-scoped ``monkeypatch`` has restored the environment, so the reload
    below bakes whatever the operator really configured.
    """
    yield
    importlib.reload(opt_server)


@pytest.fixture(autouse=True)
def _declare_daniocell_checkpoint(monkeypatch):
    """Every fixture in this module is shaped like the DanioCell head table.

    The stage-vocabulary gate in `sdk.tools.decima_tools` validates a stage
    against the CONFIGURED checkpoint, which defaults to zebrahub. Without this
    the DanioCell bins below are refused as out-of-vocabulary, which is the
    gate working correctly on a request that never said which checkpoint it
    meant. Declared per module rather than in the environment: the Zebrahub
    tests in this suite need the other vocabulary and fail under a global one.
    """
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "daniocell")
