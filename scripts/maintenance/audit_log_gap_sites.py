#!/usr/bin/env python
"""Enumerate every target-vs-background log gap computed in ``src/agenticcre``.

A grep cannot do this job. The previous inventory of these sites was built by
grepping for a log call and then filtering the matching lines for the words
``target`` or ``background``, which silently dropped
``sdk/tools/pareto_tools.py``, whose operands are named ``t`` and ``b``, and
which needed a hand correction for expressions split across two lines. Both
errors moved the published count. This script parses the files instead, so the
count is a measurement and the epsilon of each site is read from the source.

What counts as a site: a subtraction whose two operands are both calls to a
logarithm (``np.log``, ``np.log2``, ``math.log``, ``torch.log``). That matches a
log gap and does not match the two other log expressions in the tree, a
log-sum-exp and a sequence entropy, neither of which is a subtraction of two
logs.

The epsilon column is the expression written inside the log, not a resolved
value. ``ratio_epsilon`` is a parameter, so one source line can yield different
quantities from different entry points, and the script says so by printing the
name rather than a number.

Run:

    python scripts/maintenance/audit_log_gap_sites.py
    python scripts/maintenance/audit_log_gap_sites.py --json

Exit status is 0 when the files parse, 2 when one does not.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

LOG_FUNCS = {
    ("np", "log"): "ln",
    ("numpy", "log"): "ln",
    ("np", "log2"): "log2",
    ("numpy", "log2"): "log2",
    ("math", "log"): "ln",
    ("math", "log2"): "log2",
    ("torch", "log"): "ln",
}

#: Directory scanned. Kept as a constant so a caller can point it elsewhere.
DEFAULT_ROOT = Path("src/agenticcre")

#: Path fragments excluded. ``_retired`` marks code kept for reference only.
EXCLUDE_FRAGMENTS = ("_retired",)


def _log_base(node: ast.AST) -> Optional[str]:
    """Return "ln" or "log2" if ``node`` is a recognised logarithm call."""
    if not isinstance(node, ast.Call):
        return None
    func = node.func
    if not isinstance(func, ast.Attribute) or not isinstance(func.value, ast.Name):
        return None
    return LOG_FUNCS.get((func.value.id, func.attr))


def _epsilon_of_argument(arg: ast.AST) -> str:
    """Describe the regulariser already applied to one log argument.

    Split out of ``_epsilon_of`` so a site whose epsilon is added by the CALLER
    — ``_log_gap_guarded(T + e, B + e)`` — is read by the same rule as one
    added inside the log call. Two rules here would be two definitions of
    "which epsilon", which is the drift this audit exists to catch.
    """
    if isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Add):
        return ast.unparse(arg.right)
    if isinstance(arg, ast.Call) and isinstance(arg.func, ast.Name) and arg.func.id == "max":
        inner = ast.unparse(arg)
        return f"clamped: {inner}"
    return "(none in this call)"


def _epsilon_of(call: ast.Call) -> str:
    """Describe the regulariser inside one log call.

    Returns the source text of the added term, ``"clamped"`` for a
    ``max(x, c)`` guard, or ``"(none in this call)"`` when the argument is a
    bare name, which means the epsilon was added before the call.
    """
    if not call.args:
        return "(no argument)"
    return _epsilon_of_argument(call.args[0])


def _unwrap(node: ast.AST) -> ast.AST:
    """Strip the wrappers that sit between a statement and the subtraction."""
    while True:
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            node = node.operand
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "float":
            if not node.args:
                return node
            node = node.args[0]
        else:
            return node


class _Collector(ast.NodeVisitor):
    def __init__(self, path: str) -> None:
        self.path = path
        self.sites: List[Dict[str, Any]] = []

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if isinstance(node.op, ast.Sub):
            left = _log_base(_unwrap(node.left))
            right = _log_base(_unwrap(node.right))
            if left is not None and right is not None and left == right:
                self.sites.append(
                    {
                        "file": self.path,
                        "line": node.lineno,
                        "log_base": left,
                        "target_epsilon": _epsilon_of(_unwrap(node.left)),
                        "background_epsilon": _epsilon_of(_unwrap(node.right)),
                        "source": ast.unparse(node),
                    }
                )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        """Count `_log_gap_guarded(T + e, B + e)` as a log-gap site.

        PR #436 moved the subtraction out of each call site and into that one
        helper, which guards a non-positive argument instead of letting np.log
        manufacture a nan. The quantity did not change, but the call sites
        stopped looking like `log(T + e) - log(B + e)` and this audit silently
        lost them: the inventory fell from 16 sites to 8 while every remaining
        site was somewhere else entirely. A log-gap site is wherever the
        quantity is COMPUTED, not wherever a subtraction is written, so the
        helper's call sites belong here. The helper reaches np.log through
        `_log_guarded`, hence "ln". Its own internal `t_log - b_log` has Name
        operands, so `visit_BinOp` does not match it and nothing is counted
        twice.
        """
        callee = node.func
        name = (
            callee.id if isinstance(callee, ast.Name)
            else getattr(callee, "attr", None)
        )
        if name == "_log_gap_guarded" and len(node.args) == 2:
            self.sites.append(
                {
                    "file": self.path,
                    "line": node.lineno,
                    "log_base": "ln",
                    "target_epsilon": _epsilon_of_argument(_unwrap(node.args[0])),
                    "background_epsilon": _epsilon_of_argument(_unwrap(node.args[1])),
                    "source": ast.unparse(node),
                }
            )
        self.generic_visit(node)


def collect_sites(root: Path = DEFAULT_ROOT) -> List[Dict[str, Any]]:
    """Return every log-gap site under ``root``, sorted by file then line."""
    sites: List[Dict[str, Any]] = []
    for path in sorted(root.rglob("*.py")):
        text = str(path)
        if any(frag in text for frag in EXCLUDE_FRAGMENTS):
            continue
        tree = ast.parse(path.read_text(), filename=text)
        collector = _Collector(text)
        collector.visit(tree)
        sites.extend(collector.sites)
    sites.sort(key=lambda s: (s["file"], s["line"]))
    return sites


def group_by_definition(sites: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    """Group sites by (log base, epsilon expression).

    The key is what distinguishes one definition from another. Two sites with
    the same key compute the same quantity for the same inputs.
    """
    groups: Dict[str, List[str]] = {}
    for site in sites:
        key = (
            f"{site['log_base']}(T + {site['target_epsilon']}) - "
            f"{site['log_base']}(B + {site['background_epsilon']})"
        )
        groups.setdefault(key, []).append(f"{site['file']}:{site['line']}")
    return groups


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(DEFAULT_ROOT), help="directory to scan")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    try:
        sites = collect_sites(root)
    except SyntaxError as exc:
        print(f"could not parse {exc.filename}: {exc}", file=sys.stderr)
        return 2

    groups = group_by_definition(sites)

    if args.json:
        print(json.dumps({"sites": sites, "groups": groups}, indent=2))
        return 0

    print(f"log-gap sites under {root}: {len(sites)}")
    print(f"distinct (log base, epsilon) combinations: {len(groups)}")
    print()
    for key in sorted(groups):
        members = groups[key]
        print(f"{key}   [{len(members)} site(s)]")
        for member in members:
            print(f"    {member}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
