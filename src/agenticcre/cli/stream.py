"""
Agent streaming bridge — connects AgenticCREAgent to Rich terminal display.

Processes SDK messages (ThinkingBlock, TextBlock, ToolUseBlock, ResultMessage)
and routes them to the appropriate Rich display components. Detects ISM
optimization CSV paths from tool outputs and automatically starts the
ISM viewer.

Usage:
    from agenticcre.cli.stream import StreamingUI

    ui = StreamingUI(show_reasoning=True, interactive=True)
    await ui.run_agent(prompt="Design a muscle enhancer", organism="zebrafish")
"""

import asyncio
import json
import threading
import time
from typing import Any, Dict, List, Optional

from rich.console import Console, Group
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.rule import Rule
from rich.text import Text

from agenticcre.hooks import _strip_mcp_prefix
from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION


# Risk tier styling
RISK_STYLES = {
    "HIGH": ("bold red", "red"),
    "MEDIUM": ("bold yellow", "yellow"),
    "LOW": ("bold green", "green"),
}


class ToolEvent:
    """A tool call event for display."""

    def __init__(self, tool_name: str, tool_input: Dict[str, Any]):
        self.tool_name = tool_name
        self.bare_name = _strip_mcp_prefix(tool_name)
        self.tool_input = tool_input
        self.risk_tier = TOOL_RISK_CLASSIFICATION.get(self.bare_name, "LOW")
        self.status = "running"  # running, success, failure
        self.start_time = time.time()
        self.end_time: Optional[float] = None
        self.result_summary: Optional[str] = None

    @property
    def elapsed(self) -> float:
        end = self.end_time or time.time()
        return end - self.start_time

    @property
    def elapsed_str(self) -> str:
        s = self.elapsed
        if s < 60:
            return f"{s:.1f}s"
        return f"{int(s // 60)}m {int(s % 60)}s"


class StreamingUI:
    """
    Streaming terminal UI for AgenticCRE agent.

    Connects the AgenticCREAgent message stream to Rich display components:
    - Reasoning panel (extended thinking)
    - Tool call stream with risk tier colors
    - ISM optimization viewer (auto-detected)
    - Interactive question handler
    """

    def __init__(
        self,
        console: Optional[Console] = None,
        show_reasoning: bool = True,
        interactive: bool = True,
    ):
        self.console = console or Console()
        self.show_reasoning = show_reasoning
        self.interactive = interactive

        # Display state (updated by message processing)
        self._reasoning_text: List[str] = []
        self._agent_text: str = ""
        self._tool_events: List[ToolEvent] = []
        self._pending_tools: Dict[str, ToolEvent] = {}  # tool_use_id -> ToolEvent
        self._cost_usd: float = 0.0
        self._num_turns: int = 0
        # Multi-viewer support: label -> ISMViewer
        self._ism_viewers: Dict[str, Any] = {}
        self._ism_lead_label: Optional[str] = None  # label of seed shown in full render
        self._done = False
        self._lock = threading.Lock()

    async def run_agent(
        self,
        prompt: str,
        organism: str = "zebrafish",
        model: Optional[str] = None,
        max_turns: int = 50,
    ):
        """Run the agent with streaming UI."""
        from agenticcre.agent import AgenticCREAgent

        self.console.print(
            Panel(
                Text(f"Goal: {prompt}", style="bold white"),
                title="[bold cyan]AgenticCRE[/bold cyan]",
                border_style="cyan",
            )
        )

        agent = AgenticCREAgent(
            organism=organism,
            model=model or "claude-sonnet-4-5",
            verbose=False,
            max_turns=max_turns,
        )

        options = agent._build_options(prompt)

        # Import SDK query
        from claude_agent_sdk import (
            AssistantMessage,
            ResultMessage,
            TextBlock,
            ThinkingBlock,
            ToolResultBlock,
            ToolUseBlock,
            query,
        )

        with Live(
            self._render(),
            console=self.console,
            refresh_per_second=4,
            transient=False,
        ) as live:
            try:
                async for msg in query(prompt=prompt, options=options):
                    agent._messages.append(msg)
                    agent._process_message(msg)

                    # Process for UI display
                    self._process_ui_message(msg)

                    # Check for ISM CSV in tool results
                    self._check_for_ism_csv(msg)

                    # Handle AskUserQuestion
                    if self._should_handle_question(msg):
                        live.stop()
                        answer = self._handle_question(msg)
                        live.start()
                        # The SDK handles the answer routing

                    # Poll all active ISM viewers
                    for viewer in self._ism_viewers.values():
                        viewer.poll_once()

                    with self._lock:
                        live.update(self._render())

            except KeyboardInterrupt:
                self.console.print("\n[yellow]Agent stopped by user.[/yellow]")

        # Final result
        result = agent.get_design_result()
        self._print_final_result(result)

    def _process_ui_message(self, msg: Any) -> None:
        """Process a message for UI display."""
        from claude_agent_sdk import (
            AssistantMessage,
            ResultMessage,
            TextBlock,
            ThinkingBlock,
            ToolResultBlock,
            ToolUseBlock,
        )

        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, ThinkingBlock):
                    with self._lock:
                        self._reasoning_text.append(block.thinking)

                elif isinstance(block, TextBlock):
                    with self._lock:
                        self._agent_text = block.text

                elif isinstance(block, ToolUseBlock):
                    event = ToolEvent(block.name, block.input)
                    with self._lock:
                        self._tool_events.append(event)
                        self._pending_tools[block.id] = event

                elif isinstance(block, ToolResultBlock):
                    with self._lock:
                        tool_id = getattr(block, "tool_use_id", None)
                        if tool_id and tool_id in self._pending_tools:
                            event = self._pending_tools.pop(tool_id)
                            event.end_time = time.time()
                            is_error = getattr(block, "is_error", False)
                            event.status = "failure" if is_error else "success"

                            # Try to extract a brief summary
                            content = getattr(block, "content", "")
                            if isinstance(content, str) and len(content) > 100:
                                event.result_summary = content[:97] + "..."
                            elif isinstance(content, str):
                                event.result_summary = content

        elif isinstance(msg, ResultMessage):
            with self._lock:
                self._cost_usd = getattr(msg, "total_cost_usd", 0) or 0
                self._num_turns = getattr(msg, "num_turns", 0) or 0
                self._done = True

    def _check_for_ism_csv(self, msg: Any) -> None:
        """Check tool results for ISM optimization CSV paths.

        Handles two cases:
        - Single tool (decima_optimize): result has "output_csv" string → one viewer labelled "ISM"
        - Multi-seed tool (decima_optimize_seeds): result has "csv_paths" list → N viewers labelled "Seed 0", "Seed 1", ...
        """
        from claude_agent_sdk import AssistantMessage, ToolResultBlock

        if not isinstance(msg, AssistantMessage):
            return

        for block in msg.content:
            if not isinstance(block, ToolResultBlock):
                continue

            content = getattr(block, "content", "")
            if not isinstance(content, str):
                continue

            try:
                data = json.loads(content)
            except (json.JSONDecodeError, TypeError):
                continue

            if not isinstance(data, dict):
                continue

            from agenticcre.cli.ism_viewer import ISMViewer

            # Case 1: multi-seed result with csv_paths list
            if "csv_paths" in data:
                csv_paths = data["csv_paths"]
                if isinstance(csv_paths, list):
                    for i, csv_path in enumerate(csv_paths):
                        if not csv_path:
                            continue
                        label = f"Seed {i}"
                        if label not in self._ism_viewers:
                            self._ism_viewers[label] = ISMViewer(
                                csv_path,
                                poll_interval=2.0,
                                label=label,
                                compact=True,
                                initial_timeout=300.0,
                                stale_timeout=60.0,
                            )
                    # Reset lead label so best seed is recomputed each render cycle
                    self._ism_lead_label = None

            # Case 2: single-seed result with output_csv string
            elif "output_csv" in data:
                csv_path = data["output_csv"]
                if csv_path and "ISM" not in self._ism_viewers:
                    self._ism_viewers["ISM"] = ISMViewer(
                        csv_path,
                        poll_interval=2.0,
                        label="",
                        compact=False,
                        initial_timeout=300.0,
                        stale_timeout=60.0,
                    )
                    self._ism_lead_label = "ISM"

    def _should_handle_question(self, msg: Any) -> bool:
        """Check if message contains an AskUserQuestion tool use."""
        from claude_agent_sdk import AssistantMessage, ToolUseBlock

        if not isinstance(msg, AssistantMessage):
            return False

        for block in msg.content:
            if isinstance(block, ToolUseBlock) and block.name == "AskUserQuestion":
                return True
        return False

    def _handle_question(self, msg: Any) -> str:
        """Handle an AskUserQuestion by prompting the user."""
        from claude_agent_sdk import AssistantMessage, ToolUseBlock

        for block in msg.content:
            if isinstance(block, ToolUseBlock) and block.name == "AskUserQuestion":
                question = block.input.get("question", "The agent has a question:")
                self.console.print()
                self.console.print(
                    Panel(
                        Text(question, style="bold"),
                        title="[bold yellow]Agent Question[/bold yellow]",
                        border_style="yellow",
                        padding=(1, 2),
                    )
                )
                answer = Prompt.ask("[yellow]Your answer[/yellow]", console=self.console)
                self.console.print()
                return answer

        return ""

    def _render(self) -> Group:
        """Render the complete streaming UI."""
        components = []

        with self._lock:
            # Reasoning panel
            if self.show_reasoning and self._reasoning_text:
                # Show last reasoning block, truncated
                latest = self._reasoning_text[-1]
                if len(latest) > 500:
                    latest = "..." + latest[-497:]

                components.append(
                    Panel(
                        Text(latest, style="dim italic"),
                        title="[bold]Reasoning[/bold]",
                        border_style="cyan",
                        padding=(0, 1),
                    )
                )

            # Tool events stream
            if self._tool_events:
                components.append(self._render_tool_stream())

            # ISM viewer(s)
            if self._ism_viewers:
                components.extend(self._render_ism_viewers())

            # Agent text output
            if self._agent_text:
                # Show last 300 chars of agent text
                text = self._agent_text
                if len(text) > 300:
                    text = "..." + text[-297:]
                components.append(
                    Panel(
                        Markdown(text),
                        title="[bold]Agent Output[/bold]",
                        border_style="green",
                        padding=(0, 1),
                    )
                )

            # Status footer
            if self._done:
                footer = Text()
                footer.append(f"Done  ", style="bold green")
                footer.append(f"Turns: {self._num_turns}  ", style="dim")
                footer.append(f"Cost: ${self._cost_usd:.4f}", style="dim")
                components.append(footer)
            elif self._tool_events:
                running = [e for e in self._tool_events if e.status == "running"]
                if running:
                    footer = Text()
                    footer.append(f"Running: {running[-1].bare_name} ({running[-1].elapsed_str})", style="yellow")
                    components.append(footer)

        if not components:
            components.append(Text("[dim]Waiting for agent response...[/dim]"))

        return Group(*components)

    def _render_ism_viewers(self) -> List[Any]:
        """Render ISM viewer(s): best seed in full, others compact.

        For a single viewer: return full render (unchanged behavior).
        For multiple viewers: pick the highest-specificity seed as lead (shown full),
        render all others with render_compact().
        """
        from rich.console import Group as RichGroup

        viewers = self._ism_viewers

        if len(viewers) == 1:
            # Single viewer — return full render regardless of compact setting
            only = next(iter(viewers.values()))
            if only.state.rounds:
                return [only.render()]
            else:
                return []

        # Multi-viewer: pick lead = highest current specificity
        def _current_spec(v) -> float:
            if not v.state.rounds:
                return -999.0
            r = v.state.rounds[-1]
            import math
            try:
                if v.metric == "log_gap":
                    return math.log(r.target_mean + 0.01) - math.log(r.background_mean + 0.01)
                elif v.metric == "ratio":
                    return r.target_mean / (r.background_mean + 0.01)
                return r.target_mean - r.background_mean
            except Exception:
                return -999.0

        # Recompute lead each render cycle
        labels_with_data = [lbl for lbl, v in viewers.items() if v.state.rounds]
        if labels_with_data:
            self._ism_lead_label = max(labels_with_data, key=lambda lbl: _current_spec(viewers[lbl]))

        components: List[Any] = []
        for label, viewer in viewers.items():
            if label == self._ism_lead_label:
                if viewer.state.rounds:
                    components.append(viewer.render())
            else:
                components.append(viewer.render_compact())

        return components

    def _render_tool_stream(self) -> Panel:
        """Render the tool call event stream."""
        from rich.table import Table

        table = Table.grid(padding=(0, 2))
        table.add_column("status", width=2)
        table.add_column("tool", width=25)
        table.add_column("risk", width=8)
        table.add_column("time", width=8, justify="right")
        table.add_column("detail", ratio=1)

        # Show last 8 events
        for event in self._tool_events[-8:]:
            # Status icon
            if event.status == "running":
                icon = Text("⣾", style="bold cyan")
            elif event.status == "success":
                icon = Text("✓", style="bold green")
            else:
                icon = Text("✗", style="bold red")

            # Tool name
            tool_text = Text(event.bare_name, style="bold white")

            # Risk tier
            risk_style, _ = RISK_STYLES.get(event.risk_tier, ("dim", "dim"))
            risk_text = Text(event.risk_tier, style=risk_style)

            # Elapsed time
            time_text = Text(event.elapsed_str, style="dim")

            # Detail: brief input summary
            detail = Text()
            if event.bare_name in ("decima_optimize", "similarity_optimize"):
                target = event.tool_input.get("target_celltype", "?")
                detail.append(f"target={target}", style="dim")
            elif event.bare_name == "decima_optimize_seeds":
                n_seeds = event.tool_input.get("n_seeds", len(event.tool_input.get("seeds", [])) or 3)
                target = event.tool_input.get("target_celltype", "?")
                detail.append(f"{n_seeds} seeds, target={target}", style="dim")
            elif event.bare_name == "decima_predict":
                seq = event.tool_input.get("sequence", "")
                detail.append(f"seq={seq[:20]}...", style="dim") if seq else None
            elif event.result_summary:
                detail.append(event.result_summary[:40], style="dim")

            table.add_row(icon, tool_text, risk_text, time_text, detail)

        return Panel(
            table,
            title="[bold]Tool Calls[/bold]",
            border_style="blue",
            padding=(0, 1),
        )

    def _print_final_result(self, result) -> None:
        """Print the final design result."""
        self.console.print()
        self.console.print(Rule("[bold]Result[/bold]", style="green"))

        if result.designed_sequence:
            self.console.print(f"[bold]Status:[/bold] {result.status}")
            self.console.print(f"[bold]Sequence:[/bold] ({len(result.designed_sequence)} bp)")

            # Color-coded sequence display
            from agenticcre.cli.ism_viewer import BASE_COLORS
            seq_text = Text()
            for i, base in enumerate(result.designed_sequence):
                color = BASE_COLORS.get(base.upper(), "white")
                seq_text.append(base, style=color)
                if (i + 1) % 60 == 0:
                    seq_text.append("\n")
            self.console.print(seq_text)

            if result.scores:
                self.console.print()
                for key, val in result.scores.items():
                    if isinstance(val, float):
                        self.console.print(f"  {key}: [cyan]{val:.4f}[/cyan]")
                    else:
                        self.console.print(f"  {key}: [cyan]{val}[/cyan]")
        else:
            self.console.print(f"[bold]Status:[/bold] {result.status}")
            self.console.print("[dim]No designed sequence extracted.[/dim]")

        self.console.print()
