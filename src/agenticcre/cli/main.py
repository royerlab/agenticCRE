#!/usr/bin/env python3
"""
AgenticCRE Command Line Interface.

A Claude Code-like terminal interface for CRE design.

Usage:
    agenticcre design "Design an eye enhancer at 24hpf"
    agenticcre design --interactive
    agenticcre predict ATCGATCG...
    agenticcre list-celltypes --timepoint 24hpf
"""

import contextlib
import hashlib
import json
import math
import os
import signal
import sys
import threading
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, NamedTuple, Optional

try:
    import typer
    from typer.core import TyperGroup
    from rich.console import Console
    from rich.markup import escape
    from rich.panel import Panel
    from rich.prompt import Prompt
except ImportError:
    print("Error: Required packages not found.")
    print("Install with: pip install typer rich")
    sys.exit(1)

from agenticcre import __version__
from agenticcre.auth import AuthResolutionError, resolve_mode

from .display import AgenticCREDisplay, TaskStatus
from .orchestrator import CLIOrchestrator
from . import banner as _banner
from .theme import make_console

if TYPE_CHECKING:
    from agenticcre.construct.reporter_import import ReporterCassette

# Create Typer app
app = typer.Typer(
    name="agenticcre",
    help="Agentic toolkit for cis-regulatory element design",
    add_completion=False,
)

console = make_console()

_AUTH_HELP = (
    "Credential for the run: 'auto' (default: gateway if configured, else a bearer token in "
    "ANTHROPIC_AUTH_TOKEN, else a stored claude.ai or Console login, else ANTHROPIC_API_KEY), "
    "'login', or 'api-key'. AGENTICCRE_AUTH sets the default. 'api-key' opts in to metered Anthropic API billing."
)
_BASE_URL_HELP = (
    "Gateway base URL that speaks the Anthropic Messages API. A bare OpenAI or Gemini API key "
    "does NOT configure this transport. See docs/reference/llm-provider-compatibility.md for tested aliases."
)

# Module-level UI options set by the `main()` callback so that
# `print_banner()` and the shared `console` reflect the global flags
# (`--quiet`, `--big`, `--no-color`) regardless of which subcommand runs.
_UI_OPTS: Dict[str, object] = {
    "quiet": False,
    "big": False,
    "no_color": False,
    "layout": "auto",
}


def _cassette_optimizer_arg(optimizer: Optional[str], reporter_cassette) -> Optional[str]:
    """The optimizer a reporter cassette pins, or ``None`` when there is no cassette.

    ``None`` is not a tidier spelling of "no cassette" here. It is the value the
    prompt builder reads. ``get_compute_environment_block`` returns on any truthy
    ``cassette_optimizer`` before it reaches its ``if interactive:`` branch
    (``sdk/prompts.py``), so a name passed where there is no cassette deletes the
    question that asks the user which optimizer to spend GPU time on. The run still
    produces a design, nothing logs a warning, and the loss shows up in no artifact.

    ``agent.py`` rewrites this to ``None`` for a run with no cassette before the
    builder sees it, so a name here is discarded rather than obeyed. That guard sits
    two call frames away and is easy to move. Say what is meant at the call site
    instead of relying on it. See issue #827.
    """
    return optimizer if reporter_cassette else None


def print_banner(*, compact: bool = False):
    """Choose the wordmark or compact mark using the global UI options."""
    _banner.print_startup_banner(
        console,
        quiet=_UI_OPTS["quiet"] or (compact and not _UI_OPTS["big"]),
        big=_UI_OPTS["big"],
    )


def _load_design_cassette(
    path: Path,
    editable_interval: Optional[str],
    cassette_interval: Optional[str],
    insertion_site: Optional[str],
    *,
    batch: bool,
) -> "ReporterCassette":
    """Use the same local DNA snapshot for landmark review and model input."""
    from agenticcre.construct import get_insertion_site, list_insertion_sites
    from agenticcre.construct.reporter_import import (
        parse_reporter_cassette, read_reporter_record, reporter_landmarks,
    )

    if batch and (not editable_interval or not insertion_site):
        raise typer.BadParameter(
            "With --cassette-file, batch mode requires --editable-interval and --cassette-site."
        )
    try:
        record = read_reporter_record(path)
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc), param_hint="--cassette-file") from exc
    needs_cassette_span = record.circular and cassette_interval is None
    if not batch and (not editable_interval or not insertion_site or needs_cassette_span):
        landmarks = reporter_landmarks(record)
        if not landmarks:
            raise typer.BadParameter("No recognized reporter landmarks found in the input record.")
        typer.echo(f"Record length {len(record.sequence)} bp. Reporter registry matches (1-based inclusive):")
        for name, start, end in landmarks[:30]:
            typer.echo(f"  {name}  {start}-{end}")
        if len(landmarks) > 30:
            typer.echo(f"Showing 30 of {len(landmarks)} matches.")
        if needs_cassette_span:
            cassette_interval = typer.prompt("Forward, non-wrapping cassette interval on circular record (START-END)")
        elif cassette_interval is None:
            cassette_interval = typer.prompt(
                "Reporter cassette interval within the record (START-END; Enter for entire record)",
                default="", show_default=False,
            ) or None
    if not editable_interval:
        editable_interval = typer.prompt("Editable interval in the record (START-END, 1-based inclusive)")
    if not insertion_site:
        sites = [name for name in list_insertion_sites() if get_insertion_site(name).species == "zebrafish"]
        insertion_site = typer.prompt(f"Zebrafish insertion site ({', '.join(sites)})")
    try:
        return parse_reporter_cassette(
            record, editable_interval, insertion_site, cassette_interval=cassette_interval,
        )
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc), param_hint="--cassette-file") from exc


_CASSETTE_FASTA = "optimized_cassette.fasta"
_CASSETTE_HEADER = ">optimized_reporter_cassette\n"


def _prepare_cassette_output(output: Path, importing: bool) -> None:
    """Preserve the prior export while reserving the current run's FASTA name."""
    from uuid import uuid4

    destination = output / _CASSETTE_FASTA
    if not os.path.lexists(destination):
        return
    if destination.is_file() and not destination.is_symlink():
        with destination.open("rb") as stream:
            generated = stream.readline(64) == _CASSETTE_HEADER.encode("ascii")
        if generated:
            # A cancelled run may never reach _save_results. Move the prior
            # export out of the current name before starting the new SDK run.
            destination.rename(output / f"optimized_cassette.previous-{uuid4().hex}.fasta")
            return
    if importing:
        raise typer.BadParameter(f"{destination} already exists and is not a generated cassette export.")


def _parse_auth(auth: Optional[str]) -> str:
    try:
        return resolve_mode(auth)
    except ValueError as exc:
        raise typer.BadParameter(str(exc), param_hint="--auth") from exc


def _parse_thinking(thinking: Optional[str]) -> Optional[Dict[str, Any]]:
    if thinking is None:
        return None
    if thinking not in ("adaptive", "disabled"):
        raise typer.BadParameter("Choose 'adaptive' or 'disabled'.", param_hint="--thinking")
    return {"type": thinking}


def _reasoning_overrides(effort: Optional[str], thinking: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    overrides: Dict[str, Any] = {}
    if effort is not None:
        overrides["effort"] = effort
    if thinking is not None:
        overrides["thinking"] = thinking
    return overrides


@app.command()
def design(
    goal: Optional[str] = typer.Argument(
        None,
        help="Design goal in natural language (e.g., 'Design an eye enhancer at 24hpf')"
    ),
    organism: str = typer.Option(
        "zebrafish",
        "--organism", "-o",
        help="Target organism"
    ),
    model: Optional[str] = typer.Option(
        None,
        "--model", "-m",
        rich_help_panel="Model",
        help="Claude model (default: claude-opus-4-7 for --engine sdk; "
             "claude-opus-4-6 for --engine legacy / --dry-run, which send a "
             "temperature that newer models reject)",
    ),
    max_turns: int = typer.Option(
        20,
        "--max-turns",
        rich_help_panel="Model",
        help="Maximum conversation turns"
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output", "-O",
        help="Output directory for results"
    ),
    interactive: bool = typer.Option(
        False,
        "--interactive", "-i",
        help="Prompt for a live goal or, with --demo, choose a recording and playback speed."
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Show verbose output"
    ),
    no_ui: bool = typer.Option(
        False,
        "--no-ui",
        help="Batch mode with plain text output; no interactive questions or plan approval"
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run", "-n",
        help="Mock tools but make live, billable model calls. Use --demo for offline playback."
    ),
    demo: bool = typer.Option(
        False,
        "--demo", "-D",
        rich_help_panel="Playback",
        help="Replay a fixed recording offline. Ignores the goal. No login or model calls."
    ),
    demo_data: Optional[Path] = typer.Option(
        None,
        "--demo-data",
        rich_help_panel="Playback",
        help="Directory holding optimization_history.csv or trajectory.csv. "
             "Default: the shipped data/demo/adaxial replay."
    ),
    demo_speed: Optional[float] = typer.Option(
        None,
        "--demo-speed",
        rich_help_panel="Playback",
        help="Playback speed multiplier for --demo (default 10x)."
    ),
    demo_plots: Optional[bool] = typer.Option(
        None,
        "--demo-plots/--no-demo-plots",
        rich_help_panel="Playback",
        help="Open a plot window after --demo. Playback stays in the terminal by default."
    ),
    execution: str = typer.Option(
        "auto",
        "--execution", "-e",
        rich_help_panel="Session",
        help="Execution mode: 'auto' (detect environment), 'slurm' (offload GPU to SLURM), 'direct' (run locally)"
    ),
    slurm_poll: float = typer.Option(
        30.0,
        "--slurm-poll",
        rich_help_panel="Session",
        help="SLURM job polling interval in seconds"
    ),
    engine: str = typer.Option(
        "sdk",
        "--engine",
        rich_help_panel="Session",
        help="Orchestration engine: 'sdk' (SDK-native AgenticCREAgent, default; "
             "role agents + MCP servers + eval-gradable session logs) or 'legacy' "
             "(custom-loop AgenticCREClient; multi-provider LLM backends). "
             "Ignored by --dry-run and --demo.",
    ),
    optimizer: str = typer.Option(
        "auto",
        "--optimizer",
        rich_help_panel="Session",
        help="Sequence optimizer: 'auto' (pick from detected hardware — ISM "
             "where a GPU is reachable, Ledidi otherwise), 'ism' (greedy "
             "in-silico mutagenesis, needs a GPU), or 'ledidi' (gradient "
             "method, runs without one). An explicit value overrides both the "
             "probe and $AGENTICCRE_DEFAULT_OPTIMIZER. Ledidi needs both ledidi "
             f"and gReLU. The base install and {escape('.[dev]')} omit both packages. "
             "With the default engine, a local run that lacks them stops before any "
             "model request and prints the install command for this environment.",
    ),
    cassette_file: Optional[Path] = typer.Option(
        None, "--cassette-file", "--cassette-fasta", metavar="F", exists=True, dir_okay=False, readable=True,
        rich_help_panel="Input file",
        help="One FASTA or GenBank record.",
    ),
    editable_interval: Optional[str] = typer.Option(
        None, "--editable-interval", metavar="START-END",
        rich_help_panel="Record options",
        help="Enhancer bases to edit, in 1-based inclusive coordinates of the input record.",
    ),
    cassette_interval: Optional[str] = typer.Option(
        None, "--cassette-interval", metavar="START-END",
        rich_help_panel="Record options",
        help="Reporter cassette within a forward-oriented input record (1-based inclusive; default: entire record).",
    ),
    cassette_site: Optional[str] = typer.Option(
        None, "--cassette-site", rich_help_panel="Record options", help="Registered zebrafish genomic insertion site for the supplied cassette.",
    ),
    execution_profile: str = typer.Option(
        "tool-only", "--execution-profile",
        rich_help_panel="Session",
        help="SDK tools: 'tool-only' (default) or 'trusted-shell' (unrestricted shell access).",
    ),
    cassette_ledidi_objective: Optional[str] = typer.Option(
        None, "--cassette-ledidi-objective", metavar="NAME",
        rich_help_panel="Record options",
        help="Training objective for Ledidi on an imported reporter. Defaults to simple. "
             "log_gap uses natural logs and epsilon 0.1.",
    ),
    auth: Optional[str] = typer.Option(
        None, "--auth", rich_help_panel="Credentials and gateway",
        help=_AUTH_HELP,
    ),
    base_url: Optional[str] = typer.Option(
        None, "--base-url", rich_help_panel="Credentials and gateway",
        help=_BASE_URL_HELP,
    ),
    auth_token: Optional[str] = typer.Option(
        None, "--auth-token", rich_help_panel="Credentials and gateway",
        help="SDK gateway auth token.",
    ),
    small_fast_model: Optional[str] = typer.Option(
        None, "--small-fast-model", rich_help_panel="Model",
        help="Gateway model for small, fast tasks.",
    ),
    role_agent_model: Optional[str] = typer.Option(
        None, "--role-agent-model", rich_help_panel="Model",
        help="Gateway model for role agents.",
    ),
    effort: Optional[str] = typer.Option(
        None, "--effort", rich_help_panel="Model",
        help="Reasoning effort (default: xhigh).",
    ),
    thinking: Optional[str] = typer.Option(
        None, "--thinking", rich_help_panel="Model",
        help="Set thinking to adaptive or disabled.",
    ),
    no_prompt_cache: bool = typer.Option(
        False, "--no-prompt-cache",
        rich_help_panel="Model",
        help="Disable prompt caching (DISABLE_PROMPT_CACHING=1). Some gateways reject a cached "
             "prefix shorter than their minimum cacheable token count.",
    ),
):
    """
    Design a cis-regulatory element from a natural language goal.

    For offline playback, use agenticcre design --demo. Add --interactive
    to choose a recording and speed. Live requests and --dry-run can incur charges.
    """
    if not demo and any(value is not None for value in (demo_data, demo_speed, demo_plots)):
        raise typer.BadParameter(
            "Playback options require --demo. Use 'agenticcre design --demo' for offline playback."
        )
    if demo_speed is not None and (not math.isfinite(demo_speed) or demo_speed <= 0):
        raise typer.BadParameter("Choose a positive, finite speed.", param_hint="--demo-speed")
    if engine not in ("sdk", "legacy"):
        raise typer.BadParameter("Choose 'sdk' or 'legacy'.", param_hint="--engine")
    if not demo and goal is not None and not goal.strip():
        raise typer.BadParameter("The goal cannot be blank.", param_hint="GOAL")

    from agenticcre.sdk.execution_profile import EXECUTION_PROFILES

    auth_mode = _parse_auth(auth)
    thinking_config = _parse_thinking(thinking)
    if auth is not None and demo:
        raise typer.BadParameter("--demo replays recorded results and makes no model call.", param_hint="--auth")
    # Gate on the flag, not on the resolved mode: AGENTICCRE_AUTH=login is a
    # standing default for the SDK runs it can serve, and making it refuse every
    # --dry-run and --engine legacy would blame a flag the caller never typed.
    if auth == "login" and (dry_run or engine != "sdk"):
        raise typer.BadParameter(
            "--dry-run and --engine legacy bill ANTHROPIC_API_KEY through the legacy client. "
            "Use --auth api-key there, or --engine sdk to run on a login.",
            param_hint="--auth",
        )
    # Only the SDK agent reads these; --dry-run, --demo and --engine legacy would
    # drop them and run against whatever credentials the shell already holds.
    # Refuse rather than route a run somewhere the caller did not ask for.
    supplied_routing = [
        name for name, value in (
            ("--base-url", base_url), ("--auth-token", auth_token),
            ("--small-fast-model", small_fast_model), ("--role-agent-model", role_agent_model),
            ("--effort", effort), ("--thinking", thinking),
        ) if value is not None
    ]
    if no_prompt_cache:
        supplied_routing.append("--no-prompt-cache")
    if supplied_routing and (dry_run or demo or engine != "sdk"):
        raise typer.BadParameter(
            "Only --engine sdk (without --dry-run / --demo) honours these.",
            param_hint=", ".join(supplied_routing),
        )
    if execution_profile not in EXECUTION_PROFILES:
        raise typer.BadParameter(f"Choose one of {EXECUTION_PROFILES}", param_hint="--execution-profile")
    if no_ui and interactive:
        raise typer.BadParameter("--no-ui is batch mode and cannot be combined with --interactive")
    if no_ui and not goal and not demo:
        raise typer.BadParameter("--no-ui requires a goal")
    reporter_cassette = None
    if cassette_file is None:
        if cassette_ledidi_objective is not None:
            raise typer.BadParameter("Requires --cassette-file and the Ledidi optimizer.",
                                     param_hint="--cassette-ledidi-objective")
        if any(value is not None for value in (editable_interval, cassette_interval, cassette_site)):
            raise typer.BadParameter("Cassette coordinates and site require --cassette-file (or --cassette-fasta).")
    else:
        if (demo or dry_run or engine != "sdk" or organism != "zebrafish"
                or execution_profile != "tool-only"):
            raise typer.BadParameter(
                "--cassette-file requires a live zebrafish SDK design with --execution-profile tool-only."
            )
        from agenticcre.sdk.prompts import resolve_default_optimizer

        try:
            optimizer = resolve_default_optimizer(None if optimizer.strip().lower() == "auto" else optimizer)
        except ValueError as exc:
            raise typer.BadParameter(str(exc), param_hint="--optimizer") from exc
        from agenticcre.construct.reporter_import import resolve_cassette_ledidi_objective

        try:
            cassette_ledidi_objective = resolve_cassette_ledidi_objective(
                cassette_ledidi_objective, enabled=optimizer == "ledidi",
            )
        except ValueError as exc:
            raise typer.BadParameter(str(exc), param_hint="--cassette-ledidi-objective") from exc
        reporter_cassette = _load_design_cassette(
            cassette_file, editable_interval, cassette_interval, cassette_site, batch=no_ui,
        )
        if output and any(
            (cassette_file.resolve() == (output / name).resolve()
             or ((output / name).is_file() and (output / name).samefile(cassette_file)))
            for name in (_CASSETTE_FASTA, "sequence.txt", "design_result.json", "summary.txt")
        ):
            raise typer.BadParameter("Choose an --output directory separate from the input record.")
    print_banner(compact=no_ui)

    # Handle demo mode first (takes precedence over dry-run)
    if demo:
        console.print("[agcre.accent]Offline replay[/] · Recorded results · No model charges")
        if goal:
            console.print("Your goal is ignored during playback.")
        if interactive:
            try:
                demo_data, demo_speed = _choose_playback(demo_data, demo_speed)
            except (KeyboardInterrupt, EOFError):
                console.print("Playback cancelled.")
                return
        _run_demo_mode(
            goal="Recorded session",
            demo_data_dir=demo_data,
            demo_speed=demo_speed if demo_speed is not None else 10.0,
            show_plots=bool(demo_plots),
            output_dir=output,
            verbose=verbose,
        )
        return

    if dry_run:
        console.print("[bold yellow]DRY-RUN MODE uses mock tools and live, billable model calls.[/bold yellow]")
        console.print("Use [bold]agenticcre design --demo[/bold] for offline playback.\n")

    # Show execution mode
    if execution != "auto":
        console.print(f"[dim]Execution mode: {execution}[/dim]")

    if engine == "sdk" and not dry_run:
        # Report a blocking local failure before asking anyone to type a goal.
        summary, warning, install_command = _optimizer_summary(
            optimizer, reporter_cassette, cassette_ledidi_objective
        )
        if warning:
            from agenticcre.sdk.environment import should_use_slurm

            mode = execution if execution != "auto" else os.environ.get("AGENTICCRE_EXECUTION_MODE", "auto")
            console.print(warning, style="bold yellow", markup=False)
            if not should_use_slurm(mode.lower()):
                console.print("Stopped before sending a model request.")
                if install_command:
                    console.print(
                        "Install the missing packages into this environment, "
                        "then run the command again:"
                    )
                    # Verbatim: Rich would read [ledidi] as a style and :name: as an emoji.
                    console.print(
                        install_command, markup=False, emoji=False, highlight=False, soft_wrap=True
                    )
                console.print("For offline playback, run [bold]agenticcre design --demo[/bold].")
                raise typer.Exit(1)
            console.print("The remote environment is unverified. Model charges may apply.")
        console.print(summary, style="dim", markup=False)

    if interactive or not goal:
        if not dry_run:
            console.print("Live requests can incur charges. For offline playback use agenticcre design --demo.")
        try:
            goal = Prompt.ask("Goal (Enter to quit)", console=console).strip()
        except (KeyboardInterrupt, EOFError):
            return
        if not goal or goal.casefold() in {"quit", "exit", ":q"}:
            return

    # Create output directory if specified
    if output:
        output.mkdir(parents=True, exist_ok=True)
        _prepare_cassette_output(output, importing=reporter_cassette is not None)

    # Resolve the default model per engine. The legacy AgenticCREClient (used by
    # --engine legacy and --dry-run) sends a `temperature`, which newer models
    # (e.g. claude-opus-4-7) reject; default those paths to a temperature-safe
    # model. The SDK-native path (claude_agent_sdk) sends no raw temperature.
    if model is None:
        uses_legacy = dry_run or engine == "legacy"
        model = "claude-opus-4-6" if uses_legacy else "claude-opus-4-7"

    # Run with or without UI
    if dry_run:
        _run_dry_run(goal, organism, model, max_turns, output, verbose, use_ui=not no_ui)
    elif no_ui:
        _run_plain(goal, organism, model, max_turns, output, verbose, execution, slurm_poll, engine, optimizer,
                   execution_profile=execution_profile, reporter_cassette=reporter_cassette,
                   cassette_ledidi_objective=cassette_ledidi_objective,
                   auth_mode=auth_mode,
                   base_url=base_url, auth_token=auth_token, small_fast_model=small_fast_model,
                   role_agent_model=role_agent_model, effort=effort, thinking=thinking_config,
                   disable_prompt_caching=no_prompt_cache)
    else:
        _run_with_ui(goal, organism, model, max_turns, output, verbose, execution, slurm_poll, engine, optimizer,
                     execution_profile=execution_profile, reporter_cassette=reporter_cassette,
                     cassette_ledidi_objective=cassette_ledidi_objective,
                     auth_mode=auth_mode,
                     base_url=base_url, auth_token=auth_token, small_fast_model=small_fast_model,
                     role_agent_model=role_agent_model, effort=effort, thinking=thinking_config,
                     disable_prompt_caching=no_prompt_cache)


def _choose_playback(data: Optional[Path], speed: Optional[float]) -> tuple[Path, float]:
    """Offer only the playback choices the user hasn't made on the command line."""
    from .demo_data import SHIPPED_DEMO_TRAJECTORIES, shipped_demo_dir
    from .questions import choose_option

    total = sum(option is None for option in (data, speed))
    if total:
        console.print("Press Enter to cancel.")
    if data is None:
        name = choose_option(console, "Which recording?", list(SHIPPED_DEMO_TRAJECTORIES), 1, total)
        data = shipped_demo_dir(name)
    if speed is None:
        speeds = {"Quick (10x)": 10.0, "Normal (1x)": 1.0}
        choice = choose_option(console, "How fast should it play?", list(speeds), total, total)
        speed = speeds[choice]
    if total:
        console.print()
    return data, speed


def _run_demo_mode(
    goal: str,
    demo_data_dir: Optional[Path],
    demo_speed: float,
    show_plots: bool,
    output_dir: Optional[Path],
    verbose: bool,
):
    """Run design in demo mode with pre-run results replay."""
    from .demo_mode import run_demo_mode

    try:
        result = run_demo_mode(
            goal=goal,
            demo_data_dir=demo_data_dir,
            demo_speed=demo_speed,
            show_plots=show_plots,
            show_reasoning=True,
            output_dir=output_dir,
            verbose=verbose,
            console=console,
            layout=_UI_OPTS["layout"],
        )

        # Print demo summary
        if result.get("success"):
            directory = result.get("metadata", {}).get("data_dir") or demo_data_dir
            recording = str(directory or "default")
            if directory and not verbose:
                from .demo_data import SHIPPED_DEMO_TRAJECTORIES, shipped_demo_dir

                if any(Path(directory) == shipped_demo_dir(name) for name in SHIPPED_DEMO_TRAJECTORIES):
                    recording = f"data/demo/{Path(directory).name}"
            console.print(Panel(
                f"[bold]Target:[/bold] {result.get('target_celltype', 'N/A')} @ {result.get('timepoint', 'N/A')}\n"
                f"[bold]Optimization rounds:[/bold] {result.get('total_rounds', 0)}\n"
                f"[bold]Final specificity:[/bold] {result.get('scores', {}).get('specificity', 0):.4f}\n"
                f"[dim]{escape(recording)} · {demo_speed:g}x playback[/dim]",
                title="[agcre.title]DEMO COMPLETE[/]",
                border_style="agcre.border.accent",
            ))
        else:
            console.print(Panel(
                f"[bold red]DEMO FAILED[/bold red]\n\n"
                f"Error: {result.get('error', 'Unknown error')}",
                title="[bold red]Demo Error[/bold red]",
                border_style="red",
            ))

        # Save results if output directory specified
        if output_dir and result.get("success"):
            output_dir.mkdir(parents=True, exist_ok=True)
            result_file = output_dir / "demo_result.json"
            with open(result_file, 'w') as f:
                # Convert to JSON-serializable
                import json
                json_result = {
                    k: v for k, v in result.items()
                    if not callable(v) and k != 'designed_sequence'
                }
                if result.get('designed_sequence'):
                    json_result['sequence_length'] = len(result['designed_sequence'])
                json.dump(json_result, f, indent=2, default=str)
            console.print(f"[green]Demo results saved to {result_file}[/green]")

            # Save sequence separately. One CLI writes this file name on two
            # routes, so both carry a header of the same shape and the same
            # PROVENANCE_HEADER_TOKEN. The headers differ: the design route
            # goes through DesignResult.to_fasta and labels the record
            # designed or endogenous; this route builds the string here and
            # labels it demo. The demo records a replayed sequence as
            # provenance-unknown.
            if result.get('designed_sequence'):
                seq_file = output_dir / "sequence.txt"
                from agenticcre.sdk.result import (
                    PROVENANCE_HEADER_TOKEN, SequenceProvenance)
                header = (f">{result.get('target_celltype')}_{result.get('timepoint')}"
                          f"_demo{PROVENANCE_HEADER_TOKEN}"
                          f"{SequenceProvenance.UNKNOWN.value}")
                with open(seq_file, 'w') as f:
                    f.write(f"{header}\n{result['designed_sequence']}\n")
                console.print(f"[green]Sequence saved to {seq_file}[/green]")

    except KeyboardInterrupt:
        console.print("\n[yellow]Demo cancelled by user[/yellow]")
        raise typer.Exit(130)
    except Exception as e:
        console.print(f"\n[red]Error in demo mode: {e}[/red]")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise typer.Exit(1)

    if not result.get("success"):
        raise typer.Exit(1)


def _run_dry_run(
    goal: str,
    organism: str,
    model: str,
    max_turns: int,
    output: Optional[Path],
    verbose: bool,
    use_ui: bool = True,
):
    """Run design in dry-run mode with mock tool responses."""
    from .mock_tools import MockToolHandler
    from agenticcre.sdk.client import AgenticCREClient, ToolCallHooks
    from agenticcre.sdk.result import ReasoningStep, Confidence, TaskCategory

    display = AgenticCREDisplay(console=console) if use_ui else None
    mock_handler = MockToolHandler(verbose=verbose)

    # Track reasoning for display
    reasoning_texts = []

    def capture_reasoning(step: ReasoningStep):
        """Capture reasoning steps for display."""
        reasoning_texts.append({
            "step": step.step_number,
            "tool": step.chosen_tool,
            "rationale": step.tool_rationale,
            "confidence": step.confidence.value if step.confidence else "MEDIUM",
        })
        if display:
            from .display import ReasoningDisplay
            display.add_reasoning(ReasoningDisplay(
                step_number=step.step_number,
                tool_name=step.chosen_tool,
                rationale=step.tool_rationale[:100] + "..." if len(step.tool_rationale) > 100 else step.tool_rationale,
                confidence=step.confidence.value if step.confidence else "MEDIUM",
            ))

    try:
        # Monkey-patch the tool handler BEFORE creating client
        # Need to patch in both the tools module AND the client module
        from agenticcre.sdk import tools as sdk_tools
        from agenticcre.sdk import client as sdk_client

        original_tools_handle = sdk_tools.handle_tool_call
        original_client_handle = sdk_client.handle_tool_call

        sdk_tools.handle_tool_call = mock_handler.handle_tool_call
        sdk_client.handle_tool_call = mock_handler.handle_tool_call

        try:
            # Create client with mock tools already in place
            client = AgenticCREClient(
                organism=organism,
                # The direct handler is mocked; scheduler routing bypasses it.
                execution_mode="direct",
                model=model,
                verbose=verbose,
                hooks=ToolCallHooks(
                    on_reasoning_parsed=capture_reasoning,
                ),
            )

            if display:
                display.set_goal(goal)
                display.set_status("[DRY-RUN] Starting with mock tools...")

            if display:
                with display.live_context():
                    result = client.design(goal, max_turns=max_turns)
            else:
                result = client.design(goal, max_turns=max_turns)
        finally:
            # Restore original handlers
            sdk_tools.handle_tool_call = original_tools_handle
            sdk_client.handle_tool_call = original_client_handle

        # Print dry-run summary
        console.print("\n")
        console.print(Panel(
            "[bold yellow]DRY-RUN COMPLETE[/bold yellow]\n\n"
            f"[bold]Goal:[/bold] {goal}\n\n"
            f"[bold]Tools called (mock):[/bold] {len(mock_handler.call_history)}\n"
            + "\n".join(f"  {i+1}. {c['tool_name']}" for i, c in enumerate(mock_handler.call_history))
            + "\n\n[bold]Reasoning steps:[/bold] " + str(len(reasoning_texts))
            + "\n\n[dim]No actual computations were performed.[/dim]",
            title="[bold yellow]Dry-Run Summary[/bold yellow]",
            border_style="yellow",
        ))

        # Show reasoning trace
        if reasoning_texts:
            console.print("\n[bold]Chain of Thought:[/bold]\n")
            for r in reasoning_texts:
                console.print(f"  [cyan]Step {r['step']}[/cyan]: {r['tool']}")
                console.print(f"    [dim]{r['rationale'][:150]}{'...' if len(r['rationale']) > 150 else ''}[/dim]")
                console.print(f"    Confidence: {r['confidence']}\n")

        # Save if requested
        if output:
            output.mkdir(parents=True, exist_ok=True)
            import json
            with open(output / "dry_run_trace.json", "w") as f:
                json.dump({
                    "goal": goal,
                    "mock_tool_calls": mock_handler.call_history,
                    "reasoning_steps": reasoning_texts,
                    "status": "dry_run_complete"
                }, f, indent=2, default=str)
            console.print(f"[green]Dry-run trace saved to {output / 'dry_run_trace.json'}[/green]")

    except KeyboardInterrupt:
        console.print("\n[yellow]Dry-run cancelled by user[/yellow]")
        raise typer.Exit(130)
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise typer.Exit(1)


# A design that produced a sequence and failed its own QC gate. Distinct from
# 1, which means the run did not produce a sequence at all. The two want
# different handling: a caller may retry a failed attempt, while a sequence
# that misses its setpoint is a result to read, not a run to repeat.
#
# The value is 3 and not 2 because 2 is taken. Click gives every UsageError
# exit code 2 (``click.exceptions.UsageError.exit_code``), this file raises
# ``typer.Exit(2)`` for an invalid ``--layout``, and ``typer.BadParameter``
# from ``_optimizer_summary`` lands there too. README.md documents 2 as
# "invalid arguments". A mistyped flag and a non-specific sequence must not
# arrive as the same number.
#
# 3 is free on the design path. It is NOT free on every subcommand:
# ``agenticcre auth login`` passes the bundled CLI's own exit code through
# unchanged (``cli/auth.py:100``, ``raise typer.Exit(completed.returncode)``),
# so that one can return any integer, 3 included. The README scopes the
# contract to the commands that design.
EXIT_QC_FAILED = 3


_QC_SEVERITY = {"PASS": 0, "WARN": 1, "FAIL": 2}


class QCVerdict(NamedTuple):
    status: Optional[str]
    basis: str
    n_reports: int


def _qc_verdict(result) -> QCVerdict:
    """Bind QC to the shipped sequence, retaining legacy and unbound verdicts."""
    metadata = getattr(result, "metadata", None)
    if not isinstance(metadata, dict):
        return QCVerdict(None, "none", 0)
    reports = metadata.get("qc_reports")
    reports = reports if isinstance(reports, list) else []
    reports = [
        report for report in reports
        if isinstance(report, dict)
        and isinstance(report.get("overall_status"), str)
        and report["overall_status"] in _QC_SEVERITY
    ]
    if not reports:
        report = metadata.get("qc_report")
        status = report.get("overall_status") if isinstance(report, dict) else None
        if isinstance(status, str):
            return QCVerdict(status, "legacy", 1)
        return QCVerdict(None, "none", 0)

    shipped = getattr(result, "designed_sequence", None)
    if isinstance(shipped, str) and shipped.strip():
        shipped = shipped.strip().upper()
        shipped_sha256 = hashlib.sha256(shipped.encode()).hexdigest()
        matched = []
        for report in reports:
            sequence = report.get("sequence")
            if isinstance(sequence, str) and sequence.strip():
                matches = sequence.strip().upper() == shipped
            else:
                matches = report.get("sequence_sha256") == shipped_sha256
            if matches:
                matched.append(report)
        if matched:
            # The WORST verdict among the calls that scored this sequence,
            # not the last of them (#844). One sequence scores differently
            # only when the calls were given different arguments, and the
            # call that can raise a blocking issue is the one that was
            # given the per-celltype profile. So the gentler verdict is the
            # less informed one, and it says so itself: a report scored
            # without that profile carries "the off-target hard-fail check
            # did not run". Taking the last match let that verdict clear a
            # measured FAIL and exit 0, which is #808's defect narrowed to
            # a single sequence. max() returns the better-informed call
            # whenever the two differ, so this is safe in both directions,
            # and it makes this branch agree with the unbound one below.
            worst = max(matched, key=lambda r: _QC_SEVERITY[r["overall_status"]])
            return QCVerdict(worst["overall_status"], "shipped", len(reports))

    worst = max(reports, key=lambda report: _QC_SEVERITY[report["overall_status"]])
    return QCVerdict(worst["overall_status"], "unbound", len(reports))


def _qc_overall_status(result) -> Optional[str]:
    """``overall_status`` from the run's QC report, or None if there is none.

    ``AgenticCREAgent`` stores the whole report under
    ``metadata["qc_report"]`` (``agent.py``, the ``compute_qc_score``
    branch), already normalised to a dict by ``_parse_tool_output``. A run
    that never scored QC has no key here, and no QC verdict is not a
    failing one.

    Of the ``qc_reports`` entries bound to the shipped sequence by
    sequence or hash, take the worst status. If none matches, take the
    worst of all of them. Without valid history entries, fall back to the
    legacy ``qc_report``.
    """
    return _qc_verdict(result).status


def _result_exit_code(result) -> int:
    """Map authoritative terminal status to the CLI process result.

    A caller that shells out reads ``$?`` and frequently reads nothing
    else. Before #785 this returned 0 for any run that reached status
    ``designed``, so a design whose candidates all missed the specificity
    setpoint exited 0 and was indistinguishable from a clean run.

    Measured on two runs of the same pipeline, 2026-12-18:

        loop 2   5 off-targets above 50%, 2 above target,
                 qc_report overall_status FAIL,
                 blocking_issues ["Designed sequence is non-specific."]
                 status 'designed', error_message None        -> exited 0
        loop 3   optimizer made no edits, no sequence at all   -> exited 1

    The QC verdict, the blocking issue and the gate result all lived in
    files an automated caller never opens. They now reach the exit code.

    WARN does not change the code: it is the QC layer's word for a result
    worth reading, not for a failed one. Only FAIL does.

    The codes are 0 for a clean run, 1 for a run that produced no sequence,
    3 for a sequence that failed its own QC gate, and 130 for a cancelled
    run. 2 is left to Click, which uses it for every usage error.
    """
    status = getattr(result, "status", None)
    if status == "cancelled":
        return 130
    if getattr(result, "error_message", None):
        return 1
    if status not in ("completed", "designed"):
        return 1
    if _qc_overall_status(result) == "FAIL":
        return EXIT_QC_FAILED
    return 0


def _exit_for_result(result):
    code = _result_exit_code(result)
    verdict = _qc_verdict(result)
    # Only where the QC verdict decided the code. A cancelled run (130) and
    # a run that failed for its own reason (1) return before
    # ``_result_exit_code`` consults QC at all, so announcing a verdict
    # there named a status the gate never used, for a design that was
    # never produced (#844).
    if code in (0, EXIT_QC_FAILED) and verdict.basis == "unbound":
        console.print(
            "QC verdict could not be bound to the shipped sequence: "
            f"read {verdict.n_reports} reports; reporting {verdict.status}."
        )
    if code:
        if result is None:
            console.print("[red]Run ended without a result[/red]")
        raise typer.Exit(code)


def _optimizer_summary(
    optimizer: str,
    reporter_cassette: Optional["ReporterCassette"],
    cassette_ledidi_objective: Optional[str] = None,
) -> tuple[str, Optional[str], Optional[str]]:
    """Return the optimizer summary, warning, and command to install missing packages."""
    if reporter_cassette is not None:
        objective = f", objective {cassette_ledidi_objective or 'simple'}" if optimizer == "ledidi" else ""
        return f"Optimizer: {optimizer} (imported reporter cassette{objective})", None, None
    from .compute_policy import apply_compute_policy

    try:
        decision = apply_compute_policy(optimizer)
    except ValueError as exc:
        raise typer.BadParameter(str(exc), param_hint="--optimizer") from exc
    install_command = (
        decision.availability.install_command
        if decision.availability.available is False else None
    )
    return decision.summary_line(), decision.preflight_warning(), install_command


def _run_with_ui(
    goal: str,
    organism: str,
    model: str,
    max_turns: int,
    output: Optional[Path],
    verbose: bool,
    execution_mode: str = "auto",
    slurm_poll_interval: float = 30.0,
    engine: str = "sdk",
    optimizer: str = "auto",
    execution_profile: str = "tool-only",
    reporter_cassette: Optional["ReporterCassette"] = None,
    cassette_ledidi_objective: Optional[str] = None,
    base_url: Optional[str] = None,
    auth_token: Optional[str] = None,
    auth_mode: Optional[str] = None,
    small_fast_model: Optional[str] = None,
    role_agent_model: Optional[str] = None,
    effort: Optional[str] = None,
    thinking: Optional[Dict[str, Any]] = None,
    disable_prompt_caching: bool = False,
):
    """Run design with rich UI.

    engine="sdk" (default) runs the SDK-native AgenticCREAgent via the same
    StreamingUI used by `agenticcre stream` (role agents + MCP servers +
    eval-gradable session logs). engine="legacy" keeps the previous
    CLIOrchestrator/AgenticCREClient path (with its [TASKS] task-list panel
    and multi-provider LLM backends).
    """
    if engine == "sdk":
        import os
        import asyncio

        from .stream import StreamingUI

        # SLURM routing has no AgenticCREAgent constructor kwarg — bridge via env
        # (read by slurm_wrapper.get_router; inherited by MCP subprocesses).
        if execution_mode != "auto":
            os.environ["AGENTICCRE_EXECUTION_MODE"] = execution_mode

        log_dir = str(output) if output else None

        ui = StreamingUI(
            console=console,
            show_reasoning=True,
            interactive=True,
            layout=_UI_OPTS.get("layout", "auto"),
        )
        try:
            with _save_design_on_signal(output):
                result = asyncio.run(ui.run_agent(
                    prompt=goal,
                    organism=organism,
                    model=model,
                    max_turns=max_turns,
                    log_dir=log_dir,
                    repl=False,
                    execution_profile=execution_profile,
                    reporter_cassette=reporter_cassette,
                    cassette_optimizer=_cassette_optimizer_arg(optimizer, reporter_cassette),
                    cassette_ledidi_objective=cassette_ledidi_objective,
                    base_url=base_url,
                    auth_token=auth_token,
                    auth_mode=auth_mode,
                    small_fast_model=small_fast_model,
                    role_agent_model=role_agent_model,
                    disable_prompt_caching=disable_prompt_caching,
                    **_reasoning_overrides(effort, thinking),
                ))
        except AuthResolutionError as exc:
            raise typer.BadParameter(str(exc), param_hint="--auth") from exc
        except KeyboardInterrupt:
            console.print("\n[yellow]Design cancelled by user[/yellow]")
            raise typer.Exit(130)
        except Exception as e:
            console.print(f"\n[red]Error: {e}[/red]")
            if verbose:
                import traceback
                console.print(traceback.format_exc())
            raise typer.Exit(1)

        # StreamingUI already prints the result + session-log location and
        # FileLoggingHooks persists the eval bundle under <output>/session_*/.
        # Also write the design command's flat artifacts (design_result.json etc.).
        if output and result is not None:
            _save_results(result, output)
            console.print(f"\n[green]Results saved to {output}[/green]")
        _exit_for_result(result)
        return

    # --- legacy CLIOrchestrator/AgenticCREClient path (--engine legacy) ---
    display = AgenticCREDisplay(console=console)

    try:
        orchestrator = CLIOrchestrator(
            display=display,
            organism=organism,
            model=model,
            verbose=verbose,
            execution_mode=execution_mode,
            slurm_poll_interval=slurm_poll_interval,
        )

        with display.live_context():
            result = orchestrator.run(goal, max_turns=max_turns)

        # Preserve diagnostics before translating the result into an exit code.
        if result is None:
            _exit_for_result(result)
        if output:
            _save_results(result, output)
            console.print(f"\n[green]Results saved to {output}[/green]")

        # Print summary
        console.print("\n")
        console.print(Panel(
            result.summary(),
            title="Design Complete" if _result_exit_code(result) == 0 else "Design Incomplete",
            border_style="green" if _result_exit_code(result) == 0 else "red",
        ))

    except KeyboardInterrupt:
        console.print("\n[yellow]Design cancelled by user[/yellow]")
        raise typer.Exit(130)
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise typer.Exit(1)

    _exit_for_result(result)


def _run_plain(
    goal: str,
    organism: str,
    model: str,
    max_turns: int,
    output: Optional[Path],
    verbose: bool,
    execution_mode: str = "auto",
    slurm_poll_interval: float = 30.0,
    engine: str = "sdk",
    optimizer: str = "auto",
    execution_profile: str = "tool-only",
    reporter_cassette: Optional["ReporterCassette"] = None,
    cassette_ledidi_objective: Optional[str] = None,
    base_url: Optional[str] = None,
    auth_token: Optional[str] = None,
    auth_mode: Optional[str] = None,
    small_fast_model: Optional[str] = None,
    role_agent_model: Optional[str] = None,
    effort: Optional[str] = None,
    thinking: Optional[Dict[str, Any]] = None,
    disable_prompt_caching: bool = False,
):
    """Run design without rich UI.

    engine="sdk" (default) runs the SDK-native AgenticCREAgent in one-shot
    batch mode. The interactive AskUserQuestion gates (design-plan
    confirmation, start-of-run clarification) are disabled by this explicit
    batch choice. engine="legacy" runs the previous
    custom-loop AgenticCREClient.
    """
    if engine == "sdk":
        import os
        import asyncio

        from agenticcre.agent import AgenticCREAgent

        console.print(f"Organism: {organism}")
        console.print(f"Model: {model}")
        console.print(f"Execution mode: {execution_mode}")
        console.print(f"Goal: {goal}")
        console.print()

        if execution_mode != "auto":
            os.environ["AGENTICCRE_EXECUTION_MODE"] = execution_mode

        log_dir = str(output) if output else None

        try:
            with _save_design_on_signal(output):
                result = asyncio.run(AgenticCREAgent.run(
                    goal=goal,
                    organism=organism,
                    model=model,
                    verbose=True,
                    log_dir=log_dir,
                    max_turns=max_turns,
                    confirm_design_plan=False,
                    clarify_at_start=False,
                    execution_profile=execution_profile,
                    reporter_cassette=reporter_cassette,
                    cassette_optimizer=_cassette_optimizer_arg(optimizer, reporter_cassette),
                    cassette_ledidi_objective=cassette_ledidi_objective,
                    base_url=base_url,
                    auth_token=auth_token,
                    auth_mode=auth_mode,
                    small_fast_model=small_fast_model,
                    role_agent_model=role_agent_model,
                    disable_prompt_caching=disable_prompt_caching,
                    **_reasoning_overrides(effort, thinking),
                ))
        except AuthResolutionError as exc:
            raise typer.BadParameter(str(exc), param_hint="--auth") from exc

        if result is None:
            _exit_for_result(result)
        if output:
            _save_results(result, output)
            console.print(f"\nResults saved to {output}")

        console.print("\n" + "=" * 60)
        console.print("RESULT")
        console.print("=" * 60)
        console.print(result.summary())
        _exit_for_result(result)
        return

    # --- legacy AgenticCREClient path (--engine legacy) ---
    from agenticcre.sdk.client import AgenticCREClient

    console.print(f"Organism: {organism}")
    console.print(f"Model: {model}")
    console.print(f"Execution mode: {execution_mode}")
    console.print(f"Goal: {goal}")
    console.print()

    client = AgenticCREClient(
        organism=organism,
        model=model,
        verbose=True,
        execution_mode=execution_mode,
        slurm_poll_interval=slurm_poll_interval,
    )

    result = client.design(goal, max_turns=max_turns)

    if result is None:
        _exit_for_result(result)
    if output:
        _save_results(result, output)
        console.print(f"\nResults saved to {output}")

    console.print("\n" + "=" * 60)
    console.print("RESULT")
    console.print("=" * 60)
    console.print(result.summary())
    _exit_for_result(result)


def _recovered_design(output: Path) -> Optional[dict]:
    """The last sequence an optimizer wrote under ``output``, or None.

    ``FileLoggingHooks.record_designed_sequence`` appends one record per
    optimizer return to ``session_*/designs.jsonl``. A run that dies after
    an optimizer returned leaves those records and no result, so the
    finished design is on disk with nothing pointing at it (issue #812).

    Reads every session directory under ``output`` and returns the last
    record that carries a sequence. A directory with no records, and a
    file that cannot be read, both return None rather than raising.
    """
    from agenticcre.hooks import DESIGNS_FILE

    records = []
    for path in sorted(output.glob("session_*/" + DESIGNS_FILE)):
        try:
            with open(path) as handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(record, dict) and record.get("sequence"):
                        records.append(record)
        except OSError:
            continue
    return records[-1] if records else None


def _recovered_fasta(result, record: dict) -> str:
    """FASTA for a sequence read back from ``designs.jsonl``.

    The header carries the recovered provenance, so a reader of
    sequence.txt alone cannot mistake it for a sequence the finished run
    produced. ``DesignResult.to_fasta`` cannot build this: the result it
    would read has no sequence.
    """
    from agenticcre.sdk.result import (
        PROVENANCE_HEADER_TOKEN, SequenceProvenance)

    header = (
        f">{result.target_celltype}_{result.timepoint}_recovered"
        f"_{record.get('tool_name', 'optimizer')}"
        f"{PROVENANCE_HEADER_TOKEN}{SequenceProvenance.RECOVERED.value}"
    )
    return f"{header}\n{record['sequence']}"


#: Where ``record_designed_sequence`` writes a design the moment an
#: optimizer returns it, relative to the run's output directory. Named in
#: the interrupted result so a reader can find the source record.
_DESIGNS_RELATIVE = "session_*/designs.jsonl"

#: Shell convention for a process a signal ended: 128 plus the signal
#: number. SIGTERM gives 143 and SIGINT gives 130, which is the code the
#: KeyboardInterrupt branch already returned.
_SIGNAL_EXIT_BASE = 128

#: The signals that end a run and leave its design on disk. SIGKILL cannot
#: be caught, so a run that takes one still writes nothing.
_SAVE_ON_SIGNALS = (signal.SIGINT, signal.SIGTERM)

#: ``status`` for a design read back after a signal ended the run. The run
#: did not finish, so it is neither "designed" nor "failed".
STATUS_INTERRUPTED = "interrupted"


def _interrupted_fasta(record: dict, signal_name: str) -> str:
    """FASTA for a sequence read back after a signal ended the run.

    ``_recovered_fasta`` builds its header from a ``DesignResult``. A run
    killed mid-flight never returned one, so the header names the signal
    and the tool instead of the target.
    """
    from agenticcre.sdk.result import (
        PROVENANCE_HEADER_TOKEN, SequenceProvenance)

    header = (
        f">interrupted_{signal_name}_{record.get('tool_name', 'optimizer')}"
        f"{PROVENANCE_HEADER_TOKEN}{SequenceProvenance.RECOVERED.value}"
    )
    return f"{header}\n{record['sequence']}"


def _write_interrupted_result(output: Path, signal_name: str) -> bool:
    """Write the design files for a run a signal ended. True when it wrote.

    ``_save_results`` needs a ``DesignResult``, and a run killed mid-flight
    never returns one, so every one of its four call sites sits on a path
    that returns normally. The design itself is already on disk:
    ``record_designed_sequence`` appends one record per optimizer return
    inside ``post_tool_use`` and fsyncs it, so a kill cannot discard it.
    Only the read-back was missing (issue #833).

    Measured on a laptop on 2026-12-20: a 10-hour run took SIGTERM at its
    wall limit with four complete records in designs.jsonl, and wrote no
    sequence.txt, no design_result.json and no FASTA.

    Writes nothing when a design_result.json is already there, so a
    signal that arrives after a finished run saved its own result cannot
    replace it with this one.
    """
    from agenticcre.sdk.result import SequenceProvenance

    result_file = output / "design_result.json"
    if result_file.exists():
        return False
    record = _recovered_design(output)
    if record is None:
        return False

    payload = {
        "designed_sequence": record["sequence"],
        "sequence_provenance": SequenceProvenance.RECOVERED.value,
        # A run that never returned a result never resolved these. They
        # are written as null rather than guessed from the goal text.
        "target_celltype": None,
        "timepoint": None,
        "scores": record.get("scores") or {},
        "status": STATUS_INTERRUPTED,
        # The design is real and the run did not finish. These two fields
        # disagree on purpose: a reader must not count this as a success.
        "success": False,
        "error_message": (
            f"The run was ended by {signal_name} before it finished. This "
            f"sequence is the last design an optimizer returned, read back "
            f"from {_DESIGNS_RELATIVE}. The run's own scoring, verification "
            f"and report did not run."
        ),
        "metadata": {"interrupted_by": signal_name},
        "recovered_design": record,
    }

    # Write through a temporary name. A signal handler that is itself
    # interrupted must not leave a half-written JSON file where a reader
    # expects a result.
    staged = output / "design_result.json.partial"
    with open(staged, "w") as handle:
        json.dump(payload, handle, indent=2, default=str)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(staged, result_file)

    seq_file = output / "sequence.txt"
    if not seq_file.exists():
        with open(seq_file, "w") as handle:
            handle.write(_interrupted_fasta(record, signal_name) + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    summary_file = output / "summary.txt"
    if not summary_file.exists():
        with open(summary_file, "w") as handle:
            handle.write(
                f"Status: INTERRUPTED (ended by {signal_name})\n"
                f"Sequence: recovered from {_DESIGNS_RELATIVE}\n"
                f"Length: {record.get('length', len(record['sequence']))} bp\n"
                f"Tool: {record.get('tool_name', 'optimizer')}\n"
                f"Scores: {record.get('scores') or {}}\n"
            )
    return True


@contextlib.contextmanager
def _save_design_on_signal(output: Optional[Path]):
    """Write the design file if a signal ends the run inside this block.

    Installs handlers for the signals in ``_SAVE_ON_SIGNALS`` and restores
    the previous ones on the way out, so ``_save_results`` runs after the
    block with the process's own handling back in place.

    Does nothing without an output directory, and nothing off the main
    thread, where ``signal.signal`` raises.
    """
    if output is None or threading.current_thread() is not threading.main_thread():
        yield
        return

    fired = False
    previous = {}

    def _handler(signum, frame):  # pragma: no cover - exercised in a subprocess
        nonlocal fired
        if fired:
            return
        fired = True
        # Restore the default disposition before doing any work. The write
        # below fsyncs into the run's output directory, which can be an NFS
        # or Lustre path, and an fsync on a stalled mount blocks inside the
        # handler. Without this, a second Ctrl-C returns at the `fired`
        # guard and the process can only be ended with SIGKILL, which is
        # the case this handler exists to avoid.
        for sig in _SAVE_ON_SIGNALS:
            try:
                signal.signal(sig, signal.SIG_DFL)
            except (ValueError, OSError):  # pragma: no cover
                pass
        # Said before the write, not after, so a slow write looks like a
        # slow write rather than a hang. The cursor escape goes out here
        # too: os._exit skips Rich's Live teardown, which is what restores
        # the cursor Live hid on entry (cli/stream.py:344).
        try:
            if sys.stdout.isatty():
                sys.stdout.write("\x1b[?25h")
            sys.stdout.write(
                f"\nRun ended by {signal.Signals(signum).name}. "
                f"Saving the design to {output} ...\n"
            )
            sys.stdout.flush()
        except Exception:  # noqa: BLE001
            pass
        wrote = False
        try:
            wrote = _write_interrupted_result(
                Path(output), signal.Signals(signum).name)
        except Exception:  # noqa: BLE001 - a kill path never raises
            pass
        finally:
            # The outcome, so a reader of the terminal knows whether a
            # design survived without opening the directory.
            try:
                sys.stdout.write(
                    "Design saved.\n" if wrote
                    else "No design was recorded, so none was saved.\n"
                )
            except Exception:  # noqa: BLE001
                pass
            for stream in (sys.stdout, sys.stderr):
                try:
                    stream.flush()
                except Exception:  # noqa: BLE001
                    pass
            # os._exit, not sys.exit. An optimizer call runs on a
            # ThreadPoolExecutor thread (mcp/slurm_wrapper.py:146-149),
            # those threads are not daemons, and the interpreter joins
            # them at shutdown. A normal exit would wait here for a call
            # the kill was meant to end: one such thread ran 3 h 27 m
            # past the abort that abandoned it (issue #772). os._exit
            # skips the join, so the exit code reaches the caller.
            os._exit(_SIGNAL_EXIT_BASE + signum)

    try:
        for sig in _SAVE_ON_SIGNALS:
            previous[sig] = signal.signal(sig, _handler)
    except (ValueError, OSError):
        # Not the main thread of the main interpreter, or a platform
        # without this signal. The run proceeds without the handler.
        for sig, handler in previous.items():
            signal.signal(sig, handler)
        yield
        return

    try:
        yield
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def _save_results(result, output: Path):
    """Save design results to output directory."""
    from agenticcre.sdk.result import SequenceProvenance

    # A run killed after an optimizer returned carries no sequence of its
    # own, and the design is already on disk in designs.jsonl. Read it
    # back rather than writing a result that reports nothing (#812).
    # A result that HAS a sequence never consults the file.
    recovered = None
    if not result.designed_sequence:
        recovered = _recovered_design(output)

    sequence = result.designed_sequence
    provenance = result.sequence_provenance
    if recovered is not None:
        sequence = recovered["sequence"]
        provenance = SequenceProvenance.RECOVERED

    # Save JSON result
    result_file = output / "design_result.json"
    payload = {
        "designed_sequence": sequence,
        # Where the sequence came from. Written next to the sequence
        # so a reader of this file cannot mistake a string scraped
        # from the agent's prose for a tool-derived design.
        "sequence_provenance": provenance,
        "target_celltype": result.target_celltype,
        "timepoint": result.timepoint,
        "scores": result.scores,
        "status": result.status,
        "success": result.success,
        "error_message": getattr(result, "error_message", None),
        "metadata": result.metadata,
    }
    if recovered is not None:
        # Name the run that produced it and the tool that returned it, so
        # the sequence can be traced without reading the session logs.
        payload["recovered_design"] = recovered
    with open(result_file, 'w') as f:
        json.dump(payload, f, indent=2, default=str)

    # Save sequence if available. The file carries the same FASTA header as
    # the exported FASTA. A reader who opens this file alone then sees where
    # the sequence came from. A bare sequence here looked the same whether a
    # tool or the agent's prose supplied it.
    if sequence:
        seq_file = output / "sequence.txt"
        if not seq_file.exists():
            text = (_recovered_fasta(result, recovered) if recovered is not None
                    else result.to_fasta())
            with open(seq_file, 'w') as f:
                f.write(text + "\n")

    # The SDK sets this field only for an optimization verified against the
    # imported cassette. The FASTA contains the modeled insert, even when
    # the input file also contained a plasmid backbone.
    cassette = result.metadata.get("optimized_cassette_sequence")
    if result.success and cassette:
        with (output / _CASSETTE_FASTA).open("x", encoding="ascii") as handle:
            handle.write(f"{_CASSETTE_HEADER}{cassette}\n")

    # Save summary
    summary_file = output / "summary.txt"
    with open(summary_file, 'w') as f:
        f.write(result.summary())


def _exit_missing_data(
    lead: str,
    action: str,
    error: str,
    artifact: Optional[str],
    fetch_command: Optional[str],
) -> "typer.Exit":
    """Print the "data not staged" message and return the Exit to raise.

    One shape for every command that needs a staged artifact: the lead line
    says no work ran, then the artifact and the fetch command come before the
    long original error. ``list-celltypes`` and ``predict`` both use it.
    """
    console.print(lead, style="yellow")
    console.print(action + "\n", markup=False)
    if artifact:
        console.print(f"Missing artifact: {artifact}", markup=False)
    if fetch_command:
        console.print(f"Stage it with:    {fetch_command}\n", markup=False)
    console.print(error, style="dim", markup=False)
    return typer.Exit(1)


def _require_csv_file(path: str) -> None:
    """Exit with a message that names ``path`` when it is not a readable file.

    A path that does not exist is a different condition from a file that
    exists and holds no rows. Callers run this first so the two never share a
    message.
    """
    target = Path(path)
    if target.is_file():
        return
    if target.is_dir():
        console.print(f"Not a file (it is a directory): {path}", style="red", markup=False)
    else:
        console.print(f"File not found: {path}", style="red", markup=False)
    raise typer.Exit(1)


@app.command()
def predict(
    sequence: str = typer.Argument(
        ...,
        help="DNA sequence to predict"
    ),
    organism: str = typer.Option(
        "zebrafish",
        "--organism", "-o",
        help="Target organism"
    ),
    timepoint: Optional[str] = typer.Option(
        # No literal default. "16hpf" is a Zebrahub label and the DanioCell
        # checkpoint carries no such string, so a hardcoded default would be
        # refused on one of the two checkpoints. Omitting the flag lets
        # decima_predict take the CONFIGURED checkpoint's own default stage.
        None,
        "--timepoint", "-t",
        help="Developmental stage for the target-vs-background split. "
             "Omit to use the configured checkpoint's default.",
    ),
    celltype: Optional[str] = typer.Option(
        None,
        "--celltype", "-c",
        help="Target cell type. Adds target/background means and log_gap "
             "to the result; --timepoint shapes that split.",
    ),
):
    """
    Predict activity for a DNA sequence.

    The stage vocabulary belongs to the configured checkpoint: Zebrahub spells
    stages '16hpf', DanioCell spells them as hpf ranges such as ' 14-21'. Run
    list-celltypes to read the vocabulary before passing --timepoint.

    Example:
        agenticcre predict ATCGATCGATCG... --celltype notochord
    """
    # Refuse before any model work. A 0 bp element still scores, because the
    # scaffold around it is scored, and the numbers look like a measurement of
    # the element. The model needs no minimum length: it places the element in
    # a fixed 524,288 bp window, so a 20 bp element is a valid input.
    sequence = sequence.strip()
    if not sequence:
        raise typer.BadParameter(
            "The sequence is empty. Pass at least one base, for example ACGT...",
            param_hint="SEQUENCE",
        )

    from agenticcre.sdk.client import AgenticCREClient

    if organism == "zebrafish":
        # Check the checkpoint first. Without it, the default timepoint cannot
        # be resolved and the user would read a timepoint error for what is a
        # setup gap.
        from agenticcre.data import paths as _paths

        try:
            _paths.require("decima_checkpoint")
        except _paths.MissingExternalDataError as exc:
            raise _exit_missing_data(
                "Required data is not staged on this machine, so no prediction ran.",
                "Complete setup before predicting activity.",
                str(exc),
                exc.artifact,
                exc.fetch_command,
            ) from exc

    console.print(f"[dim]Predicting activity for {len(sequence)} bp sequence...[/dim]")

    client = AgenticCREClient(organism=organism, verbose=False)
    result = client.predict(
        sequence,
        timepoint=timepoint,
        target_celltype=celltype,
    )

    if "error" in result:
        if result.get("fetch_command"):
            raise _exit_missing_data(
                "Required data is not staged on this machine, so no prediction ran.",
                "Complete setup before predicting activity.",
                result["error"],
                result.get("missing_artifact"),
                result["fetch_command"],
            )
        console.print(f"Error: {result['error']}", style="red", markup=False)
        raise typer.Exit(1)

    lines = [
        f"Mean: {result.get('mean', 'N/A'):.4f}",
        f"Max: {result.get('max', 'N/A'):.4f}",
        f"Min: {result.get('min', 'N/A'):.4f}",
    ]
    if "log_gap" in result:
        lines += [
            "",
            f"Target ({result.get('target_celltype')}): "
            f"{result.get('target_mean', float('nan')):.4f} "
            f"over {result.get('target_count')} heads",
            f"Background: {result.get('background_mean', float('nan')):.4f} "
            f"over {result.get('background_count')} heads",
            f"log_gap: {result['log_gap']:.4f}",
        ]
    # A score is meaningless without the construct it was measured on: this
    # project forbids comparing scores across scaffolds.
    if result.get("scaffold"):
        lines += [
            "",
            f"Scaffold: {result['scaffold']} "
            f"(minimal promoter {result.get('minimal_promoter_bp')} bp, "
            f"cargo {result.get('cargo_bp')} bp, "
            f"site {result.get('insertion_site')})",
        ]
    console.print(Panel(
        "\n".join(lines),
        title="[bold]Prediction Results[/bold]",
        border_style="cyan",
    ))


@app.command("list-celltypes")
def list_celltypes(
    organism: str = typer.Option(
        "zebrafish",
        "--organism", "-o",
        help="Target organism"
    ),
    timepoint: str = typer.Option(
        "16hpf",
        "--timepoint", "-t",
        help="Developmental timepoint"
    ),
):
    """
    List available cell types for a timepoint.

    Example:
        agenticcre list-celltypes --timepoint 24hpf
    """
    from agenticcre.sdk.client import AgenticCREClient

    console.print(f"[dim]Fetching cell types for {organism} at {timepoint}...[/dim]")

    client = AgenticCREClient(organism=organism, verbose=False)
    # The raw result, not the list: an error dict has no 'celltypes' key, so
    # `list_celltypes()` would flatten a missing checkpoint into [] and the
    # command would report a setup gap as an empty stage vocabulary (#690).
    result = client.list_celltypes_result(timepoint=timepoint)

    if "error" in result:
        if result.get("fetch_command"):
            raise _exit_missing_data(
                "Required data is not staged on this machine, so no cell-type lookup ran.",
                f"Complete setup before checking cell types at {timepoint}.",
                result["error"],
                result.get("missing_artifact"),
                result["fetch_command"],
            )
        console.print(f"Error: {result['error']}", style="red", markup=False)
        raise typer.Exit(1)

    celltypes = result.get("celltypes", [])
    if not celltypes:
        checkpoint = result.get("checkpoint") or "the configured checkpoint"
        console.print(
            f"The lookup ran: {checkpoint} lists no cell types at {timepoint}.",
            style="yellow",
            markup=False,
        )
        stages = result.get("stage_vocabulary")
        if stages:
            console.print(f"Available stages: {', '.join(stages)}", style="dim", markup=False)
        raise typer.Exit(1)

    console.print(f"\n[bold]Available cell types at {timepoint}:[/bold]\n")
    for ct in sorted(celltypes):
        console.print(f"  - {ct}")
    console.print(f"\n[dim]Total: {len(celltypes)} cell types[/dim]")


@app.command()
def watch(
    csv_path: str = typer.Argument(
        ...,
        help="Path to ISM optimization CSV file"
    ),
    poll_interval: float = typer.Option(
        1.5,
        "--poll-interval", "-p",
        help="Poll interval in seconds"
    ),
    metric: str = typer.Option(
        "simple",
        "--metric",
        help="Specificity metric to display: simple, log_gap, ratio"
    ),
    wait: bool = typer.Option(
        False,
        "--wait",
        help="Wait for a CSV that does not exist yet, for up to 300 s, "
             "instead of exiting at once. Use it when a run is still in the queue.",
    ),
):
    """
    Watch an ISM optimization CSV file with live visualization.

    The file must exist, or the command exits with an error. Pass --wait to
    watch a run that has not written its CSV yet. If the viewer reads no
    rounds within 300 s, the command reports the path and timeout and exits
    with status 1, with or without --wait.

    Shows a color-coded 200bp DNA sequence that evolves in real-time,
    with per-round mutation tracking, specificity trends, and convergence
    indicators.

    Examples:
        agenticcre watch results/optimization_history.csv
        agenticcre watch results/evolved_promoter.csv --metric log_gap
    """
    from .ism_viewer import ISMViewer

    if not wait:
        _require_csv_file(csv_path)

    print_banner()
    viewer = ISMViewer(csv_path, poll_interval=poll_interval, console=console, metric=metric)
    if not viewer.run_standalone():
        console.print(
            f"No data read from {csv_path} (initial timeout: {viewer.initial_timeout:g} s).",
            style="red",
            markup=False,
        )
        raise typer.Exit(1)


@app.command("ism-demo")
def ism_demo(
    csv_path: Optional[str] = typer.Option(
        None,
        "--csv",
        help="Path to ISM CSV for demo playback"
    ),
    speed: float = typer.Option(
        1.0,
        "--speed", "-s",
        help="Playback speed multiplier (2 = 2x faster, 0.5 = half speed)"
    ),
    metric: str = typer.Option(
        "simple",
        "--metric",
        help="Specificity metric to display: simple, log_gap, ratio"
    ),
):
    """
    Demo mode: replay an ISM optimization CSV with simulated streaming.

    Plays back optimization rounds one by one showing the DNA sequence
    evolving with color-coded mutations. Unmutated bases are dim white;
    mutated positions light up in their nucleotide color as the
    optimization progresses.

    The package ships data/demo/mhb/trajectory.csv and data/demo/adaxial/trajectory.csv.
    Without --csv, the demo looks for a local evolved_promoter_*.csv under
    results/ first, then replays the shipped MHB trajectory. A pip install puts
    those two files inside the package, so those repo-relative paths only name a
    real file in a source checkout; the examples below pass none of them to --csv.

    Examples:
        agenticcre ism-demo
        agenticcre ism-demo --speed 5 --metric log_gap
        agenticcre ism-demo --csv results/my-run/optimization_history.csv
    """
    import time as _time
    import glob

    from rich.live import Live

    from .ism_viewer import ISMViewer

    print_banner()

    if csv_path is None:
        candidates = glob.glob("results/**/evolved_promoter_*.csv", recursive=True)
        if candidates:
            csv_path = candidates[0]
        else:
            from .demo_data import shipped_demo_dir

            shipped_csv = shipped_demo_dir("mhb") / "trajectory.csv"
            if not shipped_csv.is_file():
                console.print(f"[red]This installation is missing its packaged demo data: {shipped_csv}[/red]")
                raise typer.Exit(1)
            csv_path = str(shipped_csv)
        console.print(f"[dim]Using: {csv_path}[/dim]")

    _require_csv_file(csv_path)

    viewer = ISMViewer(csv_path, console=console, metric=metric)

    # Read all data at once
    viewer.poll_once()
    all_rounds = list(viewer.state.rounds)

    if not all_rounds:
        console.print("[red]No data found in CSV.[/red]")
        raise typer.Exit(1)

    # Base delay per round: 0.5s at speed=1, scaled inversely
    base_delay = 0.5
    delay_per_round = base_delay / max(speed, 0.01)
    total_time = len(all_rounds) * delay_per_round

    console.print(f"[cyan]Replaying {len(all_rounds)} rounds[/cyan] "
                  f"[dim](speed: {speed}x, ~{total_time:.0f}s total)[/dim]")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")

    # Reset state and replay round by round, rebuilding mutated_positions
    viewer.state.rounds = []
    viewer.state.mutated_positions = set()

    with Live(viewer.render(), console=console, refresh_per_second=10) as live:
        try:
            for rnd in all_rounds:
                viewer.state.rounds.append(rnd)
                viewer.state.mutated_positions.add(rnd.position)
                live.update(viewer.render())
                _time.sleep(delay_per_round)
        except KeyboardInterrupt:
            console.print("\n[yellow]Demo stopped.[/yellow]")

    viewer._print_summary()


@app.command("stream")
def stream_design(
    prompt: Optional[str] = typer.Argument(
        None, help="First message. Leave it out to type one at startup."
    ),
    organism: str = typer.Option(
        "zebrafish", "--organism", "-o", rich_help_panel="Session", help="Target organism."
    ),
    show_reasoning: bool = typer.Option(
        True, "--show-reasoning/--no-reasoning", help="Show the reasoning panel."
    ),
    interactive: bool = typer.Option(
        True, "--interactive/--batch",
        help="Use --batch with a prompt to skip questions and follow-ups.",
    ),
    repl: bool = typer.Option(
        True, "--repl/--once",
        help="Use --once for one task with clarification questions.",
    ),
    model: Optional[str] = typer.Option(
        None, "--model", "-m", rich_help_panel="Model",
        help="Claude model (default claude-opus-4-7).",
    ),
    max_turns: int = typer.Option(
        50, "--max-turns", rich_help_panel="Session", help="Maximum agent turns per task."
    ),
    log_dir: Optional[Path] = typer.Option(
        None, "--log-dir", "-L", rich_help_panel="Session",
        help="Save reasoning and tool calls in a new session folder here.",
    ),
    execution_profile: str = typer.Option(
        "tool-only", "--execution-profile", rich_help_panel="Session",
        help="Choose tool-only or trusted-shell (unrestricted shell access).",
    ),
    auth: Optional[str] = typer.Option(
        None, "--auth", rich_help_panel="Credentials and gateway", help=_AUTH_HELP,
    ),
    base_url: Optional[str] = typer.Option(
        None, "--base-url", rich_help_panel="Credentials and gateway", help=_BASE_URL_HELP,
    ),
    auth_token: Optional[str] = typer.Option(
        None, "--auth-token", rich_help_panel="Credentials and gateway",
        help="SDK gateway auth token.",
    ),
    small_fast_model: Optional[str] = typer.Option(
        None, "--small-fast-model", rich_help_panel="Model", help="Gateway model for small tasks."
    ),
    role_agent_model: Optional[str] = typer.Option(
        None, "--role-agent-model", rich_help_panel="Model", help="Gateway model for role agents."
    ),
    effort: Optional[str] = typer.Option(
        None, "--effort", rich_help_panel="Model", help="Reasoning effort (default xhigh)."
    ),
    thinking: Optional[str] = typer.Option(
        None, "--thinking", rich_help_panel="Model", help="Choose adaptive or disabled."
    ),
    no_prompt_cache: bool = typer.Option(
        False, "--no-prompt-cache", rich_help_panel="Model",
        help="Disable prompt caching (DISABLE_PROMPT_CACHING=1) if the gateway rejects short prefixes.",
    ),
):
    """
    Start a live conversation with Claude. Charges may apply.

    Check your account with agenticcre auth status before sending a message.
    By default, the conversation stays open for follow-ups. Type quit to exit.

    Examples
        agenticcre stream
        agenticcre stream --once "Say hello in one sentence."
        agenticcre stream --batch "What is 2 + 2?"
    """
    import asyncio

    if prompt is None and not interactive:
        raise typer.BadParameter("--batch requires a prompt.", param_hint="PROMPT")
    if prompt is not None and not prompt.strip():
        raise typer.BadParameter("The prompt cannot be blank.", param_hint="PROMPT")
    repl = interactive and repl

    from .stream import StreamingUI

    from agenticcre.sdk.execution_profile import EXECUTION_PROFILES
    auth_mode = _parse_auth(auth)
    thinking_config = _parse_thinking(thinking)
    if execution_profile not in EXECUTION_PROFILES:
        raise typer.BadParameter(f"Choose one of {EXECUTION_PROFILES}", param_hint="--execution-profile")

    print_banner(compact=not interactive)

    ui = StreamingUI(
        console=console,
        show_reasoning=show_reasoning,
        interactive=interactive,
        layout=_UI_OPTS.get("layout", "auto"),
    )

    try:
        result = asyncio.run(
            ui.run_agent(
                prompt=prompt,
                organism=organism,
                model=model,
                max_turns=max_turns,
                log_dir=str(log_dir) if log_dir else None,
                repl=repl,
                execution_profile=execution_profile,
                base_url=base_url,
                auth_token=auth_token,
                auth_mode=auth_mode,
                small_fast_model=small_fast_model,
                role_agent_model=role_agent_model,
                disable_prompt_caching=no_prompt_cache,
                **_reasoning_overrides(effort, thinking_config),
            )
        )
    except AuthResolutionError as exc:
        raise typer.BadParameter(str(exc), param_hint="--auth") from exc
    if not repl and not (prompt is None and result is None):
        _exit_for_result(result)


@app.command("seeds-demo")
def seeds_demo(
    results_dir: Optional[str] = typer.Argument(
        None,
        help="Directory containing seed subdirs with trajectory.csv (auto-discovers)",
    ),
    csv_paths: Optional[List[str]] = typer.Option(
        None,
        "--csv",
        help="Explicit CSV path (repeat for multiple seeds)",
    ),
    speed: float = typer.Option(
        5.0,
        "--speed", "-s",
        help="Playback speed multiplier (2 = 2x faster, 0.5 = half speed)",
    ),
    metric: str = typer.Option(
        "simple",
        "--metric",
        help="Specificity metric: simple, log_gap, ratio",
    ),
    lock_round: int = typer.Option(
        10,
        "--lock-round",
        help="Round at which best seed is locked in as full-render lead",
    ),
):
    """
    Multi-seed ISM demo: replay N parallel seed trajectories simultaneously.

    Shows all seeds in compact mode until one reaches --lock-round, then
    expands the best-scoring seed to full render while others stay compact.
    Demonstrates the lead-lock-at-round-N behaviour.

    The package ships data/demo/adaxial/trajectory.csv and data/demo/mhb/trajectory.csv.
    Omit both the directory and --csv to replay the trajectories in the
    packaged data/demo directory. A pip install puts those files inside the
    package, so those repo-relative paths only name a real file in a source
    checkout; the examples below pass none of them on the command line.

    The command checks every --csv path before playback and reports the
    first missing path or directory with exit status 1. If no CSV contains
    rounds, it lists the CSV paths and exits with status 1.

    Examples:
        agenticcre seeds-demo
        agenticcre seeds-demo --speed 20 --metric log_gap
        agenticcre seeds-demo results/seed-exploration-log-gap-adaxial_cell --speed 20
    """
    import time as _time

    from rich.live import Live
    from rich.console import Group

    from .ism_viewer import ISMViewer
    from .stream import LEAD_LOCK_ROUND

    print_banner()

    # --- Collect CSV paths ---
    csv_files: List[str] = list(csv_paths or [])
    for csv_file in csv_files:
        _require_csv_file(csv_file)

    if not csv_files:
        from agenticcre.data import paths

        base = Path(results_dir) if results_dir is not None else paths.repo_path("data", "demo")
        # Walk one level of subdirectories, collect trajectory.csv
        found = sorted(base.glob("*/trajectory.csv"))
        if not found:
            found = sorted(base.glob("**/trajectory.csv"))
        if not found:
            if results_dir is None:
                console.print(f"[red]This installation is missing its packaged demo data: {base}[/red]")
            else:
                if base.exists():
                    reason = f"No CSV files found in {base}."
                else:
                    reason = f"Directory not found: {base}."
                console.print(
                    f"{reason} Provide a directory or --csv paths.",
                    style="red",
                    markup=False,
                )
            raise typer.Exit(1)
        if results_dir is None:
            console.print(f"[dim]Using: {base}[/dim]")
        csv_files = [str(p) for p in found]

    console.print(f"[cyan]Found {len(csv_files)} seed CSV(s)[/cyan]\n")

    # --- Build ISMViewer per seed ---
    viewers: Dict[str, ISMViewer] = {}
    for i, p in enumerate(csv_files):
        # Use the parent dir name (e.g. "random_seed0") as label
        label = Path(p).parent.name or f"Seed {i}"
        v = ISMViewer(p, console=console, metric=metric,
                      label=label, compact=True)
        v.poll_once()
        viewers[label] = v

    if not any(len(v.state.rounds) > 0 for v in viewers.values()):
        console.print(
            f"No data found in CSV files: {', '.join(csv_files)}",
            style="red",
            markup=False,
        )
        raise typer.Exit(1)

    # --- Collect max rounds across all seeds ---
    max_rounds = max(len(v.state.rounds) for v in viewers.values())

    # Save full state then reset for replay
    all_rounds: Dict[str, list] = {}
    all_positions: Dict[str, list] = {}
    for label, v in viewers.items():
        all_rounds[label] = list(v.state.rounds)
        all_positions[label] = [r.position for r in v.state.rounds]
        v.state.rounds = []
        v.state.mutated_positions = set()

    base_delay = 0.3  # seconds per round at speed=1
    delay = base_delay / max(speed, 0.01)
    _lock_round = lock_round  # allow CLI override independent of module constant

    console.print(
        f"[dim]Replaying {max_rounds} rounds across {len(viewers)} seeds | "
        f"speed {speed}x | lock-in at round {_lock_round} | Ctrl+C to stop[/dim]\n"
    )

    # Lead tracking (mirrors StreamingUI._render_ism_viewers logic)
    lead_label: Optional[str] = None

    def _spec(v: ISMViewer) -> float:
        if not v.state.rounds:
            return -999.0
        try:
            return float(v.state.rounds[-1].specificity)
        except Exception:
            return -999.0

    def _render_all() -> Group:
        nonlocal lead_label
        # Lock-in logic
        if lead_label is None:
            mature = [(lbl, v) for lbl, v in viewers.items()
                      if len(v.state.rounds) >= _lock_round]
            if mature:
                lead_label = max(mature, key=lambda lv: _spec(lv[1]))[0]
                console.log(f"[bold green]Lead locked: {lead_label}[/bold green]")

        parts = []
        for lbl, v in viewers.items():
            if lead_label is None or lbl != lead_label:
                parts.append(v.render_compact())
            else:
                parts.append(v.render())
        return Group(*parts)

    with Live(_render_all(), console=console, refresh_per_second=10) as live:
        try:
            for round_idx in range(max_rounds):
                # Advance each seed one round (if it has that round)
                for label, v in viewers.items():
                    if round_idx < len(all_rounds[label]):
                        rnd = all_rounds[label][round_idx]
                        v.state.rounds.append(rnd)
                        v.state.mutated_positions.add(rnd.position)
                live.update(_render_all())
                _time.sleep(delay)
        except KeyboardInterrupt:
            console.print("\n[yellow]Demo stopped.[/yellow]")

    # Final summary per seed
    console.print("\n[bold]Final specificity per seed:[/bold]")
    scored = [(lbl, _spec(v)) for lbl, v in viewers.items()]
    scored.sort(key=lambda x: x[1], reverse=True)
    for rank, (lbl, spec) in enumerate(scored, 1):
        star = " [bold green]← LEAD[/bold green]" if lbl == lead_label else ""
        console.print(f"  {rank}. [cyan]{lbl}[/cyan]  spec={spec:.4f}{star}")


@app.command()
def review(
    session_dir: Path = typer.Argument(
        ...,
        exists=True, file_okay=False, dir_okay=True, readable=True,
        help="Session directory (the one containing observation_log.jsonl "
             "and {role}_observation_log.jsonl files).",
    ),
    role: Optional[str] = typer.Option(
        None, "--role", "-r",
        help="Restrict to a single role (e.g. biologist, ai-ml-scientist, "
             "comp-biologist). Default: all roles found.",
    ),
    fmt: str = typer.Option(
        "both", "--format", "-f",
        help="Output format: md, csv, or both.",
    ),
    include_bash: bool = typer.Option(
        False, "--include-bash",
        help="Include file-I/O calls (Bash/Read/Write/Edit) in the review. "
             "Off by default — biologists shouldn't grade plumbing.",
    ),
):
    """Generate biologist-gradable reasoning reports from a session.

    Produces three artifacts in ``session_dir``:

    * ``{role}_reasoning_review.md`` — one section per gradable tool
      call with a 4-axis Likert rubric block to fill in.
    * ``reasoning_summary.md`` — run-level coverage stats and gaps.
    * ``reasoning_grading.csv`` — same data, spreadsheet form, for
      inter-rater aggregation later.
    """
    from .review import review_session

    try:
        result = review_session(
            session_dir,
            roles=[role] if role else None,
            fmt=fmt,
            include_file_io=include_bash,
        )
    except (FileNotFoundError, ValueError) as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1)

    console.print(f"[green]✓[/green] Review artifacts written to {result['session_dir']}")
    for role_name, n in result["per_role_counts"].items():
        console.print(f"  [cyan]{role_name}[/cyan]: {n} gradable tool calls")
    console.print("\nWritten:")
    for p in result["written"]:
        console.print(f"  {p}")


@app.command()
def replay(
    session_dir: Optional[Path] = typer.Argument(
        None,
        exists=True, file_okay=False, dir_okay=True, readable=True,
        help="Folder with observation_log.jsonl. Omit to watch the bundled recording.",
    ),
    length_seconds: Optional[float] = typer.Option(
        None, "--length-seconds", "-l",
        help="Playback duration in seconds (bundled 8, saved session 300).",
    ),
    ism_budget: float = typer.Option(
        0.65, "--ism-budget", min=0, max=1,
        rich_help_panel="Saved sessions",
        help="Fraction spent on the recorded trajectory.",
    ),
    include_bash: bool = typer.Option(
        False, "--include-bash", rich_help_panel="Saved sessions",
        help="Include shell and file events.",
    ),
    curate: bool = typer.Option(
        True, "--curate/--no-curate", rich_help_panel="Saved sessions",
        help="Limit playback to key decisions.",
    ),
    pause_intro: float = typer.Option(
        3.0, "--pause-intro", min=0, rich_help_panel="Saved sessions",
        help="Intro duration in seconds.",
    ),
    pause_outro: float = typer.Option(
        4.0, "--pause-outro", min=0, rich_help_panel="Saved sessions",
        help="Closing duration in seconds.",
    ),
):
    """Replay a bundled recording or a saved session offline.

    Run agenticcre replay for a short preview. Supply a session directory
    to play its event log, recorded trajectory and reports where available.
    Session options apply only when a directory is supplied.
    """
    from .replay import ReplayConfig, run_replay

    if length_seconds is not None and (not math.isfinite(length_seconds) or length_seconds <= 0):
        raise typer.BadParameter("Choose a positive duration.", param_hint="--length-seconds")
    for flag, value in (("--pause-intro", pause_intro), ("--pause-outro", pause_outro),
                        ("--ism-budget", ism_budget)):
        if not math.isfinite(value):
            raise typer.BadParameter("Choose a finite value.", param_hint=flag)
    print_banner()
    if session_dir is None:
        from .demo_data import shipped_demo_dir
        from .playback import play_recording
        from .replay import load_metadata, parse_ism_csv, rows_to_ism_rounds

        directory = shipped_demo_dir("mhb")
        recording = directory / "trajectory.csv"
        console.print("[agcre.accent]Offline replay[/] · Recorded results · No model charges")
        if not recording.is_file():
            console.print(f"This installation is missing its packaged demo data: {recording}", markup=False)
            raise typer.Exit(1)
        metadata = load_metadata(directory)
        label = f"{metadata.get('target_celltype', 'MHB')} @ {metadata.get('timepoint', 'unknown')}"
        try:
            play_recording(
                console, rows_to_ism_rounds(parse_ism_csv(recording)), label,
                seconds=length_seconds or 8.0, layout=_UI_OPTS["layout"],
            )
        except ValueError as exc:
            console.print(f"Cannot play {recording}: {exc}", markup=False)
            raise typer.Exit(1)
        return

    cfg = ReplayConfig(
        session_dir=session_dir,
        length_seconds=length_seconds or 300.0,
        layout=_UI_OPTS["layout"],
        ism_budget_fraction=ism_budget,
        include_file_io=include_bash,
        curate=curate,
        pause_intro=pause_intro,
        pause_outro=pause_outro,
    )
    try:
        run_replay(cfg, console=console)
    except FileNotFoundError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1)


@app.command()
def version():
    """Show the version, running Python, and offline recording files."""
    from .installation import print_installation

    console.print(f"[bold]AgenticCRE[/bold] v{__version__}")
    print_installation(console, details=True)


class _GuideGroup(TyperGroup):
    """Keep Typer’s eager help and usage-error hints, with a shorter root guide."""

    def get_help(self, ctx):
        if ctx.params.get("help_all"):
            return super().get_help(ctx)
        from .startup import print_guide

        output = make_console(no_color=ctx.params.get("no_color"))
        with output.capture() as guide:
            _banner.print_startup_banner(
                output, quiet=ctx.params.get("quiet", False), big=ctx.params.get("big", False),
            )
            print_guide(output, help_page=True)
        return guide.get().rstrip()


@app.callback(
    invoke_without_command=True, cls=_GuideGroup,
    context_settings={"help_option_names": ["--help", "-h"]},
)
def main(
    ctx: typer.Context,
    help_all: bool = typer.Option(False, "--help-all", help="List every command"),
    version: bool = typer.Option(
        False,
        "--version", "-V",
        help="Show version and exit"
    ),
    quiet: bool = typer.Option(
        False,
        "--quiet", is_eager=True,
        help="Render the compact one-line startup banner"
    ),
    big: bool = typer.Option(
        False,
        "--big", is_eager=True,
        help="Show the AGENTIC CRE wordmark even in redirected output"
    ),
    no_color: bool = typer.Option(
        False,
        "--no-color", is_eager=True,
        help="Disable colored output (also honors the NO_COLOR env var)"
    ),
    layout: str = typer.Option(
        "auto",
        "--layout",
        help="Display mode for streams and playback: auto, adaptive, dashboard or calm."
    ),
):
    """
    AgenticCRE - Agentic toolkit for cis-regulatory element design.

    Use 'agenticcre design' to start designing regulatory elements.
    """
    global console

    # Record banner-variant preferences for print_banner() to read.
    _UI_OPTS["quiet"] = quiet
    _UI_OPTS["big"] = big

    # Record streaming-layout preference for StreamingUI to read.
    layout = (layout or "auto").lower()
    if layout not in {"dashboard", "adaptive", "calm", "auto"}:
        console.print(
            f"[red]Error: invalid --layout '{layout}'. "
            "Choose one of: dashboard, adaptive, calm, auto.[/red]"
        )
        raise typer.Exit(2)
    _UI_OPTS["layout"] = layout

    # Rebuild the shared console with color disabled when requested via the
    # flag or the NO_COLOR environment variable. make_console() already
    # honors NO_COLOR on its own, but rebuilding here keeps the module-level
    # `console` (used by every subcommand) consistent with the flag.
    disable_color = no_color or bool(os.environ.get("NO_COLOR"))
    _UI_OPTS["no_color"] = disable_color
    if disable_color or console.no_color:
        console = make_console(no_color=disable_color)

    if version:
        console.print(f"[bold]AgenticCRE[/bold] v{__version__}")
        raise typer.Exit()

    if help_all:
        # Let Typer enumerate the registered commands, including nested groups.
        typer.echo(ctx.get_help(), color=ctx.color)
        raise typer.Exit()

    if ctx.invoked_subcommand is None:
        from .installation import print_installation
        from .startup import print_guide

        print_banner()
        print_guide(console)
        console.print()
        print_installation(console)


# Register `agenticcre fetch-data` (manifest-driven external-data downloader).
from agenticcre.cli.fetch_data import register as _register_fetch_data  # noqa: E402
from agenticcre.cli.auth import register as _register_auth  # noqa: E402
_register_fetch_data(app)
_register_auth(app)


def cli():
    """Keep SDK permission notices readable without changing any permission rules."""
    # Only format the known advisory for whole-tool allow rules. Preserve
    # stronger warnings (including bypassPermissions), new SDK messages and
    # verbose diagnostics verbatim. Don't import the SDK just to print help.
    with warnings.catch_warnings():
        original = warnings.showwarning

        def show_warning(message, category, filename, lineno, file=None, line=None):
            prefix = "can_use_tool will not be invoked for: "
            if (category.__module__ == "claude_agent_sdk.types"
                    and category.__name__ == "CanUseToolShadowedWarning"
                    and str(message).startswith(prefix) and "--verbose" not in sys.argv and "-v" not in sys.argv):
                tools, separator, _ = str(message)[len(prefix):].partition(". An allowed_tools entry ")
                if separator and tools:
                    print(
                        "Claude SDK warning · These tools skip the permission callback because they are "
                        f"pre-approved: {tools}. Settings can pre-approve other tools.",
                        file=file or sys.stderr,
                    )
                    return
            original(message, category, filename, lineno, file=file, line=line)

        warnings.showwarning = show_warning
        app()


if __name__ == "__main__":
    cli()
