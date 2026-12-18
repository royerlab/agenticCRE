"""The role prompts must take the seed plan from the task brief, not prescribe one.

THE DEFECT THIS FILE IS THE MISSING FAILURE FOR. The ai-ml-scientist system
prompt used to prescribe its own optimizer plan: "Default grid (2 seeds x 3
objectives = 6 parallel SLURM jobs)", with a named "Seed R" (random) and "Seed
E" (warm start from the biologist's top candidate). A task that asked for
three ATAC-peak starts plus one random start therefore got two starts swept
over three objectives, because the agent obeyed its system prompt. The
per-run start ceiling `AGENTICCRE_MAX_OPT_INITS=4` then CLIPPED that six-entry
grid back to four entries, so a start-count check read 4, agreed with the
requested count, and reported success while the starts were the wrong ones.

Nothing failed, which is why the defect survived. The Ledidi replacement
block carried the same shape one number down ("Run TWO `ledidi_optimize`
calls", Run R and Run E).

WHY THESE TESTS ARE SHAPED THE WAY THEY ARE. A test that greps for one phrase
passes on any reworded-but-still-wrong text, and a hardcoded 3x3 grid is the
same defect as a hardcoded 2x3 grid with a different number. So the rules here
are structural:

  * `grid_prescriptions` matches the multiplicative form in any spelling
    (digits or number words, `x` / `*` / the multiplication sign), so
    "3 seeds x 3 objectives" fails exactly like "2 seeds x 3 objectives".
  * `uncited_start_counts` finds every paragraph that puts a cardinal next to
    a start word and does NOT name the brief as the source. Renaming Seed R to
    Start A does not help; deleting the number or citing the brief does.
  * `named_start_slots` catches the enumerated-slot shape ("Seed R" / "Seed
    E" / "Start 1"), which is how a fixed plan hides without a grid.

The positive half asserts the prompt can express a plan of that shape:
three starts from endogenous accessible chromatin plus one random start, each
labelled with the provenance value a downstream reader keys on.
"""
import re
from typing import Dict, List

import pytest

from agenticcre.sdk import prompts
from agenticcre.sdk_agents import (
    AI_ML_SCIENTIST_AGENT_PROMPT,
    get_ai_ml_scientist_agent,
    get_biologist_agent,
    get_comp_biologist_agent,
    get_orchestrator_prompt_for_sdk,
)

# --------------------------------------------------------------------------
# The checker. Pure text in, violations out, so the same rules can be run
# over a prompt this repo no longer ships (see the pre-fix demonstration in
# the module docstring) as well as over the live assembled prompts.
# --------------------------------------------------------------------------

_CARDINAL = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|a single)"
_SEED_WORD = r"(?:seeds?|starts?|inits?|initiali[sz]ations?|warm[- ]starts?)"
_OBJ_WORD = r"(?:objectives?|objective_mode|losses|loss functions?)"
# "2 seeds x 3 objectives", "three seeds * three objectives", "2x3 grid"
_GRID = re.compile(
    rf"{_CARDINAL}\s+{_SEED_WORD}\s*(?:x|×|\*|by)\s*{_CARDINAL}\s+{_OBJ_WORD}"
    rf"|{_CARDINAL}\s*(?:x|×|\*)\s*{_CARDINAL}\s+grid",
    re.IGNORECASE,
)
# "Run TWO `ledidi_optimize` calls", "make three decima_optimize_seeds calls"
_CALL_COUNT = re.compile(
    rf"{_CARDINAL}\s+`?[A-Za-z_]*optimi[sz]e[A-Za-z_]*`?\s+calls?",
    re.IGNORECASE,
)
# The enumerated-slot shape: "Seed R:", "Seed E:", "Start 1 -", "Run R:"
_NAMED_SLOT = re.compile(r"^\s*[-*]?\s*(?:Seed|Start|Run|Init)\s+[A-Z0-9]\b\s*[:—-]")
# A paragraph that cites the caller as the source of the plan.
_CITES_BRIEF = re.compile(
    r"task brief|the brief|brief names|brief specifies|brief says|caller",
    re.IGNORECASE,
)
# A cardinal sitting next to a seed word: a prescribed start count.
_COUNTED_SEEDS = re.compile(rf"{_CARDINAL}\s+(?:separate\s+|random\s+|ATAC[- ]peak\s+)?{_SEED_WORD}", re.IGNORECASE)
# Numbers that are sequence lengths or iteration budgets, not start counts.
_NOT_A_COUNT = re.compile(r"\d+\s*(?:bp|kb|base|nt)\b", re.IGNORECASE)


def _paragraphs(text: str) -> List[str]:
    """Blank-line separated blocks; a bullet list counts as one block."""
    return [b for b in re.split(r"\n\s*\n", text) if b.strip()]


def grid_prescriptions(text: str) -> List[str]:
    """Every multiplicative seed-by-objective grid the text prescribes.

    A grid is never acceptable, wherever it appears: the product of starts and
    objectives is the caller's to set.
    """
    return [m.group(0) for m in _GRID.finditer(text)]


def call_count_prescriptions(text: str) -> List[str]:
    """Fixed optimizer-call counts, unless the paragraph names the brief.

    Paragraph-scoped on purpose. "Make ONE `ledidi_optimize` call per start the
    brief names" is a per-start rule and correct; "Run TWO `ledidi_optimize`
    calls" is a plan this prompt has no business fixing.
    """
    return [
        m.group(0)
        for para in _paragraphs(text)
        if not _CITES_BRIEF.search(para)
        for m in _CALL_COUNT.finditer(para)
    ]


def named_start_slots(text: str) -> List[str]:
    """Enumerated start slots ("Seed R", "Run E") -- a fixed plan by another name."""
    return [
        ln.strip()
        for ln in text.split("\n")
        if _NAMED_SLOT.match(ln)
    ]


def uncited_start_counts(text: str) -> List[str]:
    """Paragraphs that fix a number of starts without naming the brief as source."""
    out = []
    for para in _paragraphs(text):
        if _CITES_BRIEF.search(para):
            continue
        for m in _COUNTED_SEEDS.finditer(para):
            hit = m.group(0)
            window = para[max(0, m.start() - 20):m.end() + 20]
            if _NOT_A_COUNT.search(window):
                continue          # "200 bp start" is a length, not a count
            out.append(f"{hit!r} in: {' '.join(para.split())[:120]}")
    return out


def seed_plan_violations(text: str) -> Dict[str, List[str]]:
    """All three rules at once. Empty lists mean the text prescribes no plan."""
    return {
        "grid": grid_prescriptions(text),
        "call_counts": call_count_prescriptions(text),
        "named_slots": named_start_slots(text),
        "uncited_counts": uncited_start_counts(text),
    }


# --------------------------------------------------------------------------
# Fixtures: every prompt an agent in this repo actually receives.
# --------------------------------------------------------------------------

@pytest.fixture(scope="module")
def ml_prompt() -> str:
    """The assembled ai-ml-scientist prompt, ISM path (the default)."""
    return get_ai_ml_scientist_agent("zebrafish").prompt


@pytest.fixture(scope="module")
def ml_prompt_ledidi() -> str:
    """The same prompt with the Ledidi Step 2 substituted in.

    Built through the `explicit=` argument rather than the environment
    variable, so this file mutates no process state and cannot reorder with
    tests/unit/test_ledidi_default_routing.py.
    """
    text = prompts.apply_optimizer_to_ml_prompt(
        AI_ML_SCIENTIST_AGENT_PROMPT, explicit="ledidi"
    )
    return prompts.render_zebrafish_tokens(text)


@pytest.fixture(scope="module")
def all_role_prompts(ml_prompt, ml_prompt_ledidi) -> Dict[str, str]:
    return {
        "orchestrator": get_orchestrator_prompt_for_sdk("zebrafish"),
        "biologist": get_biologist_agent("zebrafish").prompt,
        "ai-ml-scientist": ml_prompt,
        "ai-ml-scientist (ledidi)": ml_prompt_ledidi,
        "comp-biologist": get_comp_biologist_agent("zebrafish").prompt,
    }


# --------------------------------------------------------------------------
# THE CENTRAL TEST. Fails against the pre-fix prompt on all three rules.
# --------------------------------------------------------------------------

def test_no_role_prompt_prescribes_a_seed_count_or_an_objective_grid(all_role_prompts):
    found = {
        name: {k: v for k, v in seed_plan_violations(text).items() if v}
        for name, text in all_role_prompts.items()
    }
    found = {k: v for k, v in found.items() if v}
    assert not found, (
        "a role prompt prescribes its own optimizer plan; the seed set and the "
        f"objective set belong to the task brief: {found}"
    )


def test_the_checker_catches_the_pre_fix_prompt():
    """The rules must fail on the text they were written for.

    Without this, a checker that matches nothing at all would pass the test
    above for the wrong reason.
    """
    pre_fix = """### Step 2 — Objective sweep at fixed seed(s)

ISM is a *separate* path from candidate evaluation. Run a SAME-SEED
OBJECTIVE SWEEP via ONE ``decima_optimize_seeds`` call: hold each seed
fixed and vary ``objective_mode`` so the objective is the only varying
axis. Default grid (2 seeds × 3 objectives = 6 parallel SLURM jobs):

- Seed R: a random 200 bp seed (omit ``start_sequence``).
- Seed E: the top biologist candidate's sequence.
- For EACH seed, emit three ``seeds[]`` entries with the SAME
  ``start_sequence`` and ``objective_mode``.
"""
    v = seed_plan_violations(pre_fix)
    assert v["grid"], "the 2 x 3 grid went undetected"
    assert v["named_slots"], "the Seed R / Seed E slots went undetected"
    assert v["uncited_counts"], "the fixed start count went undetected"

    # And one number up is the same defect: a 3x3 grid must fail too.
    assert grid_prescriptions("Default grid (3 seeds x 3 objectives = 9 jobs)")
    assert call_count_prescriptions("Run TWO `ledidi_optimize` calls.")
    # A per-start rule that cites the brief is not a prescription.
    assert not call_count_prescriptions(
        "Make ONE `ledidi_optimize` call per start the task brief names."
    )


# --------------------------------------------------------------------------
# The positive half: the brief's plan must be expressible and followable.
# --------------------------------------------------------------------------

def _step2(text: str) -> str:
    """The optimizer step of the ai-ml-scientist prompt."""
    i = text.find("### Step 2")
    j = text.find("### Step 3")
    assert i != -1 and j > i, "Step 2..Step 3 span not found"
    return text[i:j]


@pytest.mark.parametrize("which", ["ml_prompt", "ml_prompt_ledidi"])
def test_the_optimizer_step_takes_its_plan_from_the_brief(which, request):
    step2 = _step2(request.getfixturevalue(which))
    assert _CITES_BRIEF.search(step2), (
        "Step 2 never names the task brief as the source of the plan, so the "
        "agent has nothing to follow but this prompt"
    )


@pytest.mark.parametrize("which", ["ml_prompt", "ml_prompt_ledidi"])
def test_three_atac_starts_plus_one_random_is_expressible_and_labelled(which, request):
    """A typical plan: 3 endogenous-accessible starts + 1 random.

    Mechanism, not prose: the prompt must carry the three `seed_source` values
    a downstream reader keys on, and require a per-start provenance line. A
    report that cannot distinguish an ATAC-peak start from a random one cannot
    be read, whatever words the prompt used to ask for it.
    """
    step2 = _step2(request.getfixturevalue(which))
    for value in ('"atac_peak"', '"random_seed"', '"endogenous_warmstart"'):
        assert value in step2, f"seed_source value {value} is not offered to the agent"
    assert "seed_provenance" in step2, (
        "no per-start provenance field is required, so which starts were "
        "endogenous is unrecoverable from the report"
    )
    # An endogenous start must be passable as a sequence, and a random start
    # must be expressible by omission -- both mechanisms, not phrasings.
    assert "start_sequence" in step2


def test_the_start_ceiling_is_disclosed_as_clipping(ml_prompt):
    """The ceiling CLIPS silently; a prompt that hides that repeats the defect."""
    assert "AGENTICCRE_MAX_OPT_INITS" in ml_prompt
    i = ml_prompt.find("AGENTICCRE_MAX_OPT_INITS")
    window = ml_prompt[max(0, i - 400):i + 400].lower()
    assert "clip" in window, (
        "the start ceiling is named but its behaviour is not: it truncates an "
        "over-long grid instead of refusing it, which is what let a wrong plan "
        "pass a start-count check"
    )


def test_a_fallback_is_given_for_a_brief_that_names_neither(ml_prompt):
    """"Read it off the brief" needs a defined behaviour when the brief is silent."""
    step2 = _step2(ml_prompt)
    para = [p for p in _paragraphs(step2) if re.search(r"\bneither\b|\bno seed set\b", p, re.I)]
    assert para, "no instruction covers a brief that specifies no plan at all"
    assert re.search(r"fallback|smallest", " ".join(para), re.I), (
        "the no-plan branch must be marked as a fallback, or it reads as a "
        "recommended grid"
    )


# --------------------------------------------------------------------------
# Stage arguments: a tool default is not a record of what was scored.
# --------------------------------------------------------------------------

@pytest.mark.parametrize("which", ["ml_prompt", "ml_prompt_ledidi"])
def test_every_optimizer_and_predictor_call_must_name_its_stage(which, request):
    text = request.getfixturevalue(which)
    assert re.search(r"stage explicitly|explicitly on every", text, re.I), (
        "the prompt does not require an explicit stage argument"
    )
    assert re.search(r"default is (?:not|never) a substitute|[Nn]ever rely on", text), (
        "the prompt does not forbid relying on a stage default; another agent "
        "is making the tool defaults checkpoint-aware, but a default is not a "
        "record of the stage the agent scored"
    )
    assert "timepoint=" in text


def test_reported_scores_must_name_the_checkpoint_and_the_stage(ml_prompt):
    assert re.search(
        r"names the checkpoint and the stage|checkpoint .{0,40}and the stage",
        ml_prompt,
    ), "T / B / gap may still be reported without a checkpoint and a stage"


# --------------------------------------------------------------------------
# Regression guards on the headless rules that share this prompt.
# --------------------------------------------------------------------------

def test_the_headless_rules_survived_the_rewrite(ml_prompt):
    """These three lines are load-bearing.

    The commit-never-defer rule cut ungrounded NONE returns from 5/15 to 1/15.
    The prose-question line closed the path around the AskUserQuestion
    sentinel. The third line sends an ambiguous label back to the
    orchestrator: this sub-agent holds no question tool, so the earlier
    instruction to load one with ToolSearch could not be obeyed (issue #737).
    """
    assert "COMMIT, and record your reasoning" in ml_prompt
    assert "a question asked as\nprose is not answered at all" in ml_prompt or \
        "question asked as prose is not answered at all" in " ".join(ml_prompt.split())
    assert "choice back to the orchestrator ONCE" in ml_prompt
    assert "AskUserQuestion" not in ml_prompt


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
