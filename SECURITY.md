# Security Policy

## Reporting a Vulnerability

If you believe you have found a security vulnerability, please do not open a
public issue. Responsibly disclose it by contacting
[security@biohub.org](mailto:security@biohub.org).

Include enough detail to reproduce and assess the issue, but do not include
sensitive information beyond what is necessary. The security team will
coordinate triage and next steps with the project maintainers.

## What this document covers, and what it does not

The sections below cover credentials, external data and the permissions granted to live runs.

It is not the project's position on safety. Two other documents hold the rest, and a reader
looking for either of them should go there rather than inferring an answer from this file:

| Question | Document |
|---|---|
| What the software is for, where its predictions hold, and what its output does not show | [docs/responsible-use.md](docs/responsible-use.md) |
| What a live agent run is permitted to do on the host machine | [README.md](README.md), section "Security: what a live run grants" |

The SDK defaults to a tool-only profile that excludes general shell and filesystem tools
from the model's inventory. An explicit trusted-shell profile restores unrestricted access.
Neither profile is an OS sandbox for registered scientific tools. Read the README section
for the exact permissions and limitations before the first live command.

## Credentials

**Never commit an API key.**

### Keep keys in the environment

```bash
# Add to ~/.bashrc or ~/.bash_profile (~/.zshrc on macOS)
export ANTHROPIC_API_KEY=your_key_here
export OPENAI_API_KEY=your_key_here

# Reload
source ~/.bashrc
```

### Never hard-code a key

```python
# Wrong: the key is in the source file.
api_key = "<paste-key-here>"

# Right: the key stays in the environment.
import os
api_key = os.environ.get("ANTHROPIC_API_KEY")
```

The wrong example above carries an inert placeholder. A secret scanner therefore leaves this
file alone, and a reader cannot mistake the example for a real credential.

### Check before you commit

```bash
# Staged files only
git diff --cached | grep -E "sk-(ant-)?[A-Za-z0-9]"

# Whole tree, excluding this file, which contains the patterns themselves
grep -rI "sk-ant-" . --exclude-dir=.git --exclude=SECURITY.md
```

Exclude `SECURITY.md` from the second command. Without the exclusion it matches the search
patterns printed above and reports a hit that is not a key.

### Patterns `.gitignore` already covers

- `.env` and `.env.*`
- `*.key`, `*.pem`, `*.crt`
- `secrets/` and `credentials/`
- Any file matching `*_secrets.{yaml,yml,json}`
- The data directories, which may hold unpublished data

### If a key reaches the history

Do these in order.

1. Rotate the key first, before anything else. Anthropic:
   https://console.anthropic.com/settings/keys OpenAI: https://platform.openai.com/api-keys
2. Remove it from the history with `git filter-repo --path-match 'path/to/file' --invert-paths`,
   or with BFG Repo-Cleaner.
3. Force-push only if the commit already reached the remote. A force push rewrites history for
   every collaborator.
4. Tell the collaborators to pull the rewritten history.

### Project configuration

Commit a template and ignore the filled-in file. For example, `configs/paths.example.yaml` is
tracked and `configs/paths.yaml` is in `.gitignore`. Document the copy step in the README.

## Data

Single-cell and imaging data in this project may be unpublished, and some of it belongs to
collaborators.

- Four `data/` subdirectories are in `.gitignore`: `data/raw/`, `data/processed/`,
  `data/profiles/` and `data/similarities/` (`.gitignore`). No other `data/` path is ignored, and
  other files under `data/` are tracked (`git ls-files data/`). Put new data in one of those
  four directories, or add the path to `.gitignore` before the first commit. Do not assume a
  `data/` path is ignored because of where it sits.
- Keep data outside the repository where you can. Use a symlink: `ln -s /path/to/data data/raw`.
- Record the source of each dataset in `docs/reference/DATA.md` without committing the data.

Eight zebrafish data artifacts are lab-internal. `src/agenticcre/data/data_manifest.yaml`
records a planned Zenodo deposition for each one and no record identifier yet: every `doi` field
reads `TBD`. The zebrafish checkpoint is published separately at
[Zenodo version 23699899](https://zenodo.org/records/23699899). The manifest pins
the best-validation file and publisher MD5. Verify the staged file with
`agenticcre fetch-data --check -a daniodecima_checkpoint`; the previous version used
the same filename for different bytes. Publication of weights does not publish the
eight discovery datasets. See `README.md`, section "Model weights and access".

## Pre-commit hooks

```bash
pip install pre-commit
pre-commit install
```

To add secret scanning, put the `Yelp/detect-secrets` hook in `.pre-commit-config.yaml`.

## CI and CD

Store keys as GitHub repository secrets. Never print a key into CI output. Rotate a key whenever
the CI configuration changes.

## Further reading

- [GitHub: removing sensitive data](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository)
- [OWASP secrets-management cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Anthropic security best practices](https://docs.anthropic.com/claude/docs/security-best-practices)

---

Reporting instructions updated November 30, 2026. Checkpoint provenance was reviewed November 14, 2026. Other sections retain their September 17, 2026 review date.
