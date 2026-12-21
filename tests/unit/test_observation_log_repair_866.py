"""A partial observation log must be repaired, not left partial (#866).

The earlier guard rebuilt only a missing or empty file, so a log that lost
records kept the gap for good. Measured on a gateway design run of 2026-12-21:
69 records written for 128 completed calls, with the file non-empty, so the
fallback never ran.

Every expected value here is a literal.
"""

import json

from agenticcre.agent import AgenticCREAgent
from agenticcre.hooks import FileLoggingHooks


def _agent(tmp_path, n_calls, duration_ms=None):
    agent = AgenticCREAgent(verbose=False)
    agent._hooks = FileLoggingHooks(log_dir=str(tmp_path), session_id="t", goal="g")
    # start_session is what creates session_dir and names the log files.
    agent._hooks.start_session(session_id="t", goal="g")
    for i in range(n_calls):
        call = {
            "tool_name": "mcp__optimization__ledidi_optimize",
            "tool_input": {},
            "tool_output": json.dumps({"best_sequence": "ACGT"}),
        }
        if duration_ms is not None:
            call["duration_ms"] = duration_ms
        agent._result.tool_calls.append(call)
    return agent


def _write_log(agent, n_records):
    with open(agent._hooks.observation_log_file, "w") as handle:
        for i in range(n_records):
            handle.write(json.dumps({"step": i + 1, "tool": "live"}) + "\n")


def _records(agent):
    path = agent._hooks.observation_log_file
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_a_complete_log_is_left_alone(tmp_path):
    """The control. A rebuild here would destroy the live records."""
    agent = _agent(tmp_path, 5)
    _write_log(agent, 5)
    agent._repair_observation_log()
    assert agent._result.metadata["observation_log"] == {
        "present": 5, "expected": 5, "rebuilt": False, "status": "complete",
    }
    assert [r["tool"] for r in _records(agent)] == ["live"] * 5


def test_a_partial_log_is_rebuilt(tmp_path):
    """69 of 128, scaled down. This is the case the old guard could not reach."""
    agent = _agent(tmp_path, 8)
    _write_log(agent, 3)
    agent._repair_observation_log()
    assert agent._result.metadata["observation_log"] == {
        "present": 3, "expected": 8, "rebuilt": True, "status": "repaired",
    }
    assert len(_records(agent)) == 8


def test_an_empty_log_is_still_rebuilt(tmp_path):
    """The old behaviour must survive the change."""
    agent = _agent(tmp_path, 4)
    agent._hooks.observation_log_file.write_text("")
    agent._repair_observation_log()
    assert agent._result.metadata["observation_log"]["rebuilt"] is True
    assert len(_records(agent)) == 4


def test_a_missing_log_is_still_rebuilt(tmp_path):
    agent = _agent(tmp_path, 2)
    if agent._hooks.observation_log_file.exists():
        agent._hooks.observation_log_file.unlink()
    agent._repair_observation_log()
    assert agent._result.metadata["observation_log"] == {
        "present": 0, "expected": 2, "rebuilt": True, "status": "repaired",
    }
    assert len(_records(agent)) == 2


def test_a_log_longer_than_the_call_list_is_not_truncated(tmp_path):
    """Rebuilding here would delete records the run really wrote."""
    agent = _agent(tmp_path, 2)
    _write_log(agent, 6)
    agent._repair_observation_log()
    assert agent._result.metadata["observation_log"]["rebuilt"] is False
    assert len(_records(agent)) == 6


def test_no_calls_and_no_log_is_complete_not_repaired(tmp_path):
    """Zero against zero is agreement, not a gap. A rebuild would be noise."""
    agent = _agent(tmp_path, 0)
    if agent._hooks.observation_log_file.exists():
        agent._hooks.observation_log_file.unlink()
    agent._repair_observation_log()
    assert agent._result.metadata["observation_log"] == {
        "present": 0, "expected": 0, "rebuilt": False, "status": "complete",
    }


def test_a_rebuilt_record_carries_the_recorded_duration(tmp_path):
    """The remaining half of the orphaned 37b4b4e5: duration_s was hardcoded None."""
    agent = _agent(tmp_path, 3, duration_ms=2500)
    agent._hooks.observation_log_file.write_text("")
    agent._repair_observation_log()
    assert [r["duration_s"] for r in _records(agent)] == [2.5, 2.5, 2.5]


def test_a_call_without_a_duration_rebuilds_to_none(tmp_path):
    agent = _agent(tmp_path, 2)
    agent._hooks.observation_log_file.write_text("")
    agent._repair_observation_log()
    assert [r["duration_s"] for r in _records(agent)] == [None, None]
