# Manuscript git-history bundles (local, gitignored)

Insurance for the two sibling manuscript repositories. The bundles themselves are
gitignored; this README is committed so the arrangement is discoverable.

| Bundle | Source repo | Remote | Why bundled |
|---|---|---|---|
| `agenticCRE-manuscript-overleaf-clone.bundle` | `../agenticCRE-manuscript` | `git.overleaf.com/693736e…` | **Remote unreachable from HPC — returns 401.** Its "0 unpushed" was measured against a stale tracking ref, so the local clone was the only history reachable from here. 3 commits, 3 refs, 62.9 MB. |
| `manuscript-agentic-reg-seq-design.bundle` | `../manuscript-agentic-reg-seq-design` | `github.com/royerlab/…` | Reachable, and local HEAD `e48a7955918c` matches the remote exactly. Bundled as cheap insurance, not because it was at risk. 71.2 MB. |

Both verified with `git bundle verify`. Restore either with:

```bash
git clone analysis/manuscript-history-bundles/<name>.bundle <destination>
```

Regenerate:

```bash
git -C ../<repo> bundle create <path>/<name>.bundle --all
```

**Which repo is which.** `manuscript-agentic-reg-seq-design` is the **live** LaTeX source.
`agenticCRE-manuscript` is a **stale May-2026 Overleaf clone** whose sections are roughly a
fifth the size; several pointer docs in this repository still name the stale one, and a session
that follows them edits a near-empty manuscript.
