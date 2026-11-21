"""Fit the original annotations to the new typeface in the Figure 1 SI plates."""

# text_N identifies a Matplotlib annotation in the pinned source SVG. Distances
# are in the source viewBox, where one unit is approximately one printed point.
OFFSETS = {
    "SI-01": {
        # Common x label below all four tick rows.
        96: (0, 3),
    },
    "SI-02": {
        # Allow the longest tissue label a small left margin.
        **{n: (2.5, 0) for n in range(8, 33)},
        # Set the two legend entries alongside the panel letter on a single line.
        83: (15, -3), 84: (20, -3), 85: (0, 4.5), 86: (0, 4.5),
    },
    "SI-03": {
        # Leave a gutter before the table’s longest forward-count range.
        **{n: (-4, 0) for n in (40, 44, 48, 52)},
        # Place the two parallel contour labels farther along their own lines.
        68: (9, -6), 69: (-9, 7),
        # Keep a visible plus sign between the two method names.
        71: (-6.5, 0), 72: (-6, 0),
    },
    "SI-04": {
        # Move the entire curated-overlap column past the measured cell labels.
        **{n: (13, 0) for n in (7, 10, 13, 16, 19)},
    },
    "SI-05": {
        # Space the three right-aligned epsilon columns on 26-unit centres.
        **{n: (-10, 0) for n in (64, 68, 72, 76)},
        **{n: (-2, 0) for n in (65, 69, 73, 77)},
        **{n: (6, 0) for n in (66, 70, 74, 78)},
        # Align in-bar counts with the bar origin.
        **{n: (-3.5, 0) for n in (41, 42, 43)},
    },
    "SI-06": {
        # Label the horizontal reference line near the sparse end of the data.
        13: (98, -1), 28: (98, -1),
    },
}


def adjust(stem, node, label, size, weight):
    """Typeset individual text nodes in the available space around their data."""
    parent = next((a for a in node.iterancestors()
                   if a.get("id", "").startswith("text_")), None)
    if parent is None:
        return size, weight
    number = int(parent.get("id").split("_")[1])
    shift = OFFSETS.get(stem, {}).get(number)
    if shift:
        if node.tag.endswith("tspan"):
            # SVG ignores transforms on tspans in some renderers.
            node.set("y", str(float(node.get("y")) + shift[1]))
        else:
            transform = node.get("transform", "")
            node.set("transform", f"translate({shift[0]} {shift[1]}) {transform}".strip())

    if stem == "SI-02" and 8 <= number <= 32:
        size = 6.5  # All 25 category labels share the same fixed-width margin.
    elif stem == "SI-03" and 40 <= number <= 55:
        size = 6.5  # Four columns above panel c.
    elif stem == "SI-05" and number in (50, 51, 52, 56, 57):
        size = 6    # Labels centred in individual signed bar segments.
    return size, weight
