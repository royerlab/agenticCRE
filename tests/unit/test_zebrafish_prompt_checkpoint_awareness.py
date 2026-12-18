"""The zebrafish prompts must publish the CONFIGURED checkpoint's vocabulary.

THE DEFECT THIS FILE IS THE MISSING FAILURE FOR
-----------------------------------------------
`ORGANISM_CONTEXT["zebrafish"]` published the TEN ZEBRAHUB timepoint strings as
"EXACTLY these ten strings", plus "304 prediction heads", to the orchestrator
prompt and to all three role-agent prompts, and never named DanioCell at all.
Measured on this tree before the fix: the zebrafish orchestrator prompt was
17,921 characters, contained "EXACTLY these ten strings" and
"10hpf, 12hpf, ... 10dpf" and "304 prediction heads", and contained NO
"DanioCell", no "stage.group", no "identity.super", and none of the four
DanioCell stage bins.

Which checkpoint loads is decided by the `decima_checkpoint` path key, not by a
CLI flag. When that key names the DanioCell (V3) checkpoint, its
stage vocabulary shares NO string with Zebrahub's. So every agent was told, in
its system prompt, to use stage strings that match zero heads in the model it
was about to call.

WHAT WOULD THIS LOOK LIKE IF EVERYTHING WERE FINE
-------------------------------------------------
A prompt built under a DanioCell config would carry the padded hpf-range bins
and no Zebrahub timepoint string in its authoritative region. That is what the
central tests assert, and it is false against the pre-fix code.

WHY THESE TESTS DO NOT GREP FOR A PHRASE
----------------------------------------
A test that greps for "DanioCell" passes on text that names DanioCell and then
publishes Zebrahub's strings anyway, and a test that greps for one banned
sentence passes on any reworded-but-still-wrong version of it. So the assertions
here are about WHICH VOCABULARY lands in WHICH REGION: the prompt marks an
AUTHORITATIVE region and a NOT-CONFIGURED region, and each test checks the
configured checkpoint's stage strings are inside the first and the other
checkpoint's are excluded from it. Rewording the prose inside a region does not
move a string across the boundary.

No GPU and no checkpoint weights: detection reads `n_tasks` out of a
hparams.yaml, so the two identities are exercised against a two-line fixture
file under `tmp_path`.
"""
import os

import pytest

from agenticcre.sdk import prompts
from agenticcre.sdk.prompts import (
    ZEBRAHUB_DECIMA_TIMEPOINTS,
    ZF_AUTHORITATIVE_BEGIN,
    ZF_AUTHORITATIVE_END,
    ZF_CKPT_DANIOCELL,
    ZF_CKPT_UNDETERMINED,
    ZF_CKPT_ZEBRAHUB,
    ZF_EXCLUDED_BEGIN,
    ZF_EXCLUDED_END,
    ZF_MHB_DANIOCELL,
    ZF_MHB_ZEBRAHUB,
    ZF_TOKENS,
)
from agenticcre.sdk.tools.atlas_tools import (
    DANIOCELL_N_LABELS,
    DANIOCELL_N_LABELS_DISTINCT,
    DANIOCELL_STAGE_GROUPS,
    DANIOCELL_TOTAL_HEADS,
)

# ---------------------------------------------------------------------------
# Fixtures: force a checkpoint identity through the REAL resolution path.
# ---------------------------------------------------------------------------

# `n_tasks` is what distinguishes the two head spaces (1047 vs 304). It does NOT
# distinguish a pretrained model from a random-init one — all DanioCell
# variants report 1047 — but that choice does not change the stage vocabulary, which
# is all these prompts publish.
_HPARAMS = "data_params: {{}}\nmodel_params:\n  init_mode: pretrained\n  n_tasks: {n}\n"

_ENV_KEYS = ("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "DECIMA_CHECKPOINT_DIR")


@pytest.fixture(autouse=True)
def _restore_env_and_context():
    """Leave the process exactly as it was found.

    ORGANISM_CONTEXT holds a RENDERED string, so a test that swaps the
    checkpoint has to put the original rendering back or it leaks into every
    later test in the session.
    """
    saved = {k: os.environ.get(k) for k in _ENV_KEYS}
    yield
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    prompts.refresh_zebrafish_checkpoint_context()


def _configure(tmp_path, n_tasks):
    """Point the real `decima_checkpoint` key at a fixture checkpoint dir."""
    os.environ.pop("AGENTICCRE_ZEBRAFISH_CHECKPOINT", None)
    version = tmp_path / "version_0"
    version.mkdir(parents=True, exist_ok=True)
    (version / "hparams.yaml").write_text(_HPARAMS.format(n=n_tasks))
    os.environ["DECIMA_CHECKPOINT_DIR"] = str(tmp_path)
    return prompts.refresh_zebrafish_checkpoint_context()


def _configure_undetermined(tmp_path):
    """A checkpoint dir with no hparams.yaml: detection must fail closed."""
    os.environ.pop("AGENTICCRE_ZEBRAFISH_CHECKPOINT", None)
    empty = tmp_path / "no_hparams_here"
    empty.mkdir(exist_ok=True)
    os.environ["DECIMA_CHECKPOINT_DIR"] = str(empty)
    return prompts.refresh_zebrafish_checkpoint_context()


def _all_prompts():
    """The orchestrator prompt plus all three role-agent prompts.

    Both orchestrator builders are included on purpose: `agent.py` calls
    `sdk_agents.get_orchestrator_prompt_for_sdk`, not
    `prompts.get_orchestrator_prompt`, and wiring only the
    latter leaves the prompt the agent receives unchanged.
    """
    from agenticcre.sdk_agents import (
        get_ai_ml_scientist_agent,
        get_biologist_agent,
        get_comp_biologist_agent,
        get_orchestrator_prompt_for_sdk,
    )

    return {
        "orchestrator": prompts.get_orchestrator_prompt(organism="zebrafish"),
        "orchestrator_sdk": get_orchestrator_prompt_for_sdk(organism="zebrafish"),
        "biologist": get_biologist_agent("zebrafish").prompt,
        "ai-ml-scientist": get_ai_ml_scientist_agent("zebrafish").prompt,
        "comp-biologist": get_comp_biologist_agent("zebrafish").prompt,
    }


def _region(text, begin, end, name):
    """The text between two markers. Fails loudly if a marker is missing.

    A missing marker must not degrade to "no banned string found"; that is the
    check-that-cannot-fail shape.
    """
    assert begin in text, f"{name}: marker {begin!r} absent"
    assert end in text, f"{name}: marker {end!r} absent"
    start = text.index(begin)
    stop = text.index(end, start)
    assert stop > start, f"{name}: markers out of order"
    return text[start + len(begin):stop]


# Every DanioCell bin except "120". "120" is a genuine substring of "120hpf",
# which the Zebrahub block legitimately names as a timepoint that does NOT
# exist, so substring-matching it would report a leak that is not one. The
# other 13 bins carry a hyphen and cannot collide with a Zebrahub string.
_DANIOCELL_DISTINCTIVE_BINS = [s for s in DANIOCELL_STAGE_GROUPS if "-" in s]


def _authoritative(text, name):
    return _region(text, ZF_AUTHORITATIVE_BEGIN, ZF_AUTHORITATIVE_END, name)


def _excluded(text, name):
    return _region(text, ZF_EXCLUDED_BEGIN, ZF_EXCLUDED_END, name)


# ---------------------------------------------------------------------------
# CENTRAL: DanioCell configured. These fail against the pre-fix code.
# ---------------------------------------------------------------------------

def test_daniocell_config_publishes_daniocell_bins_to_every_prompt(tmp_path):
    """Every prompt's authoritative region carries all 14 DanioCell bins."""
    facts = _configure(tmp_path, 1047)
    assert facts["checkpoint"] == ZF_CKPT_DANIOCELL

    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        missing = [s for s in DANIOCELL_STAGE_GROUPS if s not in auth]
        assert not missing, f"{name}: DanioCell bins missing from the " \
                            f"authoritative region: {missing}"


def test_daniocell_config_excludes_every_zebrahub_string_from_the_authority(tmp_path):
    """No Zebrahub timepoint may appear in the authoritative region.

    This is the assertion the old prompt could not pass: it published those ten
    strings as THE vocabulary.
    """
    _configure(tmp_path, 1047)
    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        leaked = [tp for tp in ZEBRAHUB_DECIMA_TIMEPOINTS if tp in auth]
        assert not leaked, f"{name}: Zebrahub timepoints presented as " \
                           f"authoritative under a DanioCell config: {leaked}"


def test_daniocell_config_names_zebrahub_only_as_the_excluded_checkpoint(tmp_path):
    """The other vocabulary is still shown, in the DO-NOT-QUOTE region only."""
    _configure(tmp_path, 1047)
    for name, text in _all_prompts().items():
        excl = _excluded(text, name)
        missing = [tp for tp in ZEBRAHUB_DECIMA_TIMEPOINTS if tp not in excl]
        assert not missing, (
            f"{name}: the excluded region must name the other checkpoint's "
            f"strings so the agent can recognise one; missing {missing}"
        )
        assert ZF_MHB_ZEBRAHUB in excl
        # ...and the excluded region must not be mistakable for the contract.
        assert not any(s in excl for s in (" 14-21", " 24-34")), (
            f"{name}: DanioCell bins leaked into the excluded region"
        )


def test_daniocell_config_publishes_the_v3_schema_columns(tmp_path):
    """The agent is told which obs columns the task axis uses.

    `identity.super` / `stage.group` is how a reader tells the two checkpoints
    apart at all, and the pre-fix prompt named neither.
    """
    _configure(tmp_path, 1047)
    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        assert "identity.super" in auth, f"{name}: V3 celltype column unnamed"
        assert "stage.group" in auth, f"{name}: V3 stage column unnamed"
        assert "zebrafish_anatomy_ontology_class_fine" not in auth, (
            f"{name}: the V2 celltype column is presented as authoritative"
        )


def test_daniocell_head_and_label_counts_are_the_daniocell_ones(tmp_path):
    """1047 heads over 152 distinct labels and 14 bins, and never 304 here."""
    _configure(tmp_path, 1047)
    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        assert str(DANIOCELL_TOTAL_HEADS) in auth, f"{name}: 1047 absent"
        assert str(DANIOCELL_N_LABELS_DISTINCT) in auth, f"{name}: 152 absent"
        assert str(len(DANIOCELL_STAGE_GROUPS)) in auth, f"{name}: 14 absent"
        assert "304" not in auth, f"{name}: the Zebrahub head count is " \
                                  f"presented as authoritative"


def test_the_whitespace_duplicate_label_count_is_never_a_celltype_count(tmp_path):
    """153 counts a trailing-space duplicate. It must not read as a count.

    The constant is allowed to appear (the prompt warns about it by name), but
    only inside a sentence that tells the agent not to use it.
    """
    _configure(tmp_path, 1047)
    raw = str(DANIOCELL_N_LABELS)
    assert raw != str(DANIOCELL_N_LABELS_DISTINCT)
    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        for line in auth.splitlines():
            if raw in line or (raw in auth and "Do not print" in line):
                continue
        occurrences = [ln for ln in auth.splitlines() if raw in ln]
        for line in occurrences:
            assert "Do not print" in line or "do not print" in line, (
                f"{name}: {raw} appears as a plain count in {line!r}"
            )


def test_stage_bins_are_described_as_ranges_and_a_single_hour_is_refused(tmp_path):
    """A request for 16hpf is not expressible on DanioCell; say so."""
    _configure(tmp_path, 1047)
    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        assert "RANGES" in auth, f"{name}: bins not described as ranges"
        assert "A single hour is NOT expressible" in auth, (
            f"{name}: the prompt does not tell the agent that a single hour "
            f"has no stage string on this checkpoint"
        )
        # The bin that a single hour falls into must be named, or "not
        # expressible" leaves the agent with nowhere to go.
        assert "16 hpf is \" 14-21\"" in auth, (
            f"{name}: the prompt refuses a single hour without naming the bin "
            f"that contains it"
        )
        # And it must not hand back a Zebrahub string while doing so.
        assert "16hpf" not in auth


def test_both_spellings_are_advertised_as_resolving(tmp_path):
    """Padded and trimmed both resolve, so the agent must not retry on padding.

    Asserted as a mechanism: BOTH spellings of a real bin are present, and the
    text states they select the same heads.
    """
    _configure(tmp_path, 1047)
    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        assert " 24-34" in auth and '"24-34"' in auth, (
            f"{name}: only one of the two spellings is shown"
        )
        assert "same heads" in auth, f"{name}: equivalence not stated"


def test_the_mhb_label_is_the_hyphenated_daniocell_spelling(tmp_path):
    _configure(tmp_path, 1047)
    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        assert ZF_MHB_DANIOCELL in auth, f"{name}: hyphenated MHB label absent"
        # The space-spelled label is a substring of nothing here: assert the
        # space form does not appear as the authoritative spelling.
        assert ZF_MHB_ZEBRAHUB not in auth, (
            f"{name}: the Zebrahub MHB spelling is presented as authoritative"
        )


# ---------------------------------------------------------------------------
# The Zebrahub-configured case: the same contract, mirrored.
# ---------------------------------------------------------------------------

def test_zebrahub_config_publishes_zebrahub_and_excludes_daniocell(tmp_path):
    facts = _configure(tmp_path, 304)
    assert facts["checkpoint"] == ZF_CKPT_ZEBRAHUB

    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        missing = [tp for tp in ZEBRAHUB_DECIMA_TIMEPOINTS if tp not in auth]
        assert not missing, f"{name}: Zebrahub timepoints missing: {missing}"
        leaked = [s for s in _DANIOCELL_DISTINCTIVE_BINS if s in auth]
        assert not leaked, f"{name}: DanioCell bins presented as " \
                           f"authoritative under a Zebrahub config: {leaked}"
        assert "304" in auth
        assert str(DANIOCELL_TOTAL_HEADS) not in auth
        assert ZF_MHB_ZEBRAHUB in auth
        assert "stage.group" not in auth


def test_the_two_configs_produce_different_prompts(tmp_path):
    """If the same text came out either way, detection is not wired in."""
    _configure(tmp_path / "dc", 1047)
    dc = _all_prompts()
    _configure(tmp_path / "zh", 304)
    zh = _all_prompts()
    for name in dc:
        assert dc[name] != zh[name], (
            f"{name}: identical prompt under both checkpoints — the "
            f"vocabulary is not checkpoint-aware"
        )


# ---------------------------------------------------------------------------
# Detection failure: fail closed, publish nothing.
# ---------------------------------------------------------------------------

def test_detection_failure_publishes_no_vocabulary_at_all(tmp_path):
    facts = _configure_undetermined(tmp_path)
    assert facts["checkpoint"] == ZF_CKPT_UNDETERMINED

    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        leaked = [s for s in _DANIOCELL_DISTINCTIVE_BINS if s in auth]
        leaked += [tp for tp in ZEBRAHUB_DECIMA_TIMEPOINTS if tp in auth]
        assert not leaked, (
            f"{name}: a vocabulary is published as authoritative although the "
            f"configured checkpoint could not be determined: {leaked}"
        )


def test_detection_failure_says_so_and_orders_a_live_read(tmp_path):
    """Fail-closed means an explicit instruction, not a silent omission."""
    _configure_undetermined(tmp_path)
    for name, text in _all_prompts().items():
        auth = _authoritative(text, name)
        assert "NOT DETERMINED" in auth, f"{name}: failure not announced"
        assert "list_celltypes" in auth, (
            f"{name}: no instruction to read the live vocabulary"
        )
        assert "STOP" in auth, f"{name}: no stop rule when the read fails"


def test_detection_failure_carries_the_reason(tmp_path):
    """A bare 'undetermined' is unactionable; the path/why must be in it."""
    facts = _configure_undetermined(tmp_path)
    assert facts["detection"]["reason"]
    auth = _authoritative(prompts.get_orchestrator_prompt(organism="zebrafish"),
                          "orchestrator")
    assert facts["detection"]["reason"] in auth


def test_an_unrecognised_n_tasks_is_undetermined_not_a_guess(tmp_path):
    """A third checkpoint must not be silently labelled as one of these two."""
    facts = _configure(tmp_path, 999)
    assert facts["checkpoint"] == ZF_CKPT_UNDETERMINED
    assert "999" in facts["detection"]["reason"]


def test_an_unset_checkpoint_key_is_undetermined():
    """No configured path at all: still fail closed, with a fix-it reason."""
    os.environ.pop("AGENTICCRE_ZEBRAFISH_CHECKPOINT", None)
    os.environ["DECIMA_CHECKPOINT_DIR"] = ""
    from agenticcre.data import paths

    if paths.resolve("decima_checkpoint"):
        pytest.skip("decima_checkpoint resolves from a config file on this "
                    "machine, so the unset case cannot be produced by env alone")
    facts = prompts.refresh_zebrafish_checkpoint_context()
    assert facts["checkpoint"] == ZF_CKPT_UNDETERMINED


# ---------------------------------------------------------------------------
# Detection mechanism
# ---------------------------------------------------------------------------

def test_detection_reads_the_same_path_key_the_runtime_reads(tmp_path):
    """Not a CLI flag, not a hardcoded path: the `decima_checkpoint` key.

    `sdk/tools/decima_tools.py` builds ZebrafishDecimaTools from
    `paths.require("decima_checkpoint")`, so a prompt that resolved anything
    else could describe a checkpoint the run never loads.
    """
    facts = _configure(tmp_path, 1047)
    det = facts["detection"]
    assert det["path"] == str(tmp_path)
    assert det["hparams"] == str(tmp_path / "version_0" / "hparams.yaml")
    assert det["n_tasks"] == 1047


def test_detection_finds_hparams_at_the_top_level_too(tmp_path):
    """The configured value is sometimes the run dir, sometimes version_0."""
    os.environ.pop("AGENTICCRE_ZEBRAFISH_CHECKPOINT", None)
    (tmp_path / "hparams.yaml").write_text(_HPARAMS.format(n=304))
    os.environ["DECIMA_CHECKPOINT_DIR"] = str(tmp_path)
    facts = prompts.refresh_zebrafish_checkpoint_context()
    assert facts["checkpoint"] == ZF_CKPT_ZEBRAHUB


def test_hparams_with_python_object_tags_still_parses(tmp_path):
    """hparams.yaml carries `!!python/object:` tags; safe_load raises on them.

    This is why detection regexes the file. A yaml-based reader would have
    reported UNDETERMINED for every real checkpoint on disk.
    """
    os.environ.pop("AGENTICCRE_ZEBRAFISH_CHECKPOINT", None)
    (tmp_path / "hparams.yaml").write_text(
        "data_params: {}\n"
        "model_params:\n"
        "  init_mode: pretrained\n"
        "  n_tasks: 1047\n"
        "train_params:\n"
        "  logger: !!python/object:pytorch_lightning.loggers.csv_logs.CSVLogger\n"
        "    _experiment: null\n"
    )
    import yaml

    with pytest.raises(Exception):
        yaml.safe_load((tmp_path / "hparams.yaml").read_text())

    os.environ["DECIMA_CHECKPOINT_DIR"] = str(tmp_path)
    assert prompts.detect_zebrafish_checkpoint()["checkpoint"] == ZF_CKPT_DANIOCELL


def test_env_override_wins_and_a_typo_does_not(tmp_path):
    """The override is for an unreadable checkpoint dir, not a free-text field."""
    os.environ["DECIMA_CHECKPOINT_DIR"] = str(tmp_path)
    (tmp_path / "hparams.yaml").write_text(_HPARAMS.format(n=1047))

    os.environ["AGENTICCRE_ZEBRAFISH_CHECKPOINT"] = "zebrahub"
    assert prompts.detect_zebrafish_checkpoint()["checkpoint"] == ZF_CKPT_ZEBRAHUB

    # A typo must fall through to real detection, never pick a vocabulary.
    os.environ["AGENTICCRE_ZEBRAFISH_CHECKPOINT"] = "daniocel"
    assert prompts.detect_zebrafish_checkpoint()["checkpoint"] == ZF_CKPT_DANIOCELL


# ---------------------------------------------------------------------------
# MULTITARGET_RESOLUTION_PROTOCOL
# ---------------------------------------------------------------------------

def test_multitarget_protocol_no_longer_says_one_timepoint():
    """Locked decision 5 is multi-target ACROSS four stages.

    The old text ("K cell types for ONE sequence at ONE timepoint") reached the
    ai-ml-scientist prompt, which is the role that calls optimize_sequence, and
    it told that role to collapse a four-stage request to one stage.
    """
    text = prompts.MULTITARGET_RESOLUTION_PROTOCOL
    assert "ONE timepoint" not in text
    assert "at ONE " not in text


def test_multitarget_protocol_describes_per_pair_groups_and_soft_min():
    """Mechanism, not wording: pairs -> groups, soft-min, worst group drives."""
    text = prompts.MULTITARGET_RESOLUTION_PROTOCOL.lower()
    assert "list of stages" in text or "a list in `timepoint`" in text
    assert "soft-min" in text
    assert "worst" in text
    assert "own target group" in text or "its own target group" in text


def test_multitarget_protocol_states_the_same_stage_background():
    """The previous text asserted ONE shared background. That is now false."""
    text = prompts.MULTITARGET_RESOLUTION_PROTOCOL
    assert "SAME-STAGE" in text
    lowered = text.lower()
    assert "pooled" in lowered, (
        "the protocol must say the pooled-background reading is superseded, "
        "or a reader who learned the old rule will keep applying it"
    )
    assert "no longer true" in lowered


def test_multitarget_protocol_reaches_the_role_that_runs_the_optimizer(tmp_path):
    """It is appended to the ai-ml-scientist prompt; keep it that way."""
    _configure(tmp_path, 1047)
    from agenticcre.sdk_agents import get_ai_ml_scientist_agent

    prompt = get_ai_ml_scientist_agent("zebrafish").prompt
    assert "Multi-target designs" in prompt
    assert "SAME-STAGE" in prompt
    assert "ONE timepoint" not in prompt


def test_multitarget_protocol_keeps_the_headless_commit_rule(tmp_path):
    """The headless rules are load-bearing and must survive this rewrite.

    A prose clarifying question bypasses the headless sentinel entirely and
    stalls the cell with no committed target, so the prohibition and the
    commit-never-defer rule both have to still be there.
    """
    _configure(tmp_path, 1047)
    from agenticcre.sdk_agents import get_ai_ml_scientist_agent

    prompt = get_ai_ml_scientist_agent("zebrafish").prompt
    assert "COMMIT" in prompt
    assert "prose is not answered at all" in prompt
    assert "most-defensible target" in prompt
    # The sub-agent holds no question tool, so it escalates instead of asking
    # (issue #737).
    assert "choice back to the orchestrator ONCE" in prompt


# ---------------------------------------------------------------------------
# Rendering hygiene
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("n_tasks", [1047, 304])
def test_no_unrendered_token_reaches_any_prompt(tmp_path, n_tasks):
    _configure(tmp_path, n_tasks)
    for name, text in _all_prompts().items():
        left = [t for t in ZF_TOKENS if t in text]
        assert not left, f"{name}: unrendered tokens {left}"
    # Non-zebrafish organisms share the Decima prose; they must render too.
    for organism in ("human", "mouse"):
        text = prompts.get_orchestrator_prompt(organism=organism)
        left = [t for t in ZF_TOKENS if t in text]
        assert not left, f"{organism}: unrendered tokens {left}"


def test_undetermined_prompts_render_too(tmp_path):
    _configure_undetermined(tmp_path)
    for name, text in _all_prompts().items():
        left = [t for t in ZF_TOKENS if t in text]
        assert not left, f"{name}: unrendered tokens {left}"


def test_the_baseline_arm_publishes_the_configured_vocabulary(tmp_path):
    """The no-harness baseline built its facts from the PINNED `timepoints` key.

    That key stays Zebrahub-pinned (tests/unit/test_stage_vocabularies.py owns
    that invariant), so the baseline printed the ten Zebrahub strings under a
    DanioCell config — the defect the baseline is meant to measure against.
    """
    _configure(tmp_path, 1047)
    from agenticcre.sdk_agents import get_baseline_prompt_for_sdk

    text = get_baseline_prompt_for_sdk("zebrafish")
    assert " 14-21" in text and " 24-34" in text
    assert not [tp for tp in ZEBRAHUB_DECIMA_TIMEPOINTS if tp in text]
    assert "DanioCell" in text


def test_refresh_is_idempotent(tmp_path):
    """It renders from the template, never from the previous rendering."""
    _configure(tmp_path, 1047)
    once = prompts.ORGANISM_CONTEXT["zebrafish"]["context"]
    prompts.refresh_zebrafish_checkpoint_context()
    prompts.refresh_zebrafish_checkpoint_context()
    assert prompts.ORGANISM_CONTEXT["zebrafish"]["context"] == once


def test_switching_checkpoints_leaves_no_residue(tmp_path):
    """A second refresh must fully replace the first checkpoint's vocabulary."""
    _configure(tmp_path / "dc", 1047)
    _configure(tmp_path / "zh", 304)
    ctx = prompts.ORGANISM_CONTEXT["zebrafish"]["context"]
    auth = _authoritative(ctx, "context")
    assert not [s for s in _DANIOCELL_DISTINCTIVE_BINS if s in auth]
    assert prompts.ORGANISM_CONTEXT["zebrafish"]["stage_vocabulary"] == \
        list(ZEBRAHUB_DECIMA_TIMEPOINTS)


def test_the_vocabulary_is_not_a_third_literal(tmp_path):
    """The published strings ARE the single-source constants, object for object.

    A hand-copied third literal is how the first three stage vocabularies in
    this repo drifted; this test fails the moment one is introduced.
    """
    facts = _configure(tmp_path, 1047)
    assert facts["stages"] == list(DANIOCELL_STAGE_GROUPS)
    facts = _configure(tmp_path, 304)
    assert facts["stages"] == list(ZEBRAHUB_DECIMA_TIMEPOINTS)
