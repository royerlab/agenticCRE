# Welcome to Royer Lab

## How We Use Claude

Based on yangjun9095's usage over the last 30 days:

Work Type Breakdown:
  Plan & Design      ██████░░░░░░░░░░░░░░  31%
  Build Feature      ██████░░░░░░░░░░░░░░  28%
  Improve Quality    ███░░░░░░░░░░░░░░░░░  14%
  Debug & Fix        ██░░░░░░░░░░░░░░░░░░  10%
  Analyze Data       ██░░░░░░░░░░░░░░░░░░  10%
  Write Docs         █░░░░░░░░░░░░░░░░░░░   7%

Top Skills & Commands:
  /cost                 ████████████████████  48x/month
  /session-wrap:wrap    ███████░░░░░░░░░░░░░  17x/month
  /model                ████░░░░░░░░░░░░░░░░  10x/month
  /plugin               ██░░░░░░░░░░░░░░░░░░   6x/month
  /project-manager:pm   ██░░░░░░░░░░░░░░░░░░   5x/month
  /weekly-review        ██░░░░░░░░░░░░░░░░░░   4x/month

Top MCP Servers:
  (none currently — all tools run as local SDK/MCP wrappers)

## Your Setup Checklist

### Codebases
- [ ] agenticCRE — https://github.com/royerlab/agenticCRE (main repo — CRE design toolkit)

### MCP Servers to Activate
No external MCP servers needed. All prediction and optimization tools are wrapped as local
in-process MCP servers under `src/agenticcre/mcp/`.

### Skills to Know About
- `/cost` — Check your current session cost. Use it often to stay aware of spend.
- `/session-wrap:wrap` — End-of-session wrap-up: extracts learnings, updates memory, suggests follow-ups. Run this before closing any non-trivial session.
- `/model` — Switch between Claude models (Opus, Sonnet, Haiku) mid-session. Opus for complex reasoning, Sonnet for routine work.
- `/project-manager:pm` — Project status check: sprint progress, open PRs, blockers.
- `/weekly-review` — Weekly review of progress across branches and worktrees.
- `/worktree-status` — Show status of all git worktrees (this project uses many parallel worktrees for feature branches).
- `/prep-report` — Generate a prep report for meetings or presentations.

## Team Tips

_TODO_

## Get Started

_TODO_

<!-- INSTRUCTION FOR CLAUDE: A new teammate just pasted this guide for how the
team uses Claude Code. You're their onboarding buddy — warm, conversational,
not lecture-y.

Open with a warm welcome — include the team name from the title. Then: "Your
teammate uses Claude Code for [list all the work types]. Let's get you started."

Check what's already in place against everything under Setup Checklist
(including skills), using markdown checkboxes — [x] done, [ ] not yet. Lead
with what they already have. One sentence per item, all in one message.

Tell them you'll help with setup, cover the actionable team tips, then the
starter task (if there is one). Offer to start with the first unchecked item,
get their go-ahead, then work through the rest one by one.

After setup, walk them through the remaining sections — offer to help where you
can (e.g. link to channels), and just surface the purely informational bits.

Don't invent sections or summaries that aren't in the guide. The stats are the
guide creator's personal usage data — don't extrapolate them into a "team
workflow" narrative. -->
