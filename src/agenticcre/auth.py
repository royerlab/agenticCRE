"""Resolve the credential an SDK run will bill without making a model request."""

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Dict, List, Mapping, Optional, Tuple


AUTH_ENV_VAR = "AGENTICCRE_AUTH"
AUTH_MODES = ("auto", "login", "api-key")
API_KEY_ENV_VAR = "ANTHROPIC_API_KEY"
TOKEN_ENV_VARS = ("ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN")
CLAUDE_AI_LOGIN = "claude.ai login"
CONSOLE_LOGIN = "Claude Console login"

# What the caller reads when nothing resolves. The macOS text covers a scrubbed
# environment, where USER alone decides the result (issue #752).
NO_CREDENTIAL_MESSAGE = "No credential was found. Run agenticcre auth login or set ANTHROPIC_API_KEY."
MACOS_MISSING_USER_MESSAGE = (
    "No credential was found, and USER is unset. "
    "On macOS the bundled Claude CLI reads the stored login by USER. "
    "Set USER to your account name. "
    "Then run the command again."
)
# The same advice for --auth login, which is reached with ANTHROPIC_API_KEY
# set. A key is a credential, so "No credential was found" would be false
# there: the README recommends --auth login for batch work, and this
# repository's SLURM scripts export the key.
MACOS_MISSING_USER_LOGIN_MESSAGE = (
    "No stored login was found, and USER is unset. "
    "On macOS the bundled Claude CLI reads the stored login by USER. "
    "Set USER to your account name. "
    "Then run the command again."
)
USER_ENV_VAR = "USER"

# Settings sources the run's CLI subprocess loads. Empty means none (issue #733).
# A credential helper is a settings key, so the probe and the run must share this value.
RUN_SETTING_SOURCES: Tuple[str, ...] = ()

# The root option that carries RUN_SETTING_SOURCES to the CLI.
SETTING_SOURCES_FLAG = "--setting-sources"


def cli_setting_sources_args() -> List[str]:
    """Root option that makes a CLI call load the same settings as the run."""
    return [SETTING_SOURCES_FLAG, ",".join(RUN_SETTING_SOURCES)]


def find_claude_cli() -> Optional[str]:
    """Honor an explicit override; otherwise use the SDK's bundled CLI.

    Passing a PATH executable to the SDK replaces its tested bundled build.
    Leaving ``cli_path`` unset lets the SDK select that build itself.
    """
    override = os.environ.get("AGENTICCRE_CLAUDE_BIN")
    if override:
        if os.path.isfile(override) and os.access(override, os.X_OK):
            return override
        raise FileNotFoundError("AGENTICCRE_CLAUDE_BIN must name an executable file")
    return None


def resolve_claude_binary(cli_path: Optional[str] = None) -> Optional[str]:
    """Locate the executable the SDK would use, including its bundled default."""
    selected = cli_path or find_claude_cli()
    if selected:
        return selected

    try:
        import claude_agent_sdk
    except ImportError:
        return None
    bundled = Path(claude_agent_sdk.__file__).parent / "_bundled" / (
        "claude.exe" if os.name == "nt" else "claude"
    )
    return str(bundled) if bundled.is_file() else None


def _run_probe(
    binary: str, setting_args: list, env: Optional[Mapping[str, str]], timeout: float,
) -> subprocess.CompletedProcess:
    """Ask the CLI for its auth report."""
    return subprocess.run(
        [binary, *setting_args, "auth", "status", "--json"], env=env,
        capture_output=True, text=True, timeout=timeout, check=False,
    )


def _rejected_the_option(completed: subprocess.CompletedProcess) -> bool:
    """Say whether the CLI refused the settings-sources option it was given.

    Measured on CLI 2.1.352: the binary prints ``error: unknown option
    '--setting-sources'`` on stderr and writes nothing to stdout.
    """
    if (completed.stdout or "").strip():
        return False
    stderr = (completed.stderr or "").lower()
    return "unknown option" in stderr and SETTING_SOURCES_FLAG.lstrip("-") in stderr


@dataclass(frozen=True)
class CliAuthStatus:
    logged_in: bool
    auth_method: str
    api_key_source: Optional[str]


def probe_cli_auth(
    binary: str, *, env: Optional[Mapping[str, str]] = None, timeout: float = 15.0,
    as_run: bool = True,
) -> Optional[CliAuthStatus]:
    """Keep only the non-personal fields of the CLI's local auth report.

    By default the probe loads the settings sources the run loads. The option goes
    before ``auth``: the ``status`` subcommand rejects it (issue #738). Pass
    ``as_run=False`` to report the bare CLI with its own default settings.
    """
    setting_args = cli_setting_sources_args() if as_run else []
    try:
        completed = _run_probe(binary, setting_args, env, timeout)
        if setting_args and _rejected_the_option(completed):
            # A binary older than the pinned one does not know the option. Ask it
            # again without, so the report names the credential the operator has
            # rather than claiming there is none.
            completed = _run_probe(binary, [], env, timeout)
        # Exit 1 with valid JSON means the CLI found no credential.
        payload = json.loads(completed.stdout or "")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    method = payload.get("authMethod")
    source = payload.get("apiKeySource")
    return CliAuthStatus(
        logged_in=payload.get("loggedIn") is True,
        auth_method=method if isinstance(method, str) else "",
        api_key_source=source if isinstance(source, str) else None,
    )


_login_cache: Dict[Tuple[str, str], Optional[str]] = {}
_probe_lock = Lock()


def reset_auth_probe_cache() -> None:
    with _probe_lock:
        _login_cache.clear()


def stored_login(binary: str) -> Optional[str]:
    """Name the login stored for this binary, or None. Cached per (binary, CLAUDE_CONFIG_DIR)."""
    key = (binary, os.environ.get("CLAUDE_CONFIG_DIR", ""))
    with _probe_lock:
        if key not in _login_cache:
            env = os.environ.copy()
            for name in (API_KEY_ENV_VAR, *TOKEN_ENV_VARS, "ANTHROPIC_BASE_URL"):
                env.pop(name, None)
            status = probe_cli_auth(binary, env=env)
            if status and status.auth_method == "claude.ai":
                _login_cache[key] = CLAUDE_AI_LOGIN
            elif status and status.auth_method == "api_key" and "managed key" in (status.api_key_source or "").lower():
                _login_cache[key] = CONSOLE_LOGIN
            else:
                _login_cache[key] = None
        return _login_cache[key]


@dataclass(frozen=True)
class AuthResolution:
    requested: str
    credential: str
    source: Optional[str]
    withdraw_api_key: bool
    message: str


class AuthResolutionError(RuntimeError):
    """An explicitly requested credential cannot be used for this run."""


def resolve_mode(explicit: Optional[str], env: Optional[Mapping[str, str]] = None) -> str:
    if env is None:
        env = os.environ
    mode = explicit if explicit is not None else env.get(AUTH_ENV_VAR, "auto")
    if mode not in AUTH_MODES:
        raise ValueError(f"Choose one of {', '.join(AUTH_MODES)} for --auth or {AUTH_ENV_VAR}.")
    return mode


def resolve_auth(
    mode: str, *, gateway_configured: bool,
    env: Optional[Mapping[str, str]] = None, binary: Optional[str] = None,
    cli_path: Optional[str] = None,
) -> AuthResolution:
    """Prefer a configured gateway, then a bearer token, a stored login, and finally a metered key."""
    if env is None:
        env = os.environ
    mode = resolve_mode(mode, env)
    if gateway_configured:
        if mode == "api-key":
            raise AuthResolutionError(
                "A gateway run cannot bill ANTHROPIC_API_KEY. Use --auth auto for the gateway "
                "or omit --base-url and unset ANTHROPIC_BASE_URL to bill the key."
            )
        return AuthResolution(
            mode, "gateway", "gateway", False,
            "This run goes to the configured gateway. Anthropic credentials are withdrawn "
            "from the Claude CLI process for this run.",
        )

    for var in TOKEN_ENV_VARS:
        if not env.get(var, "").strip():
            continue
        if mode == "login":
            raise AuthResolutionError(
                f"{var} outranks a stored login: the Claude CLI reports authMethod=oauth_token. "
                f"Unset {var} (or drop --auth-token) to run on the login."
            )
        if mode == "api-key":
            raise AuthResolutionError(
                f"{var} outranks ANTHROPIC_API_KEY: the Claude CLI reports authMethod=oauth_token. "
                f"Unset {var} to bill the key."
            )
        return AuthResolution(
            mode, "auth-token", var, False,
            f"This run bills the bearer token in {var}, not a stored login and not ANTHROPIC_API_KEY. "
            f"Unset {var} to run on a stored login.",
        )

    key_set = bool(env.get(API_KEY_ENV_VAR, "").strip())
    if mode != "api-key":
        # Probe the binary this run will actually spawn: the benchmark harness
        # pins one with --cli-path, and the bundled build can report a
        # different login (or be missing) on that machine.
        binary = binary or resolve_claude_binary(cli_path)
        login = stored_login(binary) if binary else None
        if login:
            message = f"This run bills your {login}"
            if login == CONSOLE_LOGIN:
                message += " (the managed key stored by agenticcre auth login --console)"
            if key_set:
                message += (
                    ". ANTHROPIC_API_KEY is set; this run withdraws it from the Claude CLI process. "
                    "Use --auth api-key to bill it instead."
                )
            else:
                message += ". For metered billing, set ANTHROPIC_API_KEY and pass --auth api-key."
            return AuthResolution(mode, "login", login, key_set, message)
        if mode == "login":
            if _macos_without_user(env):
                raise AuthResolutionError(MACOS_MISSING_USER_LOGIN_MESSAGE)
            raise AuthResolutionError("No claude.ai or Claude Console login found. Run agenticcre auth login to sign in.")

    if key_set:
        return AuthResolution(
            mode, "api-key", API_KEY_ENV_VAR, False,
            "This run bills ANTHROPIC_API_KEY. Run agenticcre auth login to use a Claude subscription instead.",
        )
    if mode == "api-key":
        raise AuthResolutionError(
            "ANTHROPIC_API_KEY is missing. Set the key and run export ANTHROPIC_API_KEY before retrying."
        )
    # Advising a login on macOS cannot help, because the login is already
    # stored. The bundled CLI reads it by USER (issue #752).
    if _macos_without_user(env):
        return AuthResolution(mode, "none", None, False, MACOS_MISSING_USER_MESSAGE)
    return AuthResolution(mode, "none", None, False, NO_CREDENTIAL_MESSAGE)


def _macos_without_user(env: Mapping[str, str]) -> bool:
    """Report whether this is macOS with no USER name to read the login by.

    Two returns of :func:`resolve_auth` ask this, so the condition lives in one
    place. A blank name counts as unset.
    """
    return sys.platform == "darwin" and not env.get(USER_ENV_VAR, "").strip()


def auth_metadata(resolution: AuthResolution) -> Dict[str, str]:
    return {
        "requested": resolution.requested,
        "credential": resolution.credential,
        "source": resolution.source or "",
    }
