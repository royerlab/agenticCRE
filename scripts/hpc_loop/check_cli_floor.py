"""Exit 0 only when the Claude CLI version is at or above the known floor.

Below 2.1.335 the CLI cannot run Opus 5. It does not fail loudly: it exits 0
after about 13 seconds reporting a total cost of $0.00, so a round that uses it
records a clean, cheap, empty run and the triage step sees nothing wrong.

    python3 check_cli_floor.py 2.1.353     # exit 0
    python3 check_cli_floor.py 2.1.63      # exit 1, prints why
"""

import sys

FLOOR = (2, 1, 335)


def parse(text):
    """Return the first three dotted integers of a version string."""
    parts = []
    for chunk in text.strip().split(".")[:3]:
        digits = ""
        for char in chunk:
            if char.isdigit():
                digits += char
            else:
                break
        if not digits:
            return None
        parts.append(int(digits))
    if len(parts) != 3:
        return None
    return tuple(parts)


def main(argv):
    if len(argv) != 2:
        print(f"usage: {argv[0]} <version>", file=sys.stderr)
        return 2
    found = parse(argv[1])
    if found is None:
        print(f"cannot parse a version from {argv[1]!r}", file=sys.stderr)
        return 2
    floor = ".".join(str(n) for n in FLOOR)
    if found < FLOOR:
        print(f"claude {argv[1]} is below the floor {floor}", file=sys.stderr)
        return 1
    print(f"claude {argv[1]} is at or above the floor {floor}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
