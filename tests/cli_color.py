"""Check that a Typer CLI test ran with the terminal color it asked for.

Typer forces ANSI color when ``GITHUB_ACTIONS``, ``FORCE_COLOR`` or ``PY_COLORS`` is set
at the time ``typer.rich_utils`` is imported. Rich then writes escape sequences inside an
option name. The text ``--editable-interval`` reaches ``result.output`` as
``-\\x1b[0m\\x1b[1;36m-editable\\x1b[0m\\x1b[1;36m-interval\\x1b[0m``. A substring
assertion on the raw output passes on a workstation and fails on the CI runner.

Remove the escapes with ``click.unstyle(result.output)`` before you match text. Keep
``result.output`` in the failure message of an exit-code assertion, because the raw bytes
are the better diagnostic. ``unstyle`` does not rejoin a line that Rich wrapped at the
terminal width, so search for a short, whole token.

The ``typer_color`` fixture in ``tests/conftest.py`` runs a test with Typer color forced
on and forced off. Request it in a test that matches text in a Typer usage error. Then a
missing ``unstyle`` call fails on a workstation and not only on CI.
"""

_ESCAPE = "\x1b["


def assert_color_state(result, forced_on: bool) -> None:
    """Check that the run took the color path the ``typer_color`` fixture asked for.

    Without this check, a Typer release that stops forcing color would turn the
    forced-on case into a second copy of the forced-off case, and nothing would fail.
    """
    has_escape = _ESCAPE in result.output
    assert has_escape is forced_on, (
        f"expected escape sequences {'present' if forced_on else 'absent'}: "
        f"{result.output!r}"
    )
