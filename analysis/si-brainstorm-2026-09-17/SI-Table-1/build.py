"""SI Table 1 | The AgenticCRE tool registry, re-derived from frozen source on every build.

WHAT THIS DRAWS
---------------
Every tool the six in-process MCP server factories register at one named pin, with the
one-line function each tool advertises to the agent. Nothing here is typed by hand: the
names, the per-server counts, the deprecation arrows and the risk-tier coverage are all
read out of the frozen source by :mod:`ast` on every build.

THE PIN
-------
``data/PIN.json`` names the tag and the commit, and carries git's own blob id for every
frozen file. :func:`verify_frozen` recomputes those ids, so a frozen file that drifts from
the commit it claims fails the build instead of printing a number for a tree that no longer
exists. The pin is the annotated tag ``designbench-approved-run4b``; a second, smaller
freeze of ``main`` sits beside it so the delta to the current head is derived and not
remembered.

THE ASSERT THAT MUST NOT BE LOOSENED
------------------------------------
An earlier version of this builder walked only ``<server>_server.py`` and read the ``@tool``
decorators it found there. On ``main`` that undercounts, because the synthesis factory
registers two handlers it IMPORTS from ``mcp/session_reports.py``. The old builder could
not resolve those names and raised, which was the honest outcome and is the only reason a
wrong number never reached the manuscript.

:func:`extract` keeps that failure and removes the blind spot: every name in a factory's
``tools=[...]`` list must resolve to a ``@tool``-decorated function, in the server module or
in a relatively imported sibling that is then parsed as well. A name that resolves nowhere
still raises. ``selftest_import_resolution`` proves the import branch fires, by running the
resolver over the frozen ``main`` synthesis factory and requiring it to find all five.

Regenerate:  python build.py
"""
from __future__ import annotations

import ast
import csv
import hashlib
import json
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib as mpl                                              # noqa: E402
import matplotlib.pyplot as plt                                       # noqa: E402
from matplotlib.font_manager import FontProperties                    # noqa: E402
from matplotlib.lines import Line2D                                   # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "manuscript-figs" / "harness"))
from agstyle import (apply, ax_at, tint, width_in, save_all, panel_letter,   # noqa: E402,F401
                     WONG, GREY, STRUCT, BODY, SMALL, TINY, tidy)
from agstyle import EMPH_CHAIN                                        # noqa: E402

ROOT = Path(__file__).resolve().parent
#: Where the renders land. Unset, they stay in this tree under ``_render/``, mirroring the
#: manuscript layout; the installer sets AGCRE_MS_ROOT to a manuscript checkout. Nothing
#: writes into the manuscript repo by default.
import os  # noqa: E402
_MS_ROOT = Path(os.environ.get("AGCRE_MS_ROOT",
                               Path(__file__).resolve().parents[1] / "_render"))
OUT = _MS_ROOT / "supp_figures/Fig1_agent-architecture/TableS_tool_registry/SI-Table-1"

#: Factory order in the source tree. The figure lays the blocks out largest-first instead,
#: so a reader meets the denominators in order; this list only fixes which modules exist.
SERVERS = ["prediction", "optimization", "analysis", "discovery", "synthesis", "mammalian"]

ACCENT = WONG["blue"]          # the one accent: a dispatcher that selects its oracle

#: Small counts are spelled out in the heading, and the heading reads them off the data.
NUM = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven"}


# ---------------------------------------------------------------------------
# Provenance
# ---------------------------------------------------------------------------

def git_blob(path: Path) -> str:
    """git's own object name for *path*, so a frozen file can be checked without git."""
    b = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


#: The working clone the pin was cut from. It is NOT a frozen input: the figure builds
#: without it. When it is present the pin is cross-checked against it, and the figure says
#: which of the two states it was built in.
REPO = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE")


def verify_pin_against_git(pin: dict, repo: Path = None):
    """Resolve the pin in the repository and compare, returning ``(state, detail, n)``.

    :func:`verify_frozen` proves a frozen file still hashes to the blob id ``PIN.json``
    records. It cannot prove that blob id is the one the named commit carries: if the pin
    had been written from the wrong tree, both sides would agree and the check would pass
    while saying nothing. This is the second, independent view of the same quantity. It
    resolves each ref to a commit, reads the commit date, and asks git for the blob id of
    every recorded path at that commit.

    A ref recorded as an annotated tag is immutable, so the tag must still resolve to the
    recorded commit. A ref recorded as a branch head is not: ``main`` moves, and the freeze
    is a snapshot of one of its commits. For a branch the recorded COMMIT is what has to
    carry the recorded blobs, and the branch having moved past it is reported, not failed.

    The clone is not a frozen input, so its absence is a limit rather than a failure. The
    state is printed on the figure either way, because "checked against the repository" and
    "checked against the pin file only" are different claims.
    """
    repo = REPO if repo is None else repo
    if not (repo / ".git").exists():
        return "unchecked", f"clone not on this machine ({repo})", 0

    def git(*a):
        r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None

    n = 0
    for ref in pin["refs"].values():
        commit = git("rev-parse", ref["commit"] + "^{commit}")
        if commit != ref["commit"]:
            return "unchecked", f"{ref['commit'][:7]} is not in this clone", 0
        tip = git("rev-parse", ref["ref"] + "^{commit}")
        if ref["kind"].startswith("annotated tag"):
            assert tip == ref["commit"], (
                f"the tag {ref['ref']} resolves to {tip} in {repo}, and the pin records "
                f"{ref['commit']}. A tag that has moved invalidates every number here.")
        elif tip and tip != ref["commit"]:
            # A branch is allowed to have moved past the commit the freeze was cut from,
            # and the figure names that commit rather than the branch for exactly this
            # reason. Report the movement so it is a fact in the log, not an assumption.
            print(f"note            {ref['ref']} has moved to {tip[:7]} since the freeze "
                  f"at {ref['commit'][:7]}; the figure names the commit")
        date = git("show", "-s", "--format=%cs", ref["commit"])
        assert date == ref["date"], (
            f"{ref['ref']} ({ref['commit'][:7]}) was committed {date}, and the pin prints "
            f"{ref['date']}")
        for meta in ref["files"].values():
            blob = git("rev-parse", f"{ref['commit']}:{meta['repo_path']}")
            assert blob == meta["blob"], (
                f"{meta['repo_path']} at {ref['commit'][:7]} is blob {blob}, and the pin "
                f"records {meta['blob']}. The frozen copy is of a different tree than the "
                f"commit it names.")
            n += 1
    return "verified", f"tag, commit, date and {n} blobs resolve in the clone", n


def verify_frozen(pin: dict) -> int:
    """Every frozen file must still hash to the blob id its pin records."""
    n = 0
    for ref in pin["refs"].values():
        for local, meta in ref["files"].items():
            path = ROOT / "data" / local
            assert path.exists(), f"frozen input missing: {path}"
            got = git_blob(path)
            assert got == meta["blob"], (
                f"{local} no longer matches {ref['ref']}: recorded {meta['blob'][:10]}, "
                f"found {got[:10]}. Re-freeze from the pin or move the pin; do not edit "
                f"a frozen file in place.")
            n += 1
    return n


# ---------------------------------------------------------------------------
# AST extraction
# ---------------------------------------------------------------------------

def _description(node: ast.AST, strict: bool = True):
    """The literal description handed to ``@tool``.

    It is either a string or ``enrich_description(base, tool_name, ...)``, which appends a
    risk tier at import time. The base string is what describes the tool; the appended tier
    is reported separately and is not treated as part of the description.

    A description assembled at runtime cannot be read here. Under *strict* that raises,
    because the figure would otherwise print a sentence nobody wrote. The head freeze is
    parsed with ``strict=False``: it supplies a COUNT and the import-resolution self-test,
    never a drawn row, and ``main`` does build one description from an expression.
    """
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "enrich_description":
        base = next((k.value for k in node.keywords if k.arg == "base"), None)
        if base is None:
            base = node.args[0]
        return _description(base, strict)
    if strict:
        raise AssertionError(
            "a @tool description is computed at runtime and cannot be read statically: "
            f"{ast.dump(node)[:120]}. Read it from the source, do not guess it.")
    return None


def _risk_kwarg(node: ast.AST):
    if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "enrich_description":
        for k in node.keywords:
            if k.arg == "risk_tier" and isinstance(k.value, ast.Constant):
                return k.value.value
    return None


def _model_enum(dec: ast.Call):
    """The oracle names the tool's own input schema offers under ``model``.

    ``@tool(name, description, input_schema)``. A dispatcher is a tool whose schema declares
    a ``model`` property, because that is the argument the handler reads to decide which
    oracle to call. ``None`` means the schema has no such property at all, which is how a
    non-dispatcher is told from a dispatcher. An empty list means the property exists but
    offers no enumerated choice, which the subtitle may not then describe as a choice.

    The subtitle says the four dispatchers select the oracle from a model argument. That
    sentence is a claim about the source, so it is read out of the source here instead of
    being typed, and an assert below requires all four to carry one.
    """
    if len(dec.args) < 3 or not isinstance(dec.args[2], ast.Dict):
        return None
    for key, val in zip(dec.args[2].keys, dec.args[2].values):
        if getattr(key, "value", None) != "properties" or not isinstance(val, ast.Dict):
            continue
        for pkey, pval in zip(val.keys, val.values):
            if getattr(pkey, "value", None) != "model":
                continue
            if not isinstance(pval, ast.Dict):
                return []
            for ekey, eval_ in zip(pval.keys, pval.values):
                if getattr(ekey, "value", None) == "enum" and isinstance(eval_, ast.List):
                    return [e.value for e in eval_.elts]
            return []
    return None


_DEPRECATES = re.compile(r"is deprecated;\s*use\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")


def _deprecates_to(fn: ast.AST):
    """The replacement named in the handler's own DeprecationWarning, or None."""
    for n in ast.walk(fn):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "warn"):
            continue
        if not any(getattr(a, "id", None) == "DeprecationWarning" for a in n.args):
            continue
        msg = n.args[0]
        if isinstance(msg, ast.Constant) and isinstance(msg.value, str):
            m = _DEPRECATES.search(msg.value)
            if m:
                return m.group(1)
            raise AssertionError(
                "a handler warns DeprecationWarning but its message does not name a "
                f"replacement in the expected form: {msg.value[:90]!r}")
    return None


def _tool_defs(tree: ast.AST, strict: bool = True) -> dict:
    """``{function name: record}`` for every ``@tool``-decorated function in *tree*."""
    out = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if not (isinstance(dec, ast.Call) and getattr(dec.func, "id", None) == "tool"):
                continue
            desc = _description(dec.args[1], strict)
            out[node.name] = dict(
                tool=ast.literal_eval(dec.args[0]),
                description=" ".join(desc.split()) if desc is not None else None,
                risk_kwarg=_risk_kwarg(dec.args[1]),
                line=node.lineno,
                deprecates_to=_deprecates_to(node),
                model_enum=_model_enum(dec),
            )
    return out


def _relative_imports(tree: ast.AST) -> dict:
    """``{imported name: sibling module}`` for every ``from .mod import name``."""
    out = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module:
            for alias in node.names:
                out[alias.asname or alias.name] = node.module
    return out


def _factory_tools(tree: ast.AST, server: str) -> list:
    """The function names the factory passes to ``create_sdk_mcp_server(tools=[...])``."""
    factory = next((n for n in tree.body
                    if isinstance(n, ast.FunctionDef) and n.name == f"create_{server}_server"),
                   None)
    assert factory is not None, f"{server}: no create_{server}_server factory in the source"
    call = next((n for n in ast.walk(factory)
                 if isinstance(n, ast.Call)
                 and getattr(n.func, "id", None) == "create_sdk_mcp_server"), None)
    assert call is not None, f"{server}: the factory never calls create_sdk_mcp_server"
    kw = next((k for k in call.keywords if k.arg == "tools"), None)
    assert kw is not None and isinstance(kw.value, ast.List), (
        f"{server}: create_sdk_mcp_server was not given a literal tools=[...] list; the "
        f"registry cannot be read statically and must not be guessed.")
    names = []
    for el in kw.value.elts:
        assert isinstance(el, ast.Name), (
            f"{server}: a registered tool is an expression, not a plain name: "
            f"{ast.dump(el)[:80]}")
        names.append(el.id)
    return names


def extract(root: Path, servers=tuple(SERVERS), strict: bool = True) -> list:
    """Every registered tool under *root*, resolved through relative imports.

    A registered name that resolves to no ``@tool`` function raises. That is the behaviour
    an earlier builder had for the imported session-report handlers, and it is the reason a
    wrong registry size never reached the manuscript. Resolving the import removes the blind
    spot without removing the failure.
    """
    cache = {}

    def parsed(rel):
        if rel not in cache:
            path = root / rel
            assert path.exists(), f"source module not frozen under this pin: {rel}"
            cache[rel] = ast.parse(path.read_text())
        return cache[rel]

    rows = []
    for server in servers:
        rel = f"mcp/{server}_server.py"
        tree = parsed(rel)
        local = _tool_defs(tree, strict)
        imports = _relative_imports(tree)
        registered = _factory_tools(tree, server)

        assert len(registered) == len(set(registered)), (
            f"{server}: the factory registers the same handler twice")

        for fn in registered:
            if fn in local:
                src_rel, rec = rel, local[fn]
            elif fn in imports:
                src_rel = f"mcp/{imports[fn]}.py"
                sibling = _tool_defs(parsed(src_rel), strict)
                assert fn in sibling, (
                    f"{server}: {fn} is imported from {src_rel} but is not decorated with "
                    f"@tool there")
                rec = sibling[fn]
            else:
                raise AssertionError(
                    f"{server}: registered handler {fn!r} is neither defined in {rel} nor "
                    f"imported into it, so this build cannot count it. This is the blind "
                    f"spot that made an earlier registry size wrong. Resolve the name; do "
                    f"not drop it and do not loosen this check.")
            rows.append(dict(server=server, tool=rec["tool"], function=fn,
                             defined_in=f"src/agenticcre/{src_rel}", line=rec["line"],
                             description=rec["description"], risk_kwarg=rec["risk_kwarg"],
                             deprecates_to=rec["deprecates_to"],
                             model_enum=rec["model_enum"]))

        unregistered = set(local) - set(registered)
        assert not unregistered, (
            f"{server}: {sorted(unregistered)} carry @tool but the factory never registers "
            f"them, so the agent cannot call them. Decorator and factory must agree.")

    tools = [r["tool"] for r in rows]
    assert len(tools) == len(set(tools)), "two servers register the same tool name"
    return rows


def selftest_import_resolution(pin: dict) -> int:
    """Prove the import branch of :func:`extract` fires.

    A guard that has never matched is not a guard. The frozen ``main`` synthesis factory
    registers three handlers of its own plus two imported from ``mcp/session_reports.py``,
    so resolving it must return five and must name both imported tools.
    """
    root = ROOT / "data" / pin["refs"]["head"]["root"]
    rows = extract(root, servers=("synthesis",), strict=False)
    names = {r["tool"] for r in rows}
    assert len(rows) == 5, f"main synthesis should register 5 tools, resolver found {len(rows)}"
    assert {"write_session_report", "read_session_report"} <= names, (
        "the resolver did not follow the import into mcp/session_reports.py")
    imported = [r for r in rows if r["defined_in"].endswith("session_reports.py")]
    assert len(imported) == 2, "both session-report handlers must resolve to their own module"
    return len(rows)


def risk_tiers(root: Path) -> dict:
    """``TOOL_RISK_CLASSIFICATION`` as frozen, the map ``enrich_description`` looks tools up in."""
    tree = ast.parse((root / "sdk" / "prompts.py").read_text())
    for node in tree.body:
        target = None
        if isinstance(node, ast.AnnAssign):
            target = node.target
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        if getattr(target, "id", None) == "TOOL_RISK_CLASSIFICATION":
            return ast.literal_eval(node.value)
    raise AssertionError("TOOL_RISK_CLASSIFICATION is not in the frozen sdk/prompts.py")


# ---------------------------------------------------------------------------
# Text measurement.  Nothing is truncated to a character budget; every string is
# measured in the face it will print in and cut to the field it has to sit in.
# ---------------------------------------------------------------------------

_MEASURE = None


@lru_cache(maxsize=None)
def text_w(s: str, size: float, family: tuple = None) -> float:
    """Advance width of *s* in inches, set at *size* points in the house face.

    This is the font's own advance, so a string that ends in a space measures wider than
    one that does not. Laying a coloured word into the middle of a grey sentence depends on
    that: cutting the run at a space and measuring the glyph outlines instead would drop the
    space and butt the two runs together.
    """
    global _MEASURE
    if not s:
        return 0.0
    if _MEASURE is None:
        _MEASURE = plt.figure(figsize=(1, 1), dpi=100)
    fp = FontProperties(family=list(family or mpl.rcParams["font.family"]), size=size)
    w, _, _ = _MEASURE.canvas.get_renderer().get_text_width_height_descent(s, fp, False)
    return w / _MEASURE.dpi


def fit(s: str, w: float, size: float) -> str:
    """*s*, cut at a word boundary with an ellipsis until it fits *w* inches."""
    if text_w(s, size) <= w:
        return s
    words = s.split()
    while len(words) > 1:
        words.pop()
        cand = " ".join(words).rstrip(",;:") + "…"
        if text_w(cand, size) <= w:
            return cand
    raise AssertionError(f"{s[:40]!r} cannot be cut to {w:.2f} in at {size} pt")


def wrap(s: str, w: float, size: float, w2: float = None) -> list:
    """*s* broken into lines; the first fits *w* inches and the rest fit *w2*.

    A function that runs to a second line sets that line indented, so the indent is a cue a
    reader gets for free and the figure does not have to buy the same cue in vertical gap.
    The second line is therefore narrower, and the wrap has to know that before it breaks:
    wrapping to one width and then indenting pushes the last word off the field.
    """
    if w2 is None:
        w2 = w
    lines, cur, lim = [], "", w
    for word in s.split():
        cand = f"{cur} {word}".strip()
        if cur and text_w(cand, size) > lim:
            lines.append(cur)
            cur, lim = word, w2
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def display_name(prefix: str, rows: list) -> str:
    """The spelling the SOURCE uses for an oracle whose tools share *prefix*.

    A tool name is an identifier and is lower case, so reading the oracle's name off the
    prefix gives "grelu" where the project writes "gReLU". The descriptions are prose and
    carry the cased spelling, so it is read from there rather than typed into a lookup table
    this file would then have to keep in step with the source.
    """
    pat = re.compile(rf"\b{re.escape(prefix)}\b", re.I)
    hits = [m.group(0) for r in rows for m in [pat.search(r["description"] or "")] if m]
    assert hits, f"no tool description names {prefix!r}, so its spelling cannot be read"
    cased = [h for h in hits if h != prefix]
    return cased[0] if cased else hits[0]


#: What makes a sentence the one that identifies a dispatcher: it names the oracle, or it
#: names the dispatch itself.
DISPATCH_RE = re.compile(r"\boracle\b|\bdispatch", re.I)


def phrase_of(row: dict) -> str:
    """The function this tool advertises, before it is cut to its field.

    A deprecated alias advertises the description of the tool it forwards to, which would
    make it read as a second implementation of that tool. Its function now IS the
    forwarding, so that is what the row says.

    A dispatcher takes the first sentence of its own description that names the oracle or
    the dispatch, which for three of the four is the first sentence. ``optimize_sequence``
    opens with "Optimize a DNA sequence for cell-type specificity", which is a shorter copy
    of what three ISM optimizers in the same block say; drawn that way the one row a reader
    is meant to read as the dispatcher is the row that looks most like the others.

    Everything else takes its own first sentence. Parentheticals are removed first, so a
    cut never lands inside one.
    """
    if row["deprecates_to"]:
        return f"deprecated alias → {row['deprecates_to']}"
    text = re.sub(r"\s*\([^()]*\)", "", row["description"])
    text = " ".join(text.split())
    sentences = [s.rstrip(". ") for s in re.split(r"(?<=[A-Za-z0-9\"'])\.\s+", text)]
    if row.get("model_enum") is not None:
        for s in sentences:
            if DISPATCH_RE.search(s):
                return s
    return sentences[0]


def cut_to_box(s: str, w: float, size: float, max_lines: int, w2: float = None) -> list:
    """*s* as at most *max_lines* lines, the first *w* wide, the rest *w2*, last ellipsised."""
    if w2 is None:
        w2 = w
    lines = wrap(s, w, size, w2)
    if len(lines) <= max_lines:
        return lines
    head = lines[:max_lines - 1]
    return head + [fit(" ".join(lines[max_lines - 1:]), w2 if head else w, size)]


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

pin = json.loads((ROOT / "data" / "PIN.json").read_text())
n_frozen = verify_frozen(pin)
GIT_STATE, GIT_DETAIL, n_git = verify_pin_against_git(pin)
# A fallback that has never fired is a fallback nobody has read. Prove the missing-clone
# branch returns "unchecked", so a build on a machine without the repository prints the
# weaker claim instead of silently printing the stronger one.
assert verify_pin_against_git(pin, ROOT / "no-such-clone")[0] == "unchecked", (
    "the missing-clone branch of the provenance check cannot fire")

PIN, HEAD = pin["refs"]["pin"], pin["refs"]["head"]
rows = extract(ROOT / "data" / PIN["root"])
n_head = len(extract(ROOT / "data" / HEAD["root"], strict=False))
n_selftest = selftest_import_resolution(pin)
TIERS = risk_tiers(ROOT / "data" / PIN["root"])

assert all(r["description"] for r in rows), (
    "a drawn row has no readable description; the pinned source must state every "
    "description as a literal")

# -- reconcile the two independent views of the registry size --------------------------
assert len(rows) == PIN["expected_tools"], (
    f"the pin records {PIN['expected_tools']} tools and the source parses to {len(rows)}")
assert len({r["server"] for r in rows}) == PIN["expected_servers"] == len(SERVERS)
assert sum(sum(r["server"] == s for r in rows) for s in SERVERS) == len(rows)
assert n_head == HEAD["expected_tools"], (
    f"the pin records {HEAD['expected_tools']} tools on {HEAD['ref']}, parsed {n_head}")
assert n_head > len(rows), "the head freeze must still be ahead of the pin"

# -- the deprecation arrows must land on tools that exist ------------------------------
by_name = {r["tool"]: r for r in rows}
aliases = [r for r in rows if r["deprecates_to"]]
dispatchers = sorted({r["deprecates_to"] for r in aliases})
for a in aliases:
    assert a["deprecates_to"] in by_name, (
        f"{a['tool']} forwards to {a['deprecates_to']}, which is not a registered tool")
    assert not by_name[a["deprecates_to"]]["deprecates_to"], (
        f"{a['tool']} forwards to {a['deprecates_to']}, which is itself deprecated")
assert len(aliases) == len(dispatchers) == 4, (
    f"expected four deprecated aliases onto four dispatchers, found {len(aliases)} onto "
    f"{len(dispatchers)}")
# gReLU and the mammalian models also have their own entry points and are NOT deprecated,
# so the heading may not say "oracle-specific tools are deprecated". It names the one
# oracle whose entry points were retired, and that name is read off the aliases.
alias_oracle = {a["tool"].split("_")[0] for a in aliases}
assert len(alias_oracle) == 1, (
    f"the deprecated aliases no longer come from one oracle ({sorted(alias_oracle)}); the "
    f"heading claims they do")
ALIAS_ORACLE = display_name(alias_oracle.pop(), rows)

# The second subtitle line says the other oracles' own entry points are NOT deprecated, so
# the two prefixes it names must still be present among the tools that carry no
# DeprecationWarning. Read off the rows; if gReLU or the mammalian models are ever retired
# the same way Decima's were, this fires instead of the line going quietly stale.
LIVE_PREFIXES = sorted({r["tool"].split("_")[0] for r in rows if not r["deprecates_to"]}
                       & {"grelu", "mammalian"})
assert LIVE_PREFIXES == ["grelu", "mammalian"], (
    f"the subtitle names grelu and mammalian as oracles whose own entry points survive, "
    f"and the registry now carries live tools for {LIVE_PREFIXES}")
LIVE_ORACLES = [display_name(p, rows) for p in LIVE_PREFIXES]

# -- the dispatchers must actually take the argument the subtitle says they take ----------
# "select the oracle from a model argument" is a claim about the source. Each dispatcher's
# own input schema has to declare a `model` property, and the oracle names it offers are
# read from that property's enum rather than typed.
ORACLE_CHOICES = set()
for d in dispatchers:
    enum = by_name[d]["model_enum"]
    assert enum, (
        f"{d} is drawn as a dispatcher, but its input schema declares no enumerated model "
        f"property ({enum!r}). The subtitle's claim that the four dispatchers select the "
        f"oracle from a model argument is then untrue; fix the claim or the schema.")
    ORACLE_CHOICES |= set(enum)
assert len({tuple(by_name[d]["model_enum"]) for d in dispatchers}) == 1, (
    "the four dispatchers no longer offer the same set of oracles, so one sentence cannot "
    "describe all four")
assert all(by_name[r["tool"]]["model_enum"] is None for r in aliases), (
    "a deprecated alias now takes a model argument of its own, so it is no longer a plain "
    "forwarder and the figure's two categories have stopped being disjoint")
MODEL_ARG = "model"

# -- guards that fired on the LaTeX table this figure replaces -------------------------
# The LaTeX table in sections/supplementary.tex that this figure replaced listed
# coda_predict, coda_list_celltypes and coda_optimize, and two rows marked [placeholder]
# (gone from manuscript main by bf4f163). CODA/Malinois was replaced by the
# gReLU mpra-gosai models and the placeholders were deleted in Apr 2026. Both guards
# below MATCH that table and must not match this one.
STALE = re.compile(r"\bcoda_(predict|optimize|list_celltypes)\b")
PLACEHOLDER = re.compile(r"\[placeholder\]|not yet implemented", re.I)
assert STALE.search("coda_predict & Predict activity in K562"), "the stale-tool guard is dead"
assert PLACEHOLDER.search("[placeholder] Motif scanning"), "the placeholder guard is dead"
for r in rows:
    assert not STALE.search(r["tool"]), f"{r['tool']} is a removed CODA/Malinois entry point"
    assert not PLACEHOLDER.search(r["description"]), f"{r['tool']} is still a placeholder"

# -- a quoted count must name what it counts -------------------------------------------
# Zebrahub is 304 cell-type heads over 10 timepoints to 10 dpf; DanioCell is 10 stage bins
# to 120 hpf = 5 dpf. Both are "10 timepoints", so a bare count is ambiguous.
BARE_TIMEPOINTS = re.compile(r"\b\d+\s+(timepoints|stages|stage bins)\b", re.I)
ATLAS = re.compile(r"zebrahub|daniocell|census|cellxgene", re.I)
assert BARE_TIMEPOINTS.search("covers 10 timepoints"), "the timepoint guard is dead"
for r in rows:
    for sentence in re.split(r"(?<=\.)\s+", r["description"]):
        if BARE_TIMEPOINTS.search(sentence):
            assert ATLAS.search(sentence), (
                f"{r['tool']} quotes a timepoint count without naming the atlas, and "
                f"Zebrahub and DanioCell both have ten: {sentence!r}")
    if "304" in r["description"]:
        assert "zebrafish" in r["description"].lower(), (
            f"{r['tool']} quotes 304 without saying 304 of what")

# -- risk-tier coverage, reported rather than drawn ------------------------------------
explicit = [r for r in rows if r["risk_kwarg"] or r["tool"] in TIERS]
assert len(explicit) < len(rows), (
    "every tool now has an explicit risk tier, so the figure should show the tier instead "
    "of reporting its coverage")

counts = {s: sum(r["server"] == s for r in rows) for s in SERVERS}
#: Blocks run largest first, so a reader meets the six denominators in order.
blocks = sorted(SERVERS, key=lambda s: (-counts[s], SERVERS.index(s)))

# ---------------------------------------------------------------------------
# Geometry.  Absolute inches from the top-left; the height is a sum of these parts.
# ---------------------------------------------------------------------------

info = apply()
W = width_in("full")                      # 170 mm, Nature Methods two-column

MARGIN = 0.20
GUTTER = 0.20
COL_W = (W - 2 * MARGIN - GUTTER) / 2
# The name field is measured, not guessed: a tool name is an identifier and may not be cut.
# It is measured in the cut it PRINTS in. The name now carries the heavier chain rather than
# a darker tone, because tone was being asked to say "this is the name" when the column edge
# already says it, and spending tone there is what left the function text pale.
NAME_FAM = tuple(EMPH_CHAIN)
NAME_W = max(text_w(r["tool"], SMALL, NAME_FAM) for r in rows) + 0.02
assert NAME_W <= 1.20, f"a tool name now needs {NAME_W:.2f} in and crowds its function"
#: NAME_W already carries 0.02 in past the longest name, so even that name clears its
#: function by 0.075 in, three word spaces at 6 pt. Widening this gap further costs the
#: function field directly: at +0.015 in, four more rows ran past their second line and
#: picked up an ellipsis, which is a worse trade than a point of air.
PHRASE_X = NAME_W + 0.055
PHRASE_W = COL_W - PHRASE_X

#: A function may run to two lines. At one line the field holds about 45 characters, which
#: cut four of the five optimizers down to the same words; the panel then showed four rows
#: that a reader could not tell apart. ``UNIQUE`` below is the check that keeps that fixed.
PHRASE_LINES = 2

#: The second line of a function is indented under the first. A reader then sees that the
#: line belongs to the entry above it without having to measure the gap, which is what the
#: first version asked them to do: the step between two tools and the step inside one
#: differed by a tenth, and a block of two-line entries read as a paragraph.
CONT_INDENT = 0.070
CONT_W = PHRASE_W - CONT_INDENT

#: ``ROW_H`` is the step from one tool to the next and ``CONT_H`` the step inside a tool
#: whose function runs on. The two now differ by two fifths rather than by a tenth. The
#: height that bought comes from the two author-facing notes and from the provenance
#: sentence, which moved to the foot.
ROW_H = 0.110                             # 7.9 pt from one tool to the next
CONT_H = 0.081                            # 5.8 pt inside a two-line function
#: A server name is a group header and sets at 8 pt, which is the only size above 6 pt the
#: author's rulings allow. It took the figure's top-level structure when the title line
#: left, so it needs the step: at 6 pt the six group names and the 62 tool names all set at
#: one size and the blocks stopped reading as blocks.
HDR_H = 0.150
BLOCK_GAP = 0.110
RULE_DY = 0.048
#: Clear air under a block's rule. Without it the rule sat 3.9 pt above the first baseline
#: and skimmed the ascenders of the first tool name in every block.
GAP_RULE_ROW = 0.026

# The defect this geometry exists to fix: at ROW_H 0.096 and CONT_H 0.086 the step between
# two tools and the step inside one differed by a tenth, and a run of two-line entries read
# as a paragraph. The step between tools must stay at least a third larger than the step
# inside one, and the inner step may not fall below 0.080 in, which is 5.8 pt of leading on
# 6 pt type and already close to where a descender meets the ascender under it.
assert ROW_H >= 1.33 * CONT_H, (
    f"the step between two tools ({ROW_H:.3f} in) is less than a third larger than the step "
    f"inside one ({CONT_H:.3f} in); a block of two-line entries will read as a paragraph")
assert CONT_H >= 0.080, f"{CONT_H:.3f} in is too tight for 6 pt type to set two lines"
assert CONT_INDENT > 0, "the continuation indent is the cue that costs no height; keep it"

#: Restyled 2026-11-08 to the author's hand-tightened Figure 1. The figure carried a title
#: line, two subtitle sentences, a pin line and two foot notes. The author's ruling sends
#: every sentence out of the figure and into the legend, so none of them is drawn now.
#: Each one is still derived here, asserted here, and printed at the end for the legend
#: writer, so the strings the caption quotes stay tied to the source rather than retyped.
#:
#: What is left above the registry is the one-word key for the accent. The accent is a
#: data encoding and stays; a reader who meets four blue names with nothing to read them
#: against is left guessing, and one word is the cheapest honest key.
Y_TOP = 0.120                             # top edge to the top of the first group header
Y_BOTTOM = 0.120

LINES = {r["tool"]: cut_to_box(phrase_of(r), PHRASE_W, SMALL, PHRASE_LINES, CONT_W)
         for r in rows}
ordered = {s: sorted((r for r in rows if r["server"] == s), key=lambda r: r["line"])
           for s in SERVERS}


def row_h(tool) -> float:
    return ROW_H + (len(LINES[tool]) - 1) * CONT_H


def block_h(server) -> float:
    return HDR_H + GAP_RULE_ROW + sum(row_h(r["tool"]) for r in ordered[server])


def column_h(block_list) -> float:
    return sum(block_h(s) for s in block_list) + BLOCK_GAP * max(0, len(block_list) - 1)


#: How the six blocks fall into two columns: the assignment that leaves the two columns
#: closest in height, which is also the shortest figure. A block is never broken across a
#: column, and each column keeps the largest-first order, so a column still reads from its
#: biggest server down. Cutting the run in half instead left 20 mm of white in one column,
#: because analysis and discovery alone are more than half the registry.
def _partition():
    best = None
    for mask in range(1, 2 ** len(blocks) - 1):
        left = [s for i, s in enumerate(blocks) if mask >> i & 1]
        right = [s for i, s in enumerate(blocks) if not mask >> i & 1]
        key = (round(max(column_h(left), column_h(right)), 6), -len(left))
        if best is None or key < best[0]:
            best = (key, [left, right])
    return best[1]


COLUMNS = _partition()
assert sum(counts[s] for c in COLUMNS for s in c) == len(rows)
assert {s for c in COLUMNS for s in c} == set(SERVERS), "a server block was lost or doubled"
BODY_H = max(column_h(c) for c in COLUMNS)
assert min(column_h(c) for c in COLUMNS) > 0.80 * BODY_H, (
    "the two columns differ by more than a fifth; one is paying rent on empty paper")

#: The pin gets a line of its own, set as labelled fields rather than as prose. It is the
#: evidence the whole table rests on, so it is read as a label and not as a sentence, and
#: the tag and the commit carry the heavier cut. The sentence that used to follow it here
#: described how the build works; that is a method note and now sits at the foot with the
#: other method notes.
#: The last field says which of the two provenance states this build is in. "checked
#: against the pin file only" and "checked against the repository" are different claims,
#: and a figure that prints the stronger one when it did the weaker one is lying quietly.
PROV_CHECK = {
    "verified": f"tag, commit and {n_git} blobs verified in the repository",
    "unchecked": "repository absent at build: blob ids checked against data/PIN.json only",
}[GIT_STATE]
PIN_LINE = (f"Pinned to {PIN['ref']}, commit {PIN['commit'][:7]}, {PIN['date']}; "
            f"{PROV_CHECK}.")

#: The title and the two subtitle sentences are no longer drawn. They are built here so the
#: legend quotes a string this script derived and asserted, not one a writer retyped.
TITLE_LINE = (f"{NUM[len(SERVERS)]} in-process MCP server factories register {len(rows)} "
              f"uniquely named tools.")

#: AUTHOR CHECK names the decisions the author has to make. It was printed on the draft
#: figure; the author's 2026-11-08 ruling takes every flag out of the figure, so it is
#: carried to the legend and to the summary instead. Set this False once 1 and 2 in
#: caption.md are settled and the flag can be dropped from the legend as well.
DRAFT_NOTES = True

NOTES = [
    # Re-read against manuscript main at bf4f163 on 2026-11-08. The earlier text named
    # results.tex l.26 (60 tools) and a thirty-nine-tool LaTeX table at supplementary.tex
    # l.21; both had gone or been commented out by then, so it described a draft that no
    # longer existed. A flag that quotes the manuscript names the commit it was read at.
    ("AUTHOR CHECK",
     f"Read against manuscript bf4f163: the live tool counts are methods.tex l.26, 64 on "
     f"main, and the Supplementary Table caption (supplementary.tex l.199), {len(rows)} at "
     # The head ref is named by COMMIT, not by branch. main has moved on since the freeze,
     # so "main gives 64" would send a reader to a tree that is not the one counted here.
     f"this tag. Pin to choose: this tag gives {len(rows)}, commit "
     f"{HEAD['commit'][:7]} on {HEAD['ref']} gives {n_head}."),
    ("METHOD",
     f"Every name, count and arrow is re-derived from frozen source by AST on each build, "
     f"and each frozen file is checked against its git blob id. A row carries one sentence "
     f"of the tool's own description, cut to its field; data/tool_registry.csv "
     f"holds the full text and each tool's risk tier, not drawn because only "
     f"{len(explicit)} of {len(rows)} set one. No server was launched and no tool was "
     f"called."),
]

if not DRAFT_NOTES:
    NOTES = [n for n in NOTES if n[0] == "METHOD"]
assert NOTES, "the legend must carry at least the limitation note"

#: The two subtitle sentences, as the legend has to quote them. The first ran on the figure
#: with its four tool names in the accent; in prose the names are the same strings.
SUB_LINES = [
    (f"{NUM[len(dispatchers)]} dispatchers read a {MODEL_ARG} argument and call the oracle "
     f"it names: {', '.join(dispatchers)}."),
    (f"{NUM[len(aliases)]} {ALIAS_ORACLE}-specific tools are deprecated aliases of those "
     f"{NUM[len(dispatchers)].lower()}; the {' and '.join(LIVE_ORACLES)} entry points are "
     f"not deprecated."),
]

#: Every string the figure no longer draws, in the order it used to print in. ``build.py``
#: writes this to ``legend_strings.txt`` so the legend quotes what the build derived.
MOVED_TO_LEGEND = ([("title", TITLE_LINE)]
                   + [("subtitle", s) for s in SUB_LINES]
                   + [("pin", PIN_LINE)]
                   + [(label, body) for label, body in NOTES])

H = Y_TOP + BODY_H + Y_BOTTOM
# royer_style.sty sets letter paper with 25 mm margins, so the text block is 229 mm tall.
# The figure prints at its built size, and a caption with its skip takes about 30 mm, so
# anything over 199 mm cannot sit on a page with its own caption. The old ceiling was 209
# mm against a four-line caption; the caption now carries the sentences the figure used to
# print, so it is longer and the figure has to leave it more room. The figure cleared the
# old ceiling by 12 mm and clears this one by 36.
assert H * 25.4 <= 199, (
    f"the figure is {H * 25.4:.0f} mm tall and leaves no room for a caption on the page "
    f"(registry {BODY_H * 25.4:.0f} mm of it)")

fig = plt.figure(figsize=(W, H))


def put(x, y, s, size=SMALL, color=STRUCT["text"], bold=False):
    """Place *s* with its baseline at *y* inches below the top edge.

    Avenir Light has no bold cut, so emphasis comes from the house's heavier chain rather
    than from a weight matplotlib would silently fail to find.
    """
    kw = {"fontfamily": EMPH_CHAIN} if bold else {}
    return fig.text(x / W, 1 - y / H, s, fontsize=size, color=color, ha="left",
                    va="baseline", **kw)


def put_runs(x, y, runs, size=SMALL):
    """Place coloured runs of one line, and return the x the line ends at.

    Two cases, because measuring a prefix needs one face.

    All runs in the same cut: the prefix is measured as ONE string. matplotlib sets a string
    from its bounding box, so measuring the pieces apart and adding them opens a gap at
    every join and the line comes out "predict_activity ,".

    Runs in different cuts: there is no single string to measure, so the advances are summed
    run by run. The only line that mixes cuts is the pin, whose fields are set apart by wide
    spaces, so a join that closes a thousandth of an inch early does not show.
    """
    if len({b for _, _, b in runs}) == 1:
        fam = NAME_FAM if runs[0][2] else None
        full = "".join(s for s, _, _ in runs)
        at = 0
        for s, color, bold in runs:
            put(x + text_w(full[:at], size, fam), y, s, size=size, color=color, bold=bold)
            at += len(s)
        return x + text_w(full, size, fam)
    off = 0.0
    for s, color, bold in runs:
        put(x + off, y, s, size=size, color=color, bold=bold)
        off += text_w(s, size, NAME_FAM if bold else None)
    return x + off


def rule(x0, x1, y, color=GREY["rule"], lw=0.4):
    fig.add_artist(Line2D([x0 / W, x1 / W], [1 - y / H] * 2, transform=fig.transFigure,
                          color=color, lw=lw, solid_capstyle="butt"))


# -- the registry ------------------------------------------------------------
# The key is the one word that says what the accent marks, and it is drawn below, on the
# first group header's baseline at the right edge. On a line of its own above the table it
# read as the title line the author's ruling had just taken out.
KEY = "dispatcher"
body_top = Y_TOP
placed = []
for ci, block_list in enumerate(COLUMNS):
    x0 = MARGIN + ci * (COL_W + GUTTER)
    yy = body_top
    for bi, server in enumerate(block_list):
        if bi:
            yy += BLOCK_GAP
        yy += HDR_H
        put(x0, yy, server, size=BODY, bold=True)
        put(x0 + text_w(server, BODY, NAME_FAM) + 0.055, yy,
            f"{counts[server]} tools", color=STRUCT["muted"])
        rule(x0, x0 + COL_W, yy + RULE_DY)
        yy += GAP_RULE_ROW
        for r in ordered[server]:
            # Both fields print at full strength. Tone used to say "this is the name", which
            # the column edge already says, and the function text paid for it by printing
            # four levels paler than the name beside it at the same 6 pt. The name keeps the
            # heavier cut, which is the one cue the position does not already give.
            #
            # The accent is on the NAME only, as of 2026-11-08. It used to run across the
            # whole row. #0072B2 carries 5.19:1 against white, which clears the 4.5:1 floor,
            # but a whole sentence of it at 6 pt in the light cut was the palest ink in the
            # figure and the round-1 referee read it as the weakest element. The name is set
            # in the heavier cut, so the same hue lays down more ink there, and the name is
            # what the key labels: this TOOL is a dispatcher. The row's own words still say
            # so too, which the gate below enforces.
            ink = ACCENT if r["tool"] in dispatchers else STRUCT["text"]
            for k, line in enumerate(LINES[r["tool"]]):
                yy += ROW_H if k == 0 else CONT_H
                if k == 0:
                    put(x0, yy, r["tool"], color=ink, bold=True)
                put(x0 + PHRASE_X + (CONT_INDENT if k else 0.0), yy, line,
                    color=STRUCT["text"])
            placed.append((r["tool"], " ".join(LINES[r["tool"]])))
    assert yy <= body_top + BODY_H + 1e-9, f"column {ci} overruns the body block"

# -- key ---------------------------------------------------------------------
# Set on the first group header's baseline, at the right edge of the right column, so it
# costs no height and reads as a key on the table rather than as a heading over it.
# The key is set in the same cut as the names it labels, so it looks like the thing it
# keys and lays down the same weight of ink.
_key_x = W - MARGIN - text_w(KEY, SMALL, NAME_FAM)
put(_key_x, body_top + HDR_H, KEY, color=ACCENT, bold=True)
_hdr = COLUMNS[-1][0]
_hdr_end = (MARGIN + (len(COLUMNS) - 1) * (COL_W + GUTTER)
            + text_w(_hdr, BODY, NAME_FAM) + 0.055
            + text_w(f"{counts[_hdr]} tools", SMALL))
assert _key_x > _hdr_end + 0.08, (
    f"the key starts at {_key_x:.2f} in and the {_hdr} header runs to {_hdr_end:.2f} in; "
    f"they would read as one line")

# The foot carried an AUTHOR CHECK note and a METHOD note until 2026-11-08. Both are
# sentences, and the author's ruling sends a sentence to the legend. They are still built
# above and written to legend_strings.txt.
assert abs((body_top + BODY_H + Y_BOTTOM) - H) < 1e-6, (
    f"height sum {H:.4f} does not match drawn {body_top + BODY_H + Y_BOTTOM:.4f}")

# ---------------------------------------------------------------------------
# Gates on what was actually drawn
# ---------------------------------------------------------------------------

assert len(placed) == len(rows), "a registered tool was not drawn"
for tool, txt in placed:
    assert len(txt.rstrip("…")) >= 24, f"{tool} was cut to {txt!r}, which says nothing"

# A blue row is blue because it dispatches, so the text beside the blue name has to say so.
# Without this the four accented rows looked like four ordinary tools that happened to be
# coloured, and the subtitle was the only place the accent was defined.
_drawn_text = dict(placed)
for d in dispatchers:
    assert DISPATCH_RE.search(_drawn_text[d]), (
        f"{d} is drawn in the dispatcher accent but its row text, {_drawn_text[d]!r}, "
        f"names neither the oracle nor the dispatch, so the colour is unexplained where it "
        f"is used")
for r in rows:
    assert text_w(r["tool"], SMALL, NAME_FAM) <= NAME_W + 1e-9, (
        f"{r['tool']} overflows its field")
    for k, line in enumerate(LINES[r["tool"]]):
        lim = CONT_W if k else PHRASE_W
        assert text_w(line, SMALL) <= lim + 1e-9, (
            f"{r['tool']}: line {k + 1} {line!r} overflows its {lim:.2f} in field")

# Two rows that read the same are two rows a reader cannot tell apart. At one line per row
# the four ISM optimizers all cut down to "Optimize a DNA sequence for cell-type...".
drawn = {}
for tool, txt in placed:
    assert txt not in drawn, (
        f"{tool} and {drawn[txt]} are drawn with the same function text {txt!r}; the field "
        f"is too narrow to tell them apart")
    drawn[txt] = tool

sizes = {t.get_fontsize() for t in fig.texts}
assert min(sizes) >= SMALL, f"type below the {SMALL} pt floor: {sorted(sizes)}"
#: The author's 2026-11-08 ruling: 8 pt for a header, 6 pt for everything else, no 7 pt and
#: no 9 pt. A drawn size outside that pair is the ruling broken, so it fails the build
#: rather than reaching the author's eye.
assert sizes <= {float(SMALL), float(BODY)}, (
    f"the author's type rule allows {SMALL} pt and {BODY} pt only; drawn {sorted(sizes)}")
assert {t.get_fontsize() for t in fig.texts if t.get_fontsize() == BODY}, (
    "no 8 pt text was drawn, so the group headers lost the step the ruling gives them")

#: No sentence in the figure. The author's ruling moves every sentence, footnote, method
#: line and flag to the legend, and the two tests that catch a relapse are a flag word and
#: a drawn string long enough to be prose. A tool's own function text is the data this
#: table draws and is exempt; everything else drawn here has to be a name, a count or the
#: one-word key.
FLAG = re.compile(r"TO VERIFY|AUTHOR CHECK|UNVERIFIED|PRELIMINARY|NOT COMPARABLE|"
                  r"SCAFFOLD NOT VERIFIED|synthetic|placeholder|METHOD", re.I)
DATA_STRINGS = {r["tool"] for r in rows} | {ln for v in LINES.values() for ln in v}
_chrome = sorted({t.get_text() for t in fig.texts} - DATA_STRINGS)
assert _chrome, "the chrome guard found nothing to check, so it is not guarding"
for s in _chrome:
    assert not FLAG.search(s), f"a status flag is still drawn in the figure: {s!r}"
    assert len(s.split()) <= 3, (
        f"the figure draws a sentence: {s!r}. Group headers, counts and the key are all "
        f"three words or fewer; a sentence belongs in the legend.")
assert FLAG.search("AUTHOR CHECK"), "the flag guard is dead"
assert len(KEY.split()) == 1, "the key is the one word that defines the accent, not a phrase"

#: The accent marks four tools and defines itself once. Anything else drawn in it is the
#: hue saying a second thing, which is the one rule a reader cannot recover from.
assert {t.get_text() for t in fig.texts if t.get_color() == ACCENT} == set(dispatchers) | {KEY}, (
    "the accent is drawn on something other than the four dispatcher names and the key")

palette = {ACCENT, STRUCT["text"], STRUCT["muted"], STRUCT["edge"], GREY["rule"]}
assert {t.get_color() for t in fig.texts} <= palette, "a colour outside the locked palette"
assert abs(fig.get_size_inches()[0] * 25.4 - 170) < 0.05, "the figure is not 170 mm wide"

paths = save_all(fig, OUT)
plt.close(fig)

# ---------------------------------------------------------------------------
# Machine-readable table and metadata
# ---------------------------------------------------------------------------

fields = ["ref", "commit", "server", "tool", "function", "defined_in", "line", "deprecated",
          "deprecates_to", "risk_tier", "risk_tier_explicit", "description"]
with (ROOT / "data" / "tool_registry.csv").open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    for r in rows:
        writer.writerow(dict(
            ref=PIN["ref"], commit=PIN["commit"], server=r["server"], tool=r["tool"],
            function=r["function"], defined_in=r["defined_in"], line=r["line"],
            deprecated=bool(r["deprecates_to"]), deprecates_to=r["deprecates_to"] or "",
            risk_tier=r["risk_kwarg"] or TIERS.get(r["tool"], "MEDIUM (default)"),
            risk_tier_explicit=bool(r["risk_kwarg"] or r["tool"] in TIERS),
            description=r["description"]))

(ROOT / "metadata.json").write_text(json.dumps(dict(
    id="SI-Table-1",
    title="Tool registry",
    status="REAL_DATA",
    claim=(f"At tag {PIN['ref']} (commit {PIN['commit'][:7]}) the six in-process MCP server "
           f"factories register {len(rows)} uniquely named tools. {NUM[len(dispatchers)]} "
           f"of them read a {MODEL_ARG} argument and call the oracle it names, and "
           f"{NUM[len(aliases)].lower()} {ALIAS_ORACLE}-specific tools are deprecated "
           f"aliases of those {NUM[len(dispatchers)].lower()}."),
    pin=dict(ref=PIN["ref"], commit=PIN["commit"], date=PIN["date"], tools=len(rows),
             servers=len(SERVERS)),
    dispatchers=dict(names=dispatchers, argument=MODEL_ARG,
                     model_values=sorted(ORACLE_CHOICES)),
    head=dict(ref=HEAD["ref"], commit=HEAD["commit"], date=HEAD["date"], tools=n_head),
    provenance_check=dict(state=GIT_STATE, detail=GIT_DETAIL, blobs=n_git, repo=str(REPO)),
    sources=sorted({r["defined_in"] for r in rows}) + ["src/agenticcre/sdk/prompts.py"],
    limitations=[
        f"Static registration audit at one pin: decorators are matched to factory "
        f"registrations by AST. No server was launched, no transport was tested and no "
        f"tool was called.",
        f"{HEAD['ref']} at {HEAD['commit'][:7]} registers {n_head}, two more than this pin "
        f"(write_session_report, read_session_report, imported into the synthesis factory "
        f"from mcp/session_reports.py). The manuscript must cite one pin.",
        f"Risk tier is not drawn: only {len(explicit)} of {len(rows)} tools set one "
        f"explicitly and the rest take the MEDIUM default.",
        "Row text is one sentence of each tool's own description, cut at a word boundary to "
        "its field: the first sentence for an ordinary tool, and for a dispatcher the first "
        "sentence that names the oracle or the dispatch. The full text is in "
        "data/tool_registry.csv.",
        "Read against manuscript bf4f163 (2026-11-08): the live tool counts are "
        "methods.tex l.26 (64 on main) and the Supplementary Table caption (62 at this "
        "tag); the author must choose one pin. The earlier thirty-nine-tool table and the "
        "60 in results.tex are gone or commented out.",
        f"The figure is built at 170 mm wide and {H * 25.4:.0f} mm tall and prints at that "
        f"size. Scaling it to \\textwidth (166 mm) would take its 6 pt type under the "
        f"{SMALL} pt floor.",
    ],
    panels=[dict(label=s, title=f"{s} server", n=counts[s],
                 evidence="REAL CODE: @tool decorator matched to factory registration by AST")
            for s in blocks],
    regenerate="python build.py",
), indent=2) + "\n")

# Every string the figure stopped drawing on 2026-11-08, for the legend writer to quote.
# The legend has to carry these words; a writer who retypes them from the old PNG retypes
# the numbers too, and then the caption stops tracking the build.
(ROOT / "legend_strings.txt").write_text(
    "\n".join(f"{label}\t{body}" for label, body in MOVED_TO_LEGEND) + "\n")

print(f"font            {info['font']}  (Avenir Light installed: {info['avenir']})")
print(f"frozen files    {n_frozen} verified against git blob ids in data/PIN.json")
print(f"pin vs git      {GIT_STATE}: {GIT_DETAIL}")
print(f"pin             {PIN['ref']}  {PIN['commit'][:7]}  {PIN['date']}")
print(f"tools           {len(rows)} across {len(SERVERS)} servers  {counts}")
print(f"aliases         {len(aliases)} -> {dispatchers}")
print(f"head            {HEAD['ref']} {HEAD['commit'][:7]} = {n_head} tools "
      f"(+{n_head - len(rows)})")
print(f"selftest        import resolver found {n_selftest} tools in main's synthesis factory")
print(f"risk tier       {len(explicit)}/{len(rows)} explicit")
print(f"figure          {W * 25.4:.1f} x {H * 25.4:.1f} mm   "
      f"(registry {BODY_H * 25.4:.1f} mm)")
print(f"drawn chrome    {_chrome}")
print(f"to the legend   {len(MOVED_TO_LEGEND)} strings -> legend_strings.txt")
for ext, p in paths.items():
    print(f"  {ext:<4} {p}")
