"""Local credential inspection and interactive Claude login."""

import os
import subprocess
from typing import Optional
from urllib.parse import urlsplit

import typer

from agenticcre.auth import (
    API_KEY_ENV_VAR, AuthResolutionError, probe_cli_auth, resolve_auth, resolve_claude_binary, resolve_mode,
)


auth_app = typer.Typer(add_completion=False, help="Inspect and choose the credential a run will bill.")


def register(app: typer.Typer) -> None:
    app.add_typer(auth_app, name="auth", help="Inspect and choose the credential a run will bill.")


def _require_binary() -> str:
    try:
        binary = resolve_claude_binary()
    except FileNotFoundError as exc:
        # An override that is set but unusable is a different problem from an
        # override that is absent; saying "set it" would send the caller in a circle.
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from exc
    if not binary:
        typer.echo("No Claude CLI could be found. Set AGENTICCRE_CLAUDE_BIN to its executable path.", err=True)
        raise typer.Exit(1)
    return binary


@auth_app.command()
def status() -> None:
    """Show which credential a run will bill without making a model request.

    Exit 0 when a credential resolves, 1 when none does.
    """
    binary = _require_binary()
    typer.echo(f"Claude CLI: {binary}")
    base_url = os.environ.get("ANTHROPIC_BASE_URL", "").strip()
    if base_url:
        from agenticcre.agent import _redact_base_url

        # Gateway query strings can contain credentials too.
        try:
            gateway = urlsplit(_redact_base_url(base_url))
        except ValueError:
            typer.echo("Invalid ANTHROPIC_BASE_URL.", err=True)
            raise typer.Exit(1)
        if gateway.netloc:
            typer.echo(f"Gateway: {gateway._replace(query='', fragment='').geturl()}")

    try:
        resolution = resolve_auth(resolve_mode(None), gateway_configured=bool(base_url), binary=binary)
    except (AuthResolutionError, ValueError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)

    typer.echo(resolution.message)
    if resolution.withdraw_api_key:
        bare = probe_cli_auth(binary, as_run=False)
        if bare and bare.auth_method:
            source = f" from {bare.api_key_source}" if bare.api_key_source else ""
            variable = "that variable" if bare.api_key_source == API_KEY_ENV_VAR else API_KEY_ENV_VAR
            typer.echo(
                f"The Claude CLI on its own reports authMethod={bare.auth_method}{source}; "
                f"this run withdraws {variable} from its process."
            )
        else:
            typer.echo("The Claude CLI on its own did not report an authentication method.")
    if resolution.credential == "none":
        raise typer.Exit(1)


@auth_app.command()
def login(
    console: bool = typer.Option(False, "--console", help="Sign in with Claude Console."),
    claudeai: bool = typer.Option(False, "--claudeai", help="Sign in with claude.ai (default)."),
    sso: bool = typer.Option(False, "--sso", help="Use single sign-on."),
    email: Optional[str] = typer.Option(None, "--email", help="Preselect the sign-in email."),
) -> None:
    """Sign in to the same credential store the SDK-bundled CLI reads for agenticcre design."""
    if console and claudeai:
        raise typer.BadParameter("Choose either --console or --claudeai.")
    binary = _require_binary()
    flags = []
    if console:
        flags.append("--console")
    if claudeai:
        flags.append("--claudeai")
    if sso:
        flags.append("--sso")
    if email is not None:
        flags.extend(["--email", email])
    completed = subprocess.run([binary, "auth", "login", *flags], check=False)
    raise typer.Exit(completed.returncode)
