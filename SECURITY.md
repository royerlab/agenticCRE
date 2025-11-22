# Security Policy

## API Key Security

**⚠️ CRITICAL: Never commit API keys to version control**

### Best Practices

1. **Environment Variables (Recommended)**
   ```bash
   # Add to ~/.bashrc or ~/.bash_profile
   export ANTHROPIC_API_KEY=your_key_here
   export OPENAI_API_KEY=your_key_here

   # Reload
   source ~/.bashrc
   ```

2. **Never Hardcode Keys**
   ```python
   # ❌ NEVER DO THIS
   api_key = "sk-ant-api03-..."

   # ✅ ALWAYS DO THIS
   import os
   api_key = os.environ.get("ANTHROPIC_API_KEY")
   ```

3. **Check Before Committing**
   ```bash
   # Verify no keys in staged files
   git diff --cached | grep -E "(sk-|sk-ant-)"

   # Check entire repo
   grep -r "sk-ant-" . --exclude-dir=.git
   ```

### Protected Patterns (.gitignore)

The following patterns are automatically ignored:
- `.env` and `.env.*` files
- `*.key`, `*.pem`, `*.crt` files
- `secrets/` and `credentials/` directories
- Any file matching `*_secrets.{yaml,yml,json}`
- Data directories that may contain sensitive information

### What to Do if a Key is Committed

**If you accidentally commit an API key:**

1. **Immediately rotate the key**
   - Anthropic: https://console.anthropic.com/settings/keys
   - OpenAI: https://platform.openai.com/api-keys

2. **Remove from git history**
   ```bash
   # Using git-filter-repo (recommended)
   git filter-repo --path-match 'path/to/file' --invert-paths

   # Or BFG Repo-Cleaner
   bfg --replace-text passwords.txt
   ```

3. **Force push (if already pushed)**
   ```bash
   git push origin main --force
   ```
   **⚠️ Warning:** Force push affects all collaborators

4. **Notify collaborators** to pull the cleaned history

### Secure Configuration

For project-specific configurations:

1. **Use template files**
   ```bash
   # Commit template
   configs/config.template.yaml

   # Ignore actual config
   configs/config.yaml  # In .gitignore
   ```

2. **Document setup in README**
   ```markdown
   ## Setup
   1. Copy `config.template.yaml` to `config.yaml`
   2. Fill in your API keys
   3. Never commit `config.yaml`
   ```

### Data Security

**Single-cell data and biological data may contain sensitive information:**

- All `data/` subdirectories are in `.gitignore`
- Store data outside the repo when possible
- Use symbolic links if needed: `ln -s /path/to/data data/raw`
- Document data sources in README without including actual data

### Reporting Security Issues

If you discover a security vulnerability:

1. **Do NOT open a public issue**
2. Email: [security contact to be added]
3. Include:
   - Description of vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if any)

### Pre-commit Hooks

We recommend using pre-commit hooks to prevent accidental commits:

```bash
# Install pre-commit
pip install pre-commit
pre-commit install

# Add detect-secrets hook
# Edit .pre-commit-config.yaml to include:
# - repo: https://github.com/Yelp/detect-secrets
#   rev: v1.4.0
#   hooks:
#   - id: detect-secrets
```

### CI/CD Security

When setting up CI/CD:

1. **Use GitHub Secrets** for API keys
2. **Never log API keys** in CI output
3. **Use repository secrets**, not environment variables in YAML
4. **Rotate keys** if CI configuration changes

### Additional Resources

- [GitHub: Removing sensitive data](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository)
- [OWASP: Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Anthropic Security Best Practices](https://docs.anthropic.com/claude/docs/security-best-practices)

---

**Last Updated:** November 17, 2025
