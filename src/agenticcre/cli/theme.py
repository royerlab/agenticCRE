"""
AgenticCRE — Rich theme & color tokens
=======================================
Palette: "Biohub violet" (periwinkle). This is the single source of
color truth for the whole CLI: import `THEME` + `C` (and use
`make_console`) wherever you build Console objects and styled
renderables.

All colors are 24-bit truecolor hex. Rich downsamples to 256 /
16 colors automatically on limited terminals. Respect NO_COLOR.
"""
from rich.console import Console
from rich.theme import Theme

# ---- raw tokens (hex) ------------------------------------------------------
C = {
    # surfaces (use as bg only in full-screen/Textual; in plain Rich these
    # mostly inform border/dim choices)
    "bg0":   "#0c0a12",   # deepest / page
    "bg1":   "#14111f",   # terminal body
    "bg2":   "#1b1730",   # panel
    "bg3":   "#241d40",   # raised
    "line":  "#342a52",   # inert border
    "line2": "#46396e",   # active/hover border

    # brand violet ramp
    "acc":   "#9d7bff",   # PRIMARY — headings, focus, spinners, banner
    "acc_d": "#6d4bd6",   # deep violet — panel borders
    "acc2":  "#c89bff",   # light violet — values, links, highlights
    "mag":   "#d77bff",   # magenta pop (sparingly)

    # text
    "txt":   "#e8e3f5",   # primary
    "dim":   "#8c83a8",   # secondary / labels
    "faint": "#5b5470",   # tertiary / disabled

    # status / risk
    "ok":    "#5bd6a0",   # success · LOW risk · target signal
    "warn":  "#f2b441",   # warning · MED risk · queued
    "bad":   "#ff6076",   # error · HIGH risk · background signal
    "info":  "#6fb6ff",   # info · running

    # DNA bases — UNCHANGED across every palette (sequence legibility)
    "A": "#ef5a60",  # red
    "T": "#57c873",  # green
    "G": "#e6a94b",  # yellow/amber
    "C": "#5b8def",  # blue
}

# ---- named Rich styles -----------------------------------------------------
THEME = Theme({
    # generic
    "agcre.accent":    f"bold {C['acc']}",
    "agcre.accent2":   C["acc2"],
    "agcre.dim":       C["dim"],
    "agcre.faint":     C["faint"],
    "agcre.txt":       C["txt"],
    "agcre.ok":        C["ok"],
    "agcre.warn":      C["warn"],
    "agcre.bad":       C["bad"],
    "agcre.info":      C["info"],

    # panel chrome
    "agcre.border":        C["line2"],
    "agcre.border.accent": C["acc_d"],
    "agcre.border.ok":     C["ok"],
    "agcre.title":         f"bold {C['acc']}",
    "agcre.label":         f"bold {C['dim']}",     # uppercase panel sub-labels

    # risk tiers (tool calls)
    "agcre.risk.high": f"bold {C['bad']}",
    "agcre.risk.med":  f"bold {C['warn']}",
    "agcre.risk.low":  f"bold {C['ok']}",

    # reasoning / chain-of-thought
    "agcre.reason":    f"italic {C['dim']}",

    # DNA bases
    "agcre.A": C["A"],
    "agcre.T": C["T"],
    "agcre.G": C["G"],
    "agcre.C": C["C"],
    # the just-mutated base: violet background, dark text
    "agcre.mut":  f"bold #0c0a12 on {C['acc']}",
    # bases not yet touched by optimization
    "agcre.base.untouched": C["faint"],

    # score bars
    "agcre.bar.target": C["ok"],
    "agcre.bar.bg":     C["bad"],
    "agcre.bar.empty":  C["faint"],
    "agcre.spark":      C["acc"],

    # footer
    "agcre.foot.live":  f"bold {C['acc']}",
    "agcre.foot.done":  f"bold {C['ok']}",
})


def make_console(no_color: bool | None = None, **kwargs) -> Console:
    """Build a themed :class:`~rich.console.Console`.

    This is the single factory every CLI surface should use so that
    color theming and ``--no-color`` / ``NO_COLOR`` handling stay
    uniform across the whole CLI.

    Args:
        no_color: When truthy, disable color output (passed through as
            ``no_color=True``). When falsy/``None``, color is left to
            Rich's own auto-detection — which already honors the
            ``NO_COLOR`` environment variable automatically.
        **kwargs: Forwarded verbatim to the :class:`Console` constructor.

    Returns:
        A :class:`Console` constructed with the shared ``THEME``.
    """
    if no_color:
        kwargs["no_color"] = True
    return Console(theme=THEME, **kwargs)


__all__ = ["C", "THEME", "make_console"]
