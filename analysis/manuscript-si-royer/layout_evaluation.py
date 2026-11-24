"""Fit type to the evaluation plates' fixed marks, grids and legend boxes."""


def adjust(stem, node, label):
    x = float(node.get("x", "0").split()[0])
    y = float(node.get("y", "0").split()[0])
    if stem == "SI-08":
        # Centre the repeated seed counts vertically inside their colour tiles.
        if label.isdigit() and (72 < y < 73 or 132 < y < 134):
            node.set("y", str(y + 0.65))
    elif stem == "SI-09":
        if x == 25.92:
            # Clear the axis and expose the isolated point beside "87 bytes".
            node.set("x", "16")
        elif label in {"substring", "fetch_all"}:
            node.set("x", "7.5")
    elif stem == "SI-X1":
        if "→" in label and " " not in label:
            # Give adjacent tick labels in each two-route cluster a small gap.
            first_in_pair = label in {"chr4→14a", "14a→chr4", "24b→chr4"}
            node.set("x", str(x - 1.5 if first_in_pair else x + 1.5))
        elif label == "log gap":
            node.set("transform", "translate(21.5 99.617813) rotate(-90)")
    elif stem == "SI-X3" and label in {"16 hpf design stage", "also reported"}:
        node.set("y", str(y - 1.4 if label.startswith("16") else y - 0.6))
    elif stem == "SI-X4" and label == "CRE catalog":
        # Keep each swatch clear of the adjacent label inside panel c.
        node.set("x", str(x - 1))
