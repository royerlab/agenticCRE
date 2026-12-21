"""A sequence-less optimizer call must not erase a design already made.

Issue #840 preserves the whole design, including its scores. Issue #803
still rejects a run that has no design. All expected values are literals,
independent of the outcome helper and its error-message constant.
"""

import json
from unittest.mock import Mock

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
    assert agent._result.scores == {}
    assert agent._result.metadata["scores_not_for_designed_sequence"] == {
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
    }[tool_name]
    # No delivered design means its target and timepoint remain unset (#845).
    assert agent._result.target_celltype is None
    assert agent._result.timepoint is None
    assert agent._result.metadata["failed_design_calls"] == [tool_name]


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


# All nine design branches contribute nothing to ``scores`` without a sequence
# (#845). A no-sequence call's numbers go to
# metadata["scores_not_for_designed_sequence"].
SCORES_AFTER_A_FAILED_CALL = {
    "optimize_sequence": {},
    "grelu_optimize": {},
    "mammalian_optimize": {},
    "decima_optimize": {},
    "ledidi_optimize": {},
    "similarity_optimize": {},
    "multi_init_optimize": {},
    "ledidi_edit": {},
    "decima_optimize_seeds_wait": {},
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


def test_successful_edit_replaces_optimizer_scores(agent):
    _call(agent, "ledidi_optimize", {
        "best_sequence": "AAAAAAAAAAAAAAAAAAAA", "best_score": 0.9,
        "start_score": 0.2, "improvement": 0.7,
        "target_mean": 2.0, "background_mean": 0.4,
    })
    _call(agent, "ledidi_edit", {
        "edited_sequence": "CCCCCCCCCCCCCCCCCCCC", "final_score": 0.55, "num_edits": 12,
    })
    agent._extract_results_from_tool_calls()

    assert agent._result.designed_sequence == "CCCCCCCCCCCCCCCCCCCC"
    assert agent._result.scores == {"final_score": 0.55, "num_edits": 12}
    assert "specificity" not in agent._result.scores
    assert "start_score" not in agent._result.scores
    assert "improvement" not in agent._result.scores
    assert "target_mean" not in agent._result.scores
    assert "background_mean" not in agent._result.scores


def test_successful_optimizer_replaces_edit_scores(agent):
    _call(agent, "ledidi_edit", {
        "edited_sequence": "CCCCCCCCCCCCCCCCCCCC", "final_score": 0.55, "num_edits": 12,
    })
    _call(agent, "ledidi_optimize", {
        "best_sequence": "AAAAAAAAAAAAAAAAAAAA", "best_score": 0.9,
        "start_score": 0.2, "improvement": 0.7,
        "target_mean": 2.0, "background_mean": 0.4,
    })
    agent._extract_results_from_tool_calls()

    assert agent._result.designed_sequence == "AAAAAAAAAAAAAAAAAAAA"
    assert agent._result.scores == {
        "specificity": 0.9, "start_score": 0.2, "improvement": 0.7,
        "target_mean": 2.0, "background_mean": 0.4,
    }
    assert "final_score" not in agent._result.scores
    assert "num_edits" not in agent._result.scores


def test_missing_optimizer_and_successful_edit_agree_in_both_orders():
    calls = [
        ("ledidi_optimize", {
            "best_score": 0.9, "start_score": 0.2, "improvement": 0.7,
            "target_mean": 2.0, "background_mean": 0.4,
            "target_celltype": "notochord", "timepoint": "24hpf",
        }),
        ("ledidi_edit", {
            "edited_sequence": "CCCCCCCCCCCCCCCCCCCC", "final_score": 0.55, "num_edits": 12,
        }),
    ]
    results = []
    for ordered_calls in (calls, list(reversed(calls))):
        agent = AgenticCREAgent(verbose=False)
        for tool_name, output in ordered_calls:
            _call(agent, tool_name, output)
        agent._extract_results_from_tool_calls()
        result = agent._result
        assert result.designed_sequence == "CCCCCCCCCCCCCCCCCCCC"
        assert result.scores == {"final_score": 0.55, "num_edits": 12}
        assert result.metadata["failed_design_calls"] == ["ledidi_optimize"]
        assert result.metadata["scores_not_for_designed_sequence"] == {
            "specificity": 0.9, "start_score": 0.2, "improvement": 0.7,
            "target_mean": 2.0, "background_mean": 0.4,
        }
        assert result.target_celltype is None
        assert result.timepoint is None
        assert result.status == "designed"
        assert result.success is True
        assert result.error_message is None
        results.append(result)

    assert results[0].designed_sequence == results[1].designed_sequence
    assert results[0].scores == results[1].scores
    assert results[0].metadata["failed_design_calls"] == results[1].metadata["failed_design_calls"]
    assert (results[0].metadata["scores_not_for_designed_sequence"]
            == results[1].metadata["scores_not_for_designed_sequence"])


def test_successful_decima_does_not_fabricate_missing_metrics(agent):
    _call(agent, "decima_optimize", {
        "best_sequence": "AAAAAAAAAAAAAAAAAAAA", "best_score": 0.9,
    })
    agent._extract_results_from_tool_calls()

    assert agent._result.scores == {"specificity": 0.9}
    assert "start_score" not in agent._result.scores
    assert "improvement" not in agent._result.scores
    assert "target_mean" not in agent._result.scores
    assert "background_mean" not in agent._result.scores


@pytest.mark.parametrize("tool_name", [
    "optimize_sequence", "grelu_optimize", "mammalian_optimize",
    "decima_optimize", "ledidi_optimize", "similarity_optimize",
    "multi_init_optimize", "ledidi_edit", "decima_optimize_seeds_wait",
])
def test_missing_sequence_records_outcome_once(agent, monkeypatch, tool_name):
    record_outcome = Mock(wraps=agent._record_design_outcome)
    monkeypatch.setattr(agent, "_record_design_outcome", record_outcome)
    _call(agent, tool_name, {"status": "ok"})
    agent._extract_results_from_tool_calls()

    record_outcome.assert_called_once_with(tool_name)
    assert agent._result.status == "failed"
    assert agent._result.success is False
    assert agent._result.metadata["failed_design_calls"] == [tool_name]


def test_failed_optimizer_keeps_existing_design_scores_and_metadata_840(agent):
    _call(agent, "similarity_optimize", {
        "best_sequence": "AAAAAAAAAAAAAAAAAAAA", "best_score": 0.9,
        "start_score": 0.2, "improvement": 0.7, "similarity": 0.75,
        "target_celltype": "notochord", "timepoint": "24hpf",
    })
    agent._extract_results_from_tool_calls()
    _call(agent, "multi_init_optimize", {
        "best_score": 99, "target_celltype": "myotome", "timepoint": "48hpf",
    })
    agent._extract_results_from_tool_calls()

    result = agent._result
    assert result.designed_sequence == "AAAAAAAAAAAAAAAAAAAA"
    assert result.sequence_provenance == "tool"
    assert result.status == "designed"
    assert result.success is True
    assert result.error_message is None
    assert result.scores == {
        "specificity": 0.9, "start_score": 0.2, "improvement": 0.7,
        "sequence_similarity": 0.75,
    }
    assert result.target_celltype == "notochord"
    assert result.timepoint == "24hpf"
    assert result.metadata["optimization_method"] == "similarity_weighted"
    assert result.metadata["design_selection_required"] is False
    assert result.metadata["failed_design_calls"] == ["multi_init_optimize"]
    assert result.metadata["scores_not_for_designed_sequence"] == {"specificity": 99}


def test_repeated_assembly_rebuilds_scores_failures_and_quarantine(agent):
    _call(agent, "ledidi_optimize", {
        "best_score": 0.9, "start_score": 0.2, "improvement": 0.7,
        "target_mean": 2.0, "background_mean": 0.4,
    })
    _call(agent, "ledidi_edit", {
        "edited_sequence": "CCCCCCCCCCCCCCCCCCCC", "final_score": 0.55, "num_edits": 12,
    })
    _call(agent, "similarity_optimize", {"similarity": 0.75})

    assemblies = []
    for _ in range(3):
        agent._extract_results_from_tool_calls()
        result = agent._result
        assert result.scores == {"final_score": 0.55, "num_edits": 12}
        assert result.metadata["failed_design_calls"] == ["ledidi_optimize", "similarity_optimize"]
        assert result.metadata["scores_not_for_designed_sequence"] == {
            "specificity": 0.9, "start_score": 0.2, "improvement": 0.7,
            "target_mean": 2.0, "background_mean": 0.4, "sequence_similarity": 0.75,
        }
        assemblies.append((
            dict(result.scores), list(result.metadata["failed_design_calls"]),
            dict(result.metadata["scores_not_for_designed_sequence"]),
        ))
        assert assemblies[-1] == assemblies[0]


def test_optimize_sequence_without_sequence_quarantines_only_reported_metrics(agent):
    _call(agent, "optimize_sequence", {
        "best_score": 0.9, "start_score": 0.2, "improvement": 0.7,
        "target_mean": 2.0, "background_mean": 0.4,
        "target_mean_final": 3.0, "background_mean_final": 0.1,
        "target_celltype": "notochord", "timepoint": "24hpf",
    })
    agent._extract_results_from_tool_calls()

    result = agent._result
    assert result.designed_sequence is None
    assert result.scores == {}
    assert result.metadata["scores_not_for_designed_sequence"] == {
        "best_score": 0.9, "start_score": 0.2, "improvement": 0.7,
        "target_mean": 2.0, "background_mean": 0.4,
    }
    assert result.metadata["failed_design_calls"] == ["optimize_sequence"]
    assert "design_selection_required" not in result.metadata
    assert "optimization_result" not in result.metadata
    assert result.target_celltype is None
    assert result.timepoint is None
    assert result.status == "failed"
    assert result.success is False


def test_three_assemblies_do_not_duplicate_failures_without_a_design(agent):
    _call(agent, "optimize_sequence", {"best_score": 0.9})
    _call(agent, "ledidi_edit", {"final_score": 0.55, "num_edits": 12})

    histories = []
    for _ in range(3):
        agent._extract_results_from_tool_calls()
        result = agent._result
        assert result.metadata["failed_design_calls"] == ["optimize_sequence", "ledidi_edit"]
        assert result.scores == {}
        assert result.metadata["scores_not_for_designed_sequence"] == {
            "best_score": 0.9, "final_score": 0.55, "num_edits": 12,
        }
        histories.append(list(result.metadata["failed_design_calls"]))
        assert histories[-1] == histories[0]


# Polygraph's naturalness is the one entry in ``scores`` that no optimizer
# branch reports. The Polygraph branch writes it, and the reconciliation at
# the end of assembly decides where it belongs: bound to the design when
# Polygraph scored that sequence, quarantined when it scored another one.
# Assigning an optimizer's dict must not drop it before that reconciliation
# runs, or the orphan reaches neither place and is lost (#845).
NATURALNESS = 0.42
DESIGNED = "A" * 200
OTHER = "G" * 200


def _polygraph(agent, sequence, naturalness):
    agent._result.tool_calls.append({
        "tool_name": "mcp__analysis__polygraph_score",
        "tool_input": {"sequences": [sequence]},
        "tool_output": json.dumps({"scores": [{"naturalness": naturalness}]}),
    })


def _design_output(sequence_key):
    return {
        sequence_key: DESIGNED,
        "best_score": 2.5, "start_score": 0.5, "improvement": 2.0,
        "target_mean": 3.0, "background_mean": 0.5, "similarity": 0.75,
        "final_score": 2.5, "num_edits": 7,
    }


@pytest.mark.parametrize("optimizer", OPTIMIZERS, ids=lambda o: o[0])
def test_naturalness_of_the_design_survives_the_score_assignment(agent, optimizer):
    """Polygraph scored this sequence, so its naturalness stays in scores."""
    tool_name, sequence_key = optimizer
    _polygraph(agent, DESIGNED, NATURALNESS)
    _call(agent, tool_name, _design_output(sequence_key))
    agent._extract_results_from_tool_calls()

    assert agent._result.designed_sequence == DESIGNED
    assert agent._result.scores == {**EXPECTED_SCORES[tool_name], "naturalness": 0.42}
    assert "scores_not_for_designed_sequence" not in agent._result.metadata


@pytest.mark.parametrize("optimizer", OPTIMIZERS, ids=lambda o: o[0])
def test_naturalness_of_another_sequence_is_quarantined_not_lost(agent, optimizer):
    """Polygraph scored a different sequence, so its naturalness is quarantined.

    Without the carry-forward the optimizer's assignment deletes the value
    during the replay, the reconciliation finds nothing to move, and the
    number reaches neither ``scores`` nor the quarantine.
    """
    tool_name, sequence_key = optimizer
    _polygraph(agent, OTHER, NATURALNESS)
    _call(agent, tool_name, _design_output(sequence_key))
    agent._extract_results_from_tool_calls()

    assert agent._result.designed_sequence == DESIGNED
    assert agent._result.scores == EXPECTED_SCORES[tool_name]
    assert "naturalness" not in agent._result.scores
    assert agent._result.metadata["scores_not_for_designed_sequence"] == {
        "naturalness": 0.42,
    }


@pytest.mark.parametrize("optimizer", OPTIMIZERS, ids=lambda o: o[0])
def test_naturalness_survives_a_second_optimizer_branch(agent, optimizer):
    """A later branch replaces the earlier branch's metrics, not naturalness."""
    tool_name, sequence_key = optimizer
    _polygraph(agent, DESIGNED, NATURALNESS)
    _call(agent, "multi_init_optimize", {"best_sequence": OTHER, "best_score": 9.9})
    _call(agent, tool_name, _design_output(sequence_key))
    agent._extract_results_from_tool_calls()

    assert agent._result.designed_sequence == DESIGNED
    assert agent._result.scores == {**EXPECTED_SCORES[tool_name], "naturalness": 0.42}
    if tool_name != "multi_init_optimize":
        assert agent._result.scores.get("specificity") != 9.9


def test_a_failed_call_quarantines_its_own_metrics_and_keeps_naturalness(agent):
    """The quarantine takes the failed call's numbers; naturalness stays bound."""
    _polygraph(agent, DESIGNED, NATURALNESS)
    _call(agent, "ledidi_optimize", {"best_sequence": DESIGNED, "best_score": 2.5})
    _call(agent, "decima_optimize", {"best_score": 7.7, "target_mean": 8.8})
    agent._extract_results_from_tool_calls()

    assert agent._result.designed_sequence == DESIGNED
    assert agent._result.scores == {"specificity": 2.5, "naturalness": 0.42}
    assert agent._result.metadata["scores_not_for_designed_sequence"] == {
        "specificity": 7.7, "target_mean": 8.8,
    }
    assert agent._result.metadata["failed_design_calls"] == ["decima_optimize"]
