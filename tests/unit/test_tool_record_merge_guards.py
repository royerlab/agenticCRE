"""``_merge_into_written_record`` must not delete bytes, and must not merge
into a different record of the same call.

Both defects were measured on merged code (issue #781).

1. The method reads everything after the record into ``rest``, writes
   ``new_line + rest`` back, and used to truncate unconditionally. An append
   that landed between those two steps was not in ``rest``, so the write ended
   before it and the truncate deleted it. Not partially: a 136-byte append left
   0 of 136 bytes, and a 10-byte append left 0 of 10. The file still parsed
   afterwards with no unparseable lines, so no reader could tell.

2. The method trusted its remembered position after checking
   ``(event, tool_use_id)`` of the bytes there. A clean close and an error
   close of one call share the event and the id, can be the same length, and
   disagree on ``is_error``. They are opposites, so adding missing keys to the
   wrong one is not "still correct".

The timing in these tests is forced, and only the timing: the real method runs
against a real file. The file object it opens is wrapped so an outside append
lands the instant ``rest = f.read()`` returns.

Every expected value is a literal.
"""

import builtins
import hashlib
import json

import pytest

from agenticcre.hooks import FileLoggingHooks

TOOL = "mcp__optimization__decima_optimize"

#: Two payloads: one LARGER than the line's growth, one SMALLER. The old code
#: lost both in full, which is why one size is not enough to characterise it.
LARGE_APPEND = json.dumps({
    "event": "tool_start", "timestamp": "2026-12-18T10:00:09",
    "tool_name": "mcp__prediction__decima_predict", "tool_use_id": "outsider",
}).encode() + b"\n"
SMALL_APPEND = b'{"x":1}\n'


@pytest.fixture
def hooks(tmp_path):
    h = FileLoggingHooks(log_dir=str(tmp_path), session_id="guards")
    h.start_session("guards", "Test goal")
    return h


def _lines(hooks):
    if not hooks.tool_calls_file.exists():
        return []
    return [ln for ln in hooks.tool_calls_file.read_text().splitlines() if ln.strip()]


def _records(hooks):
    return [json.loads(ln) for ln in _lines(hooks)]


class _AppendsDuringTheWindow:
    """Wraps the merge's file object; appends when ``rest = f.read()`` returns.

    ``_merge_into_written_record`` calls ``read(length)`` for the record and
    then a bare ``read()`` for everything after it. Only the second one opens
    the window, so only the bare call fires the append.
    """

    def __init__(self, handle, path, payload, real_open):
        self._handle = handle
        self._path = path
        self._payload = payload
        self._real_open = real_open
        self.fired = False

    def read(self, size=-1):
        data = self._handle.read(size)
        if size == -1 and not self.fired:
            self.fired = True
            with self._real_open(self._path, "ab") as outsider:
                outsider.write(self._payload)
        return data

    def __getattr__(self, name):
        return getattr(self._handle, name)

    def __enter__(self):
        self._handle.__enter__()
        return self

    def __exit__(self, *exc):
        return self._handle.__exit__(*exc)


@pytest.fixture
def append_during_window(monkeypatch):
    """Install the wrapper for one payload. Returns the wrapper once made."""
    real_open = builtins.open
    made = {}

    def install(path, payload):
        def fake_open(file, mode="r", *args, **kwargs):
            handle = real_open(file, mode, *args, **kwargs)
            if str(file) == str(path) and mode == "r+b":
                wrapper = _AppendsDuringTheWindow(handle, path, payload, real_open)
                made["wrapper"] = wrapper
                return wrapper
            return handle

        monkeypatch.setattr(builtins, "open", fake_open)
        return made

    return install


def _two_records(hooks):
    """One call with a hook start already on file, and a later second line."""
    hooks.append_tool_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1",
    })
    hooks.append_tool_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:02",
        "tool_name": TOOL, "tool_use_id": "toolu_2",
    })


# ---------------------------------------------------------------------------
# 1. The append must survive
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("payload,name", [
    (LARGE_APPEND, "larger than the line's growth"),
    (SMALL_APPEND, "smaller than the line's growth"),
])
def test_an_append_before_the_size_check_is_not_deleted(
    hooks, append_during_window, payload, name
):
    """RED before the fix: 0 of 136 bytes survived, and 0 of 10.

    The name says BEFORE the size check on purpose. The fixture fires its
    append on the merge's tail read, which is the half of the window the
    size comparison can see. An append that lands after the comparison and
    before the write is still overwritten; `hooks.py` records that limit
    and its consequence beside the guard.
    """
    _two_records(hooks)
    before = hooks.tool_calls_file.read_bytes()
    made = append_during_window(hooks.tool_calls_file, payload)

    # The duplicate carries agent_role, which the written record lacks, so the
    # merge has something to add and reaches the window.
    hooks.append_tool_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "agent_role": "biologist",
    })

    assert made["wrapper"].fired, "the window never opened; this test proved nothing"
    after = hooks.tool_calls_file.read_bytes()
    assert payload in after, f"the append was deleted ({name})"
    assert len(after) == len(before) + len(payload), name


@pytest.mark.parametrize("payload", [LARGE_APPEND, SMALL_APPEND])
def test_the_merge_declines_rather_than_writing_over_the_append(
    hooks, append_during_window, payload
):
    """Declining is this method's stated policy everywhere else."""
    _two_records(hooks)
    append_during_window(hooks.tool_calls_file, payload)

    merged = hooks._merge_into_written_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "agent_role": "biologist",
    })

    assert merged is False
    # The field is lost, which is the lesser harm the docstring names.
    assert "agent_role" not in _records(hooks)[0]


@pytest.mark.parametrize("payload", [LARGE_APPEND, SMALL_APPEND])
def test_a_declined_merge_is_counted(hooks, append_during_window, payload):
    """A declined merge loses a field, so it must show as a number.

    This replaces a test that asserted every line still parsed after the
    decline. That test passed on the UNFIXED code, both payloads: the old
    truncate cut at the write position, which removed the whole appended
    payload and left `prefix + new_line + rest`, which parses. It asserted
    a property the defect already had.

    `hooks.py` states the policy this checks: a gate that starts refusing
    real records shows as a number and not as clean data. Before this
    commit the duplicate counter covered only the line, and the FIELDS a
    declined merge drops were counted nowhere -- `agent_role` and
    `agent_id` vanish, and a record missing `agent_role` reads to
    `cli/replay.py` and `scripts/biologist_eval/retrieval_live.py` as an
    orchestrator-level call.
    """
    _two_records(hooks)
    append_during_window(hooks.tool_calls_file, payload)
    hooks.append_tool_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "agent_role": "biologist",
    })

    assert hooks.tool_record_drops["merge_declined"] == 1
    assert hooks.tool_record_drops["duplicate"] == 1


def test_a_merge_that_succeeds_is_not_counted_as_declined(hooks):
    """The control. A counter that only ever goes up is not a measurement."""
    _two_records(hooks)

    merged = hooks._merge_into_written_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "agent_role": "biologist",
    })

    assert merged is True
    assert hooks.tool_record_drops["merge_declined"] == 0


def test_the_size_guard_can_fire_and_does_not_fire_on_a_quiet_file(hooks):
    """A guard that never fires is indistinguishable from no guard.

    The tests above show it firing. This one shows it staying out of the way,
    so the two together say the guard discriminates rather than refuses.
    """
    _two_records(hooks)
    # The merge's own return, not append_tool_record's: the gate returns False
    # for every duplicate, merged or not, so it cannot tell these two apart.
    merged = hooks._merge_into_written_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "agent_role": "biologist",
    })

    assert merged is True
    assert _records(hooks)[0]["agent_role"] == "biologist"
    assert len(_records(hooks)) == 2


# ---------------------------------------------------------------------------
# 2. The merge must land on the record the span names
# ---------------------------------------------------------------------------

def test_a_merge_does_not_land_on_the_other_close_of_the_same_call(hooks):
    """Two closes of ONE call: same event, same id, same length, opposites.

    This is the case the old check could not see. ``(event, tool_use_id)`` of
    the bytes at the offset equals the span key for BOTH closes, so the check
    passed and the merge wrote into whichever one the offset happened to name.

    An earlier version of this test pointed the span at a DIFFERENT call's
    close. That reproduced nothing: the old check declines there too, because
    the ids differ. It passed under the mutation that removes the fix, which
    is the definition of a test that cannot fail for its own reason.
    """
    hooks.append_tool_record({
        "event": "tool_end", "timestamp": "2026-12-18T10:00:01",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "is_error": False,
    })
    clean = hooks.tool_calls_file.read_bytes()

    # A second close of the SAME call, same length, opposite is_error. Written
    # past the gate, which is what a second writer racing the first produces.
    error_close = clean.replace(b'"is_error": false', b'"is_error":  true')
    assert len(error_close) == len(clean), "the two closes must be the same length"
    with open(hooks.tool_calls_file, "ab") as f:
        f.write(error_close)

    # The span's digest is of the error close -- the record the gate wrote --
    # but its OFFSET is stale and points at the clean close. That is the whole
    # defect: both records answer to ("tool_end", "toolu_1"), so the old check
    # saw the key it expected at an offset that named the other record.
    hooks._tool_record_spans[("tool_end", "toolu_1")] = (
        0, len(clean), hashlib.sha256(error_close).hexdigest(),
    )

    hooks._merge_into_written_record({
        "event": "tool_end", "timestamp": "2026-12-18T10:00:01",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "is_error": True,
        "agent_role": "biologist",
    })

    records = _records(hooks)
    assert len(records) == 2
    first, second = records
    assert first["is_error"] is False and second["is_error"] is True
    assert "agent_role" not in first, (
        "the merge wrote into the clean close; the span named the error close"
    )
    assert "agent_role" not in second, (
        "nothing should have been merged: the offset was stale"
    )


def test_a_byte_that_changed_under_the_gate_stops_the_merge(hooks):
    """The digest is of the exact bytes written, not of the record's identity."""
    _two_records(hooks)
    raw = hooks.tool_calls_file.read_bytes()
    # Change one character inside the first record, keeping the length and
    # keeping it valid JSON with the same event and id.
    first, rest = raw.split(b"\n", 1)
    doctored = first.replace(b"10:00:00", b"10:00:07")
    assert len(doctored) == len(first)
    hooks.tool_calls_file.write_bytes(doctored + b"\n" + rest)

    merged = hooks.append_tool_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "agent_role": "biologist",
    })

    assert merged is False
    assert "agent_role" not in _records(hooks)[0]


# ---------------------------------------------------------------------------
# 3. Two merges into one line
# ---------------------------------------------------------------------------

def test_a_second_merge_into_the_same_line_still_works(hooks):
    """The digest must be refreshed where the span is, or the second declines.

    The existing suite merges twice into DIFFERENT lines. This is the case
    that catches a digest left describing the pre-merge bytes.
    """
    hooks.append_tool_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1",
    })
    first = hooks.append_tool_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "agent_role": "biologist",
    })
    second = hooks.append_tool_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "agent_id": "a-17",
    })

    assert first is False and second is False
    record = _records(hooks)[0]
    assert record["agent_role"] == "biologist"
    assert record["agent_id"] == "a-17"
    assert len(_records(hooks)) == 1


def test_the_records_after_a_merged_line_are_still_findable(hooks):
    """The shift arithmetic must carry the digest, not drop it."""
    _two_records(hooks)
    hooks.append_tool_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:00",
        "tool_name": TOOL, "tool_use_id": "toolu_1", "agent_role": "biologist",
    })
    # toolu_2's line moved. A merge into it must still find it.
    merged = hooks.append_tool_record({
        "event": "tool_start", "timestamp": "2026-12-18T10:00:02",
        "tool_name": TOOL, "tool_use_id": "toolu_2", "agent_role": "comp-biologist",
    })

    assert merged is False
    records = _records(hooks)
    assert len(records) == 2
    assert records[0]["agent_role"] == "biologist"
    assert records[1]["agent_role"] == "comp-biologist"
