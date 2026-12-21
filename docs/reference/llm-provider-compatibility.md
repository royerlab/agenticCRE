# Check an LLM provider

The ordinary AgenticCRE installation uses Claude through the Claude Agent SDK.
Run `agenticcre auth login` to sign in through the browser or follow the
[README instructions](../../README.md#set-up-access-to-the-language-model)
to set an Anthropic Console API key.

## Configure a gateway for design or stream

For an alternative provider, use a gateway that implements the Anthropic Messages API and serves the model alias you want. The gateway authenticates to the upstream model provider. Ask your administrator which aliases and network connection to use and whether your gateway requires its own token. A laptop must be able to reach that endpoint.

A bare OpenAI or Gemini API key does not configure the SDK transport.
Both `agenticcre design` and `agenticcre stream` support `--base-url` for the
gateway URL, `--model` for the gateway alias and `--auth-token` for a gateway
credential if required. Use `--small-fast-model` and `--role-agent-model` to
select separate aliases for small tasks and role agents. Add `--no-prompt-cache`
if the gateway rejects short cached prompts. A configured gateway takes
precedence over a bearer token and a stored claude.ai or Console login, and
conflicts with `--auth api-key`.

## Run the one-tool check

From a source checkout, activate the Python environment where you installed AgenticCRE.

The check measures the **installed** package, not the checkout you run it from. It
re-executes itself with `python -I`, which ignores `PYTHONPATH`, so a worktree shadow
does not apply to the part that builds the agent. To test a branch, install that branch
into the environment the check will run in. If the installed package is an older tree,
the check fails at construction with a `TypeError` about an unexpected keyword argument,
which looks like a provider problem and is not one.

Confirm which tree the check will use before you read its result:

```bash
python -I -c "import agenticcre; print(agenticcre.__file__)"
```

The following diagnostic runs on Linux or macOS and makes live model requests.
Each invocation offers one tool, `pareto_rank`, and three fixed numeric records. It
exits successfully only when the agent calls the handler once and reports its four
expected results. The diagnostic gives the SDK an isolated home directory and passes
only the gateway configuration it needs. The MCP tool receives no gateway token.

```bash
export AGENTICCRE_GATEWAY_URL='https://your-gateway.example'
# Only if your gateway requires a token, enter the gateway-issued credential:
# printf 'Gateway token (input hidden): ' >&2
# IFS= read -rs AGENTICCRE_GATEWAY_TOKEN
# printf '\n' >&2
# export AGENTICCRE_GATEWAY_TOKEN

python scripts/validation/check_llm_provider.py --model openai/gpt-5
python scripts/validation/check_llm_provider.py --model openai/gpt-5.4-mini
python scripts/validation/check_llm_provider.py --model gemini/gemini-2.5-flash --no-prompt-cache
```

Replace the example URL with your gateway's base URL. The model strings above are
aliases served by the gateway used for this check. An entry in its model catalog
confirms that a route is advertised. The check exercises tool dispatch and the return
of its result to the model.

## Check the standard CLI connection

The variables above belong to the diagnostic script. For the ordinary CLI, Claude
Code uses `ANTHROPIC_BASE_URL` for routing, and `agenticcre design --model`
selects the alias. In a fresh terminal, first set the diagnostic gateway variables as
above. The following one-turn check asks the standard CLI to reply `READY`. It
saves the response to a temporary directory. Use the placeholder only on gateways
whose administrator confirms that individual users do not need a token.

```bash
(
    unset ANTHROPIC_API_KEY CLAUDE_CODE_OAUTH_TOKEN
    work_dir=$(mktemp -d)
    export CLAUDE_CONFIG_DIR="$work_dir/claude"
    export ANTHROPIC_BASE_URL="$AGENTICCRE_GATEWAY_URL"
    export ANTHROPIC_AUTH_TOKEN="${AGENTICCRE_GATEWAY_TOKEN:-unused}"
    export ANTHROPIC_SMALL_FAST_MODEL=openai/gpt-5.4-mini
    agenticcre design 'Provider connection check. Reply with the single word READY. Do not call tools or perform a design.' \
        --model openai/gpt-5.4-mini --no-ui --max-turns 1 \
        --execution direct --execution-profile tool-only --output "$work_dir/result"
)
```

This CLI check returned `READY` in one turn. The separate one-tool check above
verifies tool dispatch. [Claude Code gateway configuration](https://code.claude.com/docs/en/llm-gateway)

When you pass `--base-url` or export `ANTHROPIC_BASE_URL`, `agenticcre` withdraws
`ANTHROPIC_API_KEY` and `CLAUDE_CODE_OAUTH_TOKEN` from the Claude CLI process.
It uses an empty configuration directory to isolate the login in `~/.claude`
unless you explicitly export `CLAUDE_CONFIG_DIR`.
On both `design` and `stream`, `--no-prompt-cache` disables prompt caching just
like the diagnostic script's flag of the same name.

## Results on December 3, 2026

| Requested gateway alias | Observed behavior |
|---|---|
| `openai/gpt-5` | Called the tool once and returned all four expected values in two turns. |
| `openai/gpt-5.4-mini` | Same result in two runs and a replay with the script above. |
| `gemini/gemini-2.5-flash` | Same result in two runs and a replay with prompt caching disabled. With caching enabled the gateway rejected the 252-token cached prefix because the reported minimum was 1,024 tokens. |
| `ollama/qwen2.5-coder:32b` | Answered in one turn without invoking the tool. One of four reported fields matched the expected result. |
| `ollama/gpt-oss:20b` | Answered across two turns without invoking the tool or returning the expected answer. |

## Results on December 21, 2026

Repeated on revision `b2fe9c2b` against a LiteLLM 1.114.2 proxy bound to the loopback
interface, serving the Anthropic Messages API in front of OpenAI. The check script was
not edited; its SHA-256 matches the one in the December 3 record. Each requested alias
was mapped to a dated upstream snapshot, so the responding model is pinned.

| Requested gateway alias | Upstream snapshot | Observed behavior |
|---|---|---|
| `openai/gpt-5.4-mini` | `gpt-5.4-mini-2026-03-17` | Called the tool once and returned all four expected values in two turns. Same on a repeat. |
| `openai/gpt-5.4` | `gpt-5.4-2026-03-05` | Same result in two runs. |

A direct Anthropic Messages request to the proxy, with one tool and no agent, returned
HTTP 200 with `stop_reason: tool_use` and the correct tool name and input. That separates
gateway translation from agent behavior.

Prompt caching was left at the default for all four runs and none was rejected. The
December 3 record's Gemini caching failure is a property of that gateway, not of the
route. [Validation record](../validation/provider-smoke-2026-12-21.json)

### Check that a role agent, not the orchestrator, calls the tool

`scripts/validation/check_llm_provider_delegation.py` extends the one-tool check to
delegation. It runs twice on every invocation: once with a role agent bound, and once
with none, so the second run is a control. A pass needs the MCP call attributed to the
spawned sub-agent in both `agent_role` and `agent_id`. If the two runs produce the same
attribution, the check reports that it is not measuring delegation rather than passing.

```bash
python scripts/validation/check_llm_provider_delegation.py --model openai/gpt-5.4-mini
```

On December 21, `openai/gpt-5.4-mini` and `openai/gpt-5.4` each passed twice, with the
control distinguishable every time. The sub-agent called the tool and its result reached
the final answer.

**`tools` is the base set; `allowed_tools` only filters it.** `ClaudeAgentOptions.tools`
becomes `--tools` on the CLI, and an empty list sends `--tools ""`. `allowed_tools`
becomes `--allowedTools`, which narrows that base set and never adds to it. An
orchestrator given `tools=[]` has no `Task` tool and cannot delegate, which looks exactly
like a model that declined to. Put `Task` in the base set before concluding anything
about a provider's delegation behaviour.

A tool goes missing from an agent's kit in three ways, and all three are silent: the name
matches no registered tool, the name is narrowed away by `allowed_tools`, or the name was
never in the base set. Before reporting that a model did not call a tool, rule out all
three. The delegation check records `base_tool_set_requested`, which separates the third
from a model that declined; no field distinguishes the first two.

### Check that the tool ceiling fires

`scripts/validation/check_mcp_tool_ceiling.py` runs one MCP tool that sleeps 25 seconds,
twice. The abort run sets both ceiling keys below the sleep and must be cut off; it runs
first, because a ceiling that never fires and a ceiling set correctly look identical from
outside. The survive run sets both above the sleep and must complete.

```bash
python scripts/validation/check_mcp_tool_ceiling.py --model openai/gpt-5.4-mini
```

Set **both** keys every time. The effective ceiling is the minimum of
`CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT` and `MCP_TOOL_TIMEOUT`, so moving one while the other
keeps its default measures the minimum rather than the key you moved.

**Both keys are milliseconds.** `6000` is 6 seconds. The shipped defaults are
`14400000 ms = 4.00 h` on the idle key and `100000000 ms = 27.78 h` on the hard key, so
4.00 h effective.

### The bundled CLI must accept the effort level

`pyproject.toml` pins `claude-agent-sdk==0.2.165`, which bundles Claude Code 2.1.294.
On `claude-agent-sdk` 0.1.45, which bundles Claude Code 2.1.63, the check fails before any
model request with:

```
error: option '--effort <level>' argument 'xhigh' is invalid. It must be one of: low, medium, high, max
```

`AgenticCREAgent` defaults `effort` to `xhigh`, and 2.1.63 does not accept that level. This
is not a provider or gateway fault: it fails the same way against the first-party endpoint,
and both bundled CLIs reply through a gateway in a direct one-turn run. Setting `effort` to
`high` makes the same check pass on 0.1.45. Keep the SDK on the pinned version, or point
`AGENTICCRE_CLAUDE_BIN` at a newer CLI.

The test used the agent's `run_once` loop, Claude Agent SDK 0.2.165 and its bundled
Claude Code 2.1.294, with a diagnostic prompt and specialist delegation disabled.
Full scientific workflows and specialist delegation require separate validation.
Model names here are gateway aliases. Google documents that its public
`gemini-2.5-flash` alias began routing to `gemini-3.5-flash-lite` on December 1.
The gateway exposed the responding alias. The upstream snapshot was unavailable. [Validation record](../validation/provider-smoke-2026-12-03.json) · [Google's model changelog](https://aistudio.google.com/docs/changelog)
