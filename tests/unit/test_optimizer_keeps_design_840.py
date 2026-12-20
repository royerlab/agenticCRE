"""A sequence-less optimizer call must not erase a design already made.

Issue #840 preserves the whole design, including its scores. Issue #803
still rejects a run that has no design. All expected values are literals,
independent of the outcome helper and its error-message constant.
"""

import json

import pytest

from agenticcre.agent import AgenticCREAgent


OPTIMIZERS = [
    ("optimize_sequence", "best_sequence"),
    ("grelu_optimize", "best_sequence"),
    ("mammalian_optimize", "best_sequence"),
    ("decima_optimize", "best_sequence"),
    ("ledidi_optimize", "best_sequence"),
    ("similarity_optimize", "best_sequence"),
    ("multi_init_optimize", "best_sequence"),
    ("ledidi_edit", "edited_sequence"),
]

EXPECTED_SCORES = {
    "optimize_sequence": {"best_score": 2.5, "start_score": 0.5, "improvement": 2.0,
                          "target_mean": 3.0, "background_mean": 0.5},
    "grelu_optimize": {"best_score": 2.5, "start_score": 0.5, "improvement": 2.0,
                       "target_mean": 3.0, "background_mean": 0.5},
    "mammalian_optimize": {"best_score": 2.5, "start_score": 0.5, "improvement": 2.0,
                           "target_mean": 3.0, "background_mean": 0.5},
    "decima_optimize": {"specificity": 2.5, "start_score": 0.5, "improvement": 2.0,
                        "target_mean": 3.0, "background_mean": 0.5},
    "ledidi_optimize": {"specificity": 2.5, "start_score": 0.5, "improvement": 2.0,
                        "target_mean": 3.0, "background_mean": 0.5},
    "similarity_optimize": {"specificity": 2.5, "start_score": 0.5,
                            "improvement": 2.0, "sequence_similarity": 0.75},
    "multi_init_optimize": {"specificity": 2.5},
    "ledidi_edit": {"final_score": 2.5, "num_edits": 7},
}

EXPECTED_FAILED_CALLS = {
    "optimize_sequence": ["optimize_sequence"],
    "grelu_optimize": ["grelu_optimize"],
    "mammalian_optimize": ["mammalian_optimize"],
    "decima_optimize": ["decima_optimize"],
    "ledidi_optimize": ["ledidi_optimize"],
    "similarity_optimize": ["similarity_optimize"],
    "multi_init_optimize": ["multi_init_optimize"],
    "ledidi_edit": ["ledidi_edit"],
}

MISSING_MESSAGES = {
    "optimize_sequence": "optimize_sequence returned no sequence. A tool whose purpose is to "
                         "produce one reported none, so this run designed nothing.",
    "grelu_optimize": "grelu_optimize returned no sequence. A tool whose purpose is to "
                      "produce one reported none, so this run designed nothing.",
    "mammalian_optimize": "mammalian_optimize returned no sequence. A tool whose purpose is to "
                          "produce one reported none, so this run designed nothing.",
    "decima_optimize": "decima_optimize returned no sequence. A tool whose purpose is to "
                       "produce one reported none, so this run designed nothing.",
    "ledidi_optimize": "ledidi_optimize returned no sequence. A tool whose purpose is to "
                       "produce one reported none, so this run designed nothing.",
    "similarity_optimize": "similarity_optimize returned no sequence. A tool whose purpose is to "
                           "produce one reported none, so this run designed nothing.",
    "multi_init_optimize": "multi_init_optimize returned no sequence. A tool whose purpose is to "
                           "produce one reported none, so this run designed nothing.",
    "ledidi_edit": "ledidi_edit returned no sequence. A tool whose purpose is to "
                   "produce one reported none, so this run designed nothing.",
}


@pytest.fixture
def agent():
    # Use the real agent and recorded JSON tool-output path, as in #808.
    return AgenticCREAgent(verbose=False)


def _call(agent, tool_name, output):
    agent._result.tool_calls.append({
        "tool_name": "mcp__optimization__" + tool_name,
        "tool_input": {},
        "tool_output": json.dumps(output),
    })


def _assert_design(result):
    assert result.designed_sequence == "ACGTACGTACGTACGTACGT"
    assert result.sequence_provenance == "tool"
    assert result.status == "designed"
    assert result.success is True
    assert result.error_message is None


def _assert_branch_design(result, tool_name):
    _assert_design(result)
    assert result.scores == EXPECTED_SCORES[tool_name]
    if tool_name == "ledidi_edit":
        assert result.target_celltype is None
        assert result.timepoint is None
    else:
        assert result.target_celltype == "notochord"
        assert result.timepoint == "24hpf"
    assert result.metadata["design_selection_required"] is False


@pytest.fixture(params=OPTIMIZERS, ids=[tool for tool, key in OPTIMIZERS])
def optimizer(request):
    return request.param


@pytest.fixture
def designed_agent(agent, optimizer):
    tool_name, sequence_key = optimizer
    _call(agent, tool_name, {
        sequence_key: "ACGTACGTACGTACGTACGT",
        "target_celltype": "notochord", "timepoint": "24hpf",
        "best_score": 2.5, "start_score": 0.5, "improvement": 2.0,
        "target_mean": 3.0, "background_mean": 0.5, "similarity": 0.75,
        "final_score": 2.5, "num_edits": 7,
    })
    agent._extract_results_from_tool_calls()
    _assert_branch_design(agent._result, tool_name)
    assert "failed_design_calls" not in agent._result.metadata
    return agent


@pytest.fixture
def edited_agent(agent):
    _call(agent, "ledidi_edit", {
        "edited_sequence": "ACGTACGTACGTACGTACGT", "final_score": 2.5, "num_edits": 7,
    })
    agent._extract_results_from_tool_calls()
    _assert_design(agent._result)
    assert agent._result.scores == {"final_score": 2.5, "num_edits": 7}
    assert "failed_design_calls" not in agent._result.metadata
    return agent


def test_exact_ledidi_edit_repro_keeps_design_and_scores(edited_agent):
    _call(edited_agent, "ledidi_edit", {
        "status": "ok", "message": "no edits improved the objective",
    })
    edited_agent._extract_results_from_tool_calls()
    _assert_design(edited_agent._result)
    assert edited_agent._result.scores == {"final_score": 2.5, "num_edits": 7}
    assert edited_agent._result.metadata["failed_design_calls"] == ["ledidi_edit"]


def test_every_optimizer_keeps_design_when_sequence_is_absent(designed_agent, optimizer):
    tool_name, sequence_key = optimizer
    _call(designed_agent, tool_name, {"status": "ok"})
    designed_agent._extract_results_from_tool_calls()
    _assert_branch_design(designed_agent._result, tool_name)
    assert designed_agent._result.metadata["failed_design_calls"] == EXPECTED_FAILED_CALLS[tool_name]


def test_first_call_without_sequence_still_fails_803(agent, optimizer):
    tool_name, sequence_key = optimizer
    assert agent._result.designed_sequence is None
    assert agent._result.sequence_provenance == "unknown"
    _call(agent, tool_name, {"status": "ok"})
    agent._extract_results_from_tool_calls()
    assert agent._result.designed_sequence is None
    assert agent._result.sequence_provenance == "unknown"
    assert agent._result.status == "failed"
    assert agent._result.success is False
    assert agent._result.error_message == MISSING_MESSAGES[tool_name]


def test_first_missing_sequence_keeps_summary_for_provenance(agent, optimizer):
    tool_name, sequence_key = optimizer
    assert agent._result.designed_sequence is None
    assert agent._result.sequence_provenance == "unknown"
    _call(agent, tool_name, {
        "target_celltype": "notochord", "timepoint": "24hpf",
        "best_score": 2.5, "start_score": 0.5, "improvement": 2.0,
        "target_mean": 3.0, "background_mean": 0.5, "similarity": 0.75,
        "final_score": 2.5, "num_edits": 7,
    })
    agent._extract_results_from_tool_calls()
    assert agent._result.designed_sequence is None
    assert agent._result.sequence_provenance == "unknown"
    assert agent._result.status == "failed"
    assert agent._result.success is False
    assert agent._result.error_message == MISSING_MESSAGES[tool_name]
    assert agent._result.scores == EXPECTED_SCORES[tool_name]
    if tool_name == "ledidi_edit":
        assert agent._result.target_celltype is None
        assert agent._result.timepoint is None
    else:
        assert agent._result.target_celltype == "notochord"
        assert agent._result.timepoint == "24hpf"
    assert "failed_design_calls" not in agent._result.metadata


@pytest.mark.parametrize("sequence", [None, "", "   ", "\n", 123, {"bases": "ACGT"}])
def test_unusable_sequence_keeps_existing_design(designed_agent, optimizer, sequence):
    tool_name, sequence_key = optimizer
    _call(designed_agent, tool_name, {
        sequence_key: sequence, "target_celltype": "myotome", "timepoint": "48hpf",
        "best_score": 99, "final_score": 99, "num_edits": 99,
    })
    designed_agent._extract_results_from_tool_calls()
    _assert_branch_design(designed_agent._result, tool_name)
    assert designed_agent._result.metadata["failed_design_calls"] == EXPECTED_FAILED_CALLS[tool_name]


@pytest.mark.parametrize("sequence", [None, "", "   ", "\n", 123, {"bases": "ACGT"}])
def test_unusable_first_sequence_still_fails_803(agent, optimizer, sequence):
    tool_name, sequence_key = optimizer
    assert agent._result.designed_sequence is None
    assert agent._result.sequence_provenance == "unknown"
    _call(agent, tool_name, {sequence_key: sequence, "best_score": 99})
    agent._extract_results_from_tool_calls()
    assert agent._result.designed_sequence is None
    assert agent._result.sequence_provenance == "unknown"
    assert agent._result.status == "failed"
    assert agent._result.success is False
    assert agent._result.error_message == MISSING_MESSAGES[tool_name]


def test_later_usable_sequence_replaces_design_and_scores(designed_agent, optimizer):
    tool_name, sequence_key = optimizer
    _call(designed_agent, tool_name, {
        sequence_key: "TTTTCCCCAAAAGGGGTTTT",
        "target_celltype": "myotome", "timepoint": "48hpf",
        "best_score": 4.5, "start_score": 2.5, "improvement": 2.0,
        "target_mean": 5.0, "background_mean": 0.5, "similarity": 0.9,
        "final_score": 4.5, "num_edits": 9,
    })
    designed_agent._extract_results_from_tool_calls()
    result = designed_agent._result
    assert result.designed_sequence == "TTTTCCCCAAAAGGGGTTTT"
    assert result.sequence_provenance == "tool"
    assert result.status == "designed"
    assert result.success is True
    assert result.error_message is None
    assert result.scores == {
        "optimize_sequence": {"best_score": 4.5, "start_score": 2.5, "improvement": 2.0,
                              "target_mean": 5.0, "background_mean": 0.5},
        "grelu_optimize": {"best_score": 4.5, "start_score": 2.5, "improvement": 2.0,
                           "target_mean": 5.0, "background_mean": 0.5},
        "mammalian_optimize": {"best_score": 4.5, "start_score": 2.5, "improvement": 2.0,
                               "target_mean": 5.0, "background_mean": 0.5},
        "decima_optimize": {"specificity": 4.5, "start_score": 2.5, "improvement": 2.0,
                            "target_mean": 5.0, "background_mean": 0.5},
        "ledidi_optimize": {"specificity": 4.5, "start_score": 2.5, "improvement": 2.0,
                            "target_mean": 5.0, "background_mean": 0.5},
        "similarity_optimize": {"specificity": 4.5, "start_score": 2.5,
                                "improvement": 2.0, "sequence_similarity": 0.9},
        "multi_init_optimize": {"specificity": 4.5},
        "ledidi_edit": {"final_score": 4.5, "num_edits": 9},
    }[tool_name]
    if tool_name != "ledidi_edit":
        assert result.target_celltype == "myotome"
        assert result.timepoint == "48hpf"
    assert "failed_design_calls" not in result.metadata


def test_repeated_failed_calls_are_both_recorded(edited_agent):
    _call(edited_agent, "ledidi_edit", {"status": "ok"})
    _call(edited_agent, "ledidi_edit", {"status": "ok"})
    edited_agent._extract_results_from_tool_calls()
    _assert_design(edited_agent._result)
    assert edited_agent._result.scores == {"final_score": 2.5, "num_edits": 7}
    assert edited_agent._result.metadata["failed_design_calls"] == ["ledidi_edit", "ledidi_edit"]


def test_failed_calls_keep_call_order_across_tools(edited_agent):
    _call(edited_agent, "similarity_optimize", {"status": "ok"})
    _call(edited_agent, "ledidi_edit", {"status": "ok"})
    _call(edited_agent, "similarity_optimize", {"status": "ok"})
    edited_agent._extract_results_from_tool_calls()
    _assert_design(edited_agent._result)
    assert edited_agent._result.scores == {"final_score": 2.5, "num_edits": 7}
    assert edited_agent._result.metadata["failed_design_calls"] == [
        "similarity_optimize", "ledidi_edit", "similarity_optimize",
    ]


def test_success_after_failed_call_keeps_failure_history(edited_agent):
    _call(edited_agent, "ledidi_edit", {"status": "ok"})
    _call(edited_agent, "ledidi_edit", {
        "edited_sequence": "TTTTCCCCAAAAGGGGTTTT", "final_score": 4.5, "num_edits": 9,
    })
    edited_agent._extract_results_from_tool_calls()
    result = edited_agent._result
    assert result.designed_sequence == "TTTTCCCCAAAAGGGGTTTT"
    assert result.sequence_provenance == "tool"
    assert result.status == "designed"
    assert result.success is True
    assert result.error_message is None
    assert result.scores == {"final_score": 4.5, "num_edits": 9}
    assert result.metadata["failed_design_calls"] == ["ledidi_edit"]


def test_empty_seed_wait_keeps_design_and_scores(edited_agent):
    _call(edited_agent, "decima_optimize_seeds_wait", {"seeds": [], "best_seed": None})
    edited_agent._extract_results_from_tool_calls()
    _assert_design(edited_agent._result)
    assert edited_agent._result.scores == {"final_score": 2.5, "num_edits": 7}
    assert edited_agent._result.metadata["failed_design_calls"] == ["decima_optimize_seeds_wait"]


def test_empty_first_seed_wait_still_fails_803(agent):
    assert agent._result.designed_sequence is None
    assert agent._result.sequence_provenance == "unknown"
    _call(agent, "decima_optimize_seeds_wait", {"seeds": [], "best_seed": None})
    agent._extract_results_from_tool_calls()
    assert agent._result.designed_sequence is None
    assert agent._result.sequence_provenance == "unknown"
    assert agent._result.status == "failed"
    assert agent._result.success is False
    assert agent._result.error_message == (
        "decima_optimize_seeds_wait returned no sequence. A tool whose purpose is to "
        "produce one reported none, so this run designed nothing."
    )


def test_seed_selection_still_deliberately_clears_existing_design(edited_agent):
    _call(edited_agent, "decima_optimize_seeds_wait", {
        "seeds": [
            {"best_sequence": "TTTTCCCCAAAAGGGGTTTT", "objective_mode": "log_gap"},
            {"best_sequence": "GGGGAAAACCCCTTTTGGGG", "objective_mode": "target_only"},
        ],
        "best_seed": None,
        "best_seed_per_objective": {
            "log_gap": {"best_sequence": "TTTTCCCCAAAAGGGGTTTT"},
            "target_only": {"best_sequence": "GGGGAAAACCCCTTTTGGGG"},
        },
    })
    edited_agent._extract_results_from_tool_calls()
    result = edited_agent._result
    assert result.designed_sequence is None
    assert result.sequence_provenance == "unknown"
    assert result.scores == {}
    assert result.metadata["design_selection_required"] is True
    assert result.status == "completed"
    assert result.success is True
    assert result.error_message is None
    assert "failed_design_calls" not in result.metadata


# What ``scores`` holds after a failed call on a run that has no design.
# Measured, not asserted from the code: three branches write nothing, and
# five write the zeros of ``output.get(key, 0)`` for keys the output never
# carried. Those zeros are a second defect, filed separately: they read as
# measurements of a sequence that does not exist (#845). This test pins only what
# #840 is responsible for, which is that no score recorded BEFORE the
# failed call survives it.
SCORES_AFTER_A_FAILED_CALL = {
    "optimize_sequence": {},
    "grelu_optimize": {},
    "mammalian_optimize": {},
    "decima_optimize": {"specificity": 0, "start_score": 0, "improvement": 0,
                        "target_mean": 0, "background_mean": 0},
    "ledidi_optimize": {"specificity": 0, "start_score": 0, "improvement": 0,
                        "target_mean": 0, "background_mean": 0},
    "similarity_optimize": {"specificity": 0, "start_score": 0, "improvement": 0,
                            "sequence_similarity": 0},
    "multi_init_optimize": {"specificity": 0},
    "ledidi_edit": {"final_score": 0, "num_edits": 0},
}

STALE_SCORES = {"specificity": 1.25, "target_mean": 3.0}


def test_a_failed_run_drops_the_scores_it_held(agent, optimizer):
    """A result with no sequence must not keep scores from an earlier call.

    The seeds_wait branch cleared the scores before the usable-output
    helper existed. A lost ``scores.clear()`` would be invisible to every
    other test in this file, because they all start from an agent whose
    scores are already empty, so this one seeds them first.
    """
    tool_name, sequence_key = optimizer
    agent._result.scores.update(STALE_SCORES)
    assert agent._result.scores == {"specificity": 1.25, "target_mean": 3.0}
    assert agent._result.designed_sequence is None

    _call(agent, tool_name, {"status": "ok"})
    agent._extract_results_from_tool_calls()

    assert agent._result.designed_sequence is None
    assert agent._result.status == "failed"
    assert agent._result.scores == SCORES_AFTER_A_FAILED_CALL[tool_name]
    assert 1.25 not in agent._result.scores.values()
    assert 3.0 not in agent._result.scores.values()


def test_a_failed_seed_wait_drops_the_scores_it_held(agent):
    agent._result.scores.update(STALE_SCORES)
    assert agent._result.scores == {"specificity": 1.25, "target_mean": 3.0}
    assert agent._result.designed_sequence is None

    _call(agent, "decima_optimize_seeds_wait", {"seeds": [], "best_seed": None})
    agent._extract_results_from_tool_calls()

    assert agent._result.designed_sequence is None
    assert agent._result.status == "failed"
    assert agent._result.scores == {}
