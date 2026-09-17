# Security policy

## What this document covers, and what it does not

This document covers two things: how to handle credentials in this repository, and how to report
a vulnerability in it. That is its whole scope.

It is not the project's position on safety. Three other documents hold the rest, and a reader
looking for any of them should go there rather than inferring an answer from this file:

| Question | Document |
|---|---|
| What the software is for, where its predictions hold, and what its output does not show | [docs/responsible-use.md](docs/responsible-use.md) |
| What the repository records about the live zebrafish work, and what it does not | [docs/animal-ethics.md](docs/animal-ethics.md) |
| What a live agent run is permitted to do on the host machine | [README.md](README.md), section "Security: what a live run grants" |

The third of those is the one most often assumed to live here. It does not. A live agent run
receives an unsandboxed shell on the machine you start it from, and this document implements no
control over that. Read the README section before the first live command.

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

The wrong example above carries a placeholder rather than a key-shaped string, so a secret
scanner does not flag this file and a reader cannot mistake it for a real credential.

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

Commit a template and ignore the filled-in file. Commit `configs/config.template.yaml` and add
`configs/config.yaml` to `.gitignore`. Document the copy step in the README.

## Data

Single-cell and imaging data in this project may be unpublished, and some of it belongs to
collaborators.

- Every `data/` subdirectory is in `.gitignore`.
- Keep data outside the repository where you can. Use a symlink: `ln -s /path/to/data data/raw`.
- Record the source of each dataset in `docs/reference/DATA.md` without committing the data.

The zebrafish checkpoint and eight zebrafish data artifacts are lab-internal and have no public
source. `README.md`, section "Model weights and access", holds the detail.

## Pre-commit hooks

```bash
pip install pre-commit
pre-commit install
```

To add secret scanning, put the `Yelp/detect-secrets` hook in `.pre-commit-config.yaml`.

## CI and CD

Store keys as GitHub repository secrets. Never print a key into CI output. Rotate a key whenever
the CI configuration changes.

## Reporting a vulnerability

Do not open a public issue.

**Security contact: not yet set. A maintainer must fill this in.** Until it is filled in, report
privately to a maintainer through whatever channel you already use to reach them.

Include the description, the steps to reproduce, the impact, and a suggested fix if you have one.

## Further reading

- [GitHub: removing sensitive data](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository)
- [OWASP secrets-management cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Anthropic security best practices](https://docs.anthropic.com/claude/docs/security-best-practices)

---

Last reviewed 2026-09-17.
