"""A millimetre canvas for the Figure 2 panels of November 2026.

Each panel is drawn on one axes that covers its whole page, in millimetres measured from
the top-left corner, so a layout written here can be checked against the printed figure
with a ruler. The y axis points down. Aspect is 1, so a circle of radius r mm is round.

The composer of the figure-main-style skill sets each panel's letter and label in the
panel's top-left corner. Every panel therefore leaves the strip above ``TOP_MM`` empty.
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import agstyle

MM = 1 / 25.4
#: The strip at the top of every panel that the composer fills with the letter and label.
TOP_MM = 4.0
#: Type: the author's ruling of 2026-11-08 sets 6 pt inside every panel.
PT = agstyle.SMALL
INK = agstyle.STRUCT["text"]
#: Secondary text. Darker than STRUCT["muted"]: reviews 1 and 3 of 2026-11-08 read 6 pt Light
#: in a lighter grey as too pale at 170 mm. 9.4:1 against white.
MUTED = "#42474E"
RULE = agstyle.GREY["mid"]
#: Interval lines: darker than RULE so a 0.7 pt stroke survives print (review 3).
WHISKER = agstyle.GREY["text"]


def canvas(w_mm: float, h_mm: float):
    """Return (fig, ax) for a w x h mm page with mm data coordinates, y pointing down."""
    agstyle.apply()
    fig = plt.figure(figsize=(w_mm * MM, h_mm * MM))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w_mm)
    ax.set_ylim(h_mm, 0)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def text(ax, x, y, s, color=INK, ha="left", va="baseline", size=PT, **kw):
    """Set 6 pt text at (x, y) mm. Every string a panel prints goes through here."""
    return ax.text(x, y, s, color=color, ha=ha, va=va, fontsize=size,
                   fontfamily=agstyle.FONT_CHAIN, **kw)


def text_extent_mm(fig, artist):
    """The drawn width and height of a text artist, in mm."""
    fig.canvas.draw()
    bb = artist.get_window_extent(renderer=fig.canvas.get_renderer())
    return bb.width / fig.dpi / MM, bb.height / fig.dpi / MM
